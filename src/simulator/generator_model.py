"""
Generator physical & fuel-consumption model wrapping `src/optimizer.py`.

Preserves verified Caterpillar C15 calculations from `src/optimizer.py` while
enforcing rated capacity limits, minimum stable load warnings, partial gas
substitution, fuel availability, and time-step scaling (`dt_hours`).
"""

from __future__ import annotations

import copy
from typing import Any

from src.optimizer import (
    MODE_DIESEL,
    MODE_DUAL_LPG,
    MODE_DUAL_NG,
    calculate_hourly_mode_metrics,
    interpolate_diesel_consumption,
)
from src.simulator.simulation_config import SimulationConfig


class GeneratorModel:
    """Models Caterpillar C15 (or configured) generator operation over one time step."""

    def __init__(self, specs: dict[str, Any], config: SimulationConfig) -> None:
        self.specs = copy.deepcopy(specs)
        self.config = config
        self.rated_power_kw = float(self.specs["rated_power_kw"])
        self.min_stable_load_kw = self.rated_power_kw * config.min_stable_load_ratio

    def evaluate_step(
        self,
        demand_kw: float,
        requested_mode: str,
        target_output_kw: float,
        gas_available_ratio: float,
        diesel_available: bool,
        lpg_available: bool,
        diesel_inventory_l: float | None,
        lpg_inventory_kg: float | None,
        dt_hours: float,
    ) -> dict[str, Any]:
        """
        Evaluate generator output, fuel consumption, cost, CO2, and warnings for one step.
        """
        warnings: list[str] = []
        status = "running"

        # 1. Enforce rated capacity and demand bounds.
        capped_output_kw = min(max(0.0, target_output_kw), self.rated_power_kw, max(0.0, demand_kw))
        if demand_kw > self.rated_power_kw:
            warnings.append(
                f"Demand ({demand_kw:.1f} kW) exceeds generator capacity ({self.rated_power_kw:.1f} kW)."
            )

        # 2. Enforce minimum stable load assumption if configured.
        if 0.0 < capped_output_kw < self.min_stable_load_kw:
            if self.config.allow_below_min_stable_load:
                warnings.append(
                    f"Low load ({capped_output_kw:.1f} kW < {self.min_stable_load_kw:.1f} kW min stable assumption)."
                )
            else:
                warnings.append(
                    f"Load ({capped_output_kw:.1f} kW) below min stable ({self.min_stable_load_kw:.1f} kW); generator offline."
                )
                capped_output_kw = 0.0
                status = "standby"

        # 3. Fuel availability check when demand > 0 (pilot diesel required in all modes).
        if demand_kw > 0.0 and not diesel_available:
            warnings.append("Diesel unavailable: generator cannot operate (pilot diesel required).")
            return {
                "generated_kw": 0.0,
                "unserved_kw": max(0.0, demand_kw),
                "mode": requested_mode,
                "diesel_l": 0.0,
                "ng_m3": 0.0,
                "lpg_kg": 0.0,
                "fuel_cost_bdt": 0.0,
                "om_cost_bdt": 0.0,
                "total_cost_bdt": 0.0,
                "co2_kg": 0.0,
                "generator_status": "offline_no_fuel",
                "utilization_pct": 0.0,
                "warnings": warnings,
            }

        # 4. Zero-load standby check.
        if capped_output_kw <= 0.0:
            return {
                "generated_kw": 0.0,
                "unserved_kw": max(0.0, demand_kw),
                "mode": MODE_DIESEL,
                "diesel_l": 0.0,
                "ng_m3": 0.0,
                "lpg_kg": 0.0,
                "fuel_cost_bdt": 0.0,
                "om_cost_bdt": 0.0,
                "total_cost_bdt": 0.0,
                "co2_kg": 0.0,
                "generator_status": "standby",
                "utilization_pct": 0.0,
                "warnings": warnings,
            }

        effective_mode = requested_mode
        step_specs = self.specs

        if requested_mode == MODE_DUAL_NG:
            if gas_available_ratio <= 0.0:
                warnings.append("Natural gas unavailable; falling back to 100% Diesel.")
                effective_mode = MODE_DIESEL
            elif gas_available_ratio < 1.0:
                # Partial gas availability: scale max_gas_ratio proportionally.
                step_specs = copy.deepcopy(self.specs)
                base_max = float(step_specs["dual_fuel_substitution"]["max_gas_ratio"])
                scaled_max = base_max * gas_available_ratio
                step_specs["dual_fuel_substitution"]["max_gas_ratio"] = scaled_max
                step_specs["dual_fuel_substitution"]["min_pilot_diesel_ratio"] = 1.0 - scaled_max
                warnings.append(
                    f"Partial NG supply ({gas_available_ratio * 100:.0f}%): gas substitution reduced to {scaled_max * 100:.1f}%."
                )
        elif requested_mode == MODE_DUAL_LPG and not lpg_available:
            warnings.append("LPG unavailable; falling back to 100% Diesel.")
            effective_mode = MODE_DIESEL

        # 5. Compute hourly rates via src/optimizer.py, then scale by dt_hours.
        hourly = calculate_hourly_mode_metrics(capped_output_kw, effective_mode, step_specs)
        diesel_l = hourly["diesel_l"] * dt_hours
        ng_m3 = hourly["ng_m3"] * dt_hours
        lpg_kg = hourly["lpg_kg"] * dt_hours

        # 6. Check inventory sufficiency for this step; scale down output if fuel runs out mid-step.
        scale_factor = 1.0
        if diesel_inventory_l is not None and diesel_l > diesel_inventory_l and diesel_l > 0:
            scale_factor = min(scale_factor, max(0.0, diesel_inventory_l / diesel_l))
            warnings.append("Insufficient diesel inventory for full step; output derated.")
            status = "constrained"
        if lpg_inventory_kg is not None and lpg_kg > lpg_inventory_kg and lpg_kg > 0:
            scale_factor = min(scale_factor, max(0.0, lpg_inventory_kg / lpg_kg))
            warnings.append("Insufficient LPG inventory for full step; output derated.")
            status = "constrained"

        if scale_factor < 1.0:
            capped_output_kw *= scale_factor
            diesel_l *= scale_factor
            ng_m3 *= scale_factor
            lpg_kg *= scale_factor

        prices = step_specs["fuel_prices_bdt"]
        emissions = step_specs["co2_emission_kg"]
        om_rate = float(step_specs["financial"]["om_cost_bdt_per_kwh"])

        fuel_cost_bdt = (
            diesel_l * float(prices["diesel_per_liter"])
            + ng_m3 * float(prices["natural_gas_per_m3"])
            + lpg_kg * float(prices["lpg_per_kg"])
        )
        energy_kwh = capped_output_kw * dt_hours
        om_cost_bdt = energy_kwh * om_rate
        co2_kg = (
            diesel_l * float(emissions["diesel_per_liter"])
            + ng_m3 * float(emissions["natural_gas_per_m3"])
            + lpg_kg * float(emissions["lpg_per_kg"])
        )

        unserved_kw = max(0.0, demand_kw - capped_output_kw)
        if unserved_kw > 0 and status == "running":
            status = "constrained"

        return {
            "generated_kw": round(capped_output_kw, 4),
            "unserved_kw": round(unserved_kw, 4),
            "mode": effective_mode,
            "diesel_l": diesel_l,
            "ng_m3": ng_m3,
            "lpg_kg": lpg_kg,
            "fuel_cost_bdt": fuel_cost_bdt,
            "om_cost_bdt": om_cost_bdt,
            "total_cost_bdt": fuel_cost_bdt + om_cost_bdt,
            "co2_kg": co2_kg,
            "generator_status": status,
            "utilization_pct": (capped_output_kw / self.rated_power_kw) * 100.0 if self.rated_power_kw > 0 else 0.0,
            "warnings": warnings,
        }

    def estimate_mode_requirements(
        self,
        load_kw: float,
        mode: str,
        gas_available_ratio: float = 1.0,
        dt_hours: float = 1.0,
    ) -> dict[str, float]:
        """Estimate fuel quantities (L, m3, kg) and fuel cost for one step."""
        if load_kw <= 0:
            return {"diesel_l": 0.0, "ng_m3": 0.0, "lpg_kg": 0.0, "fuel_cost_bdt": 0.0}
        step_specs = self.specs
        if mode == MODE_DUAL_NG and 0.0 < gas_available_ratio < 1.0:
            step_specs = copy.deepcopy(self.specs)
            base_max = float(step_specs["dual_fuel_substitution"]["max_gas_ratio"])
            scaled_max = base_max * gas_available_ratio
            step_specs["dual_fuel_substitution"]["max_gas_ratio"] = scaled_max
            step_specs["dual_fuel_substitution"]["min_pilot_diesel_ratio"] = 1.0 - scaled_max
        hourly = calculate_hourly_mode_metrics(load_kw, mode, step_specs)
        return {
            "diesel_l": hourly["diesel_l"] * dt_hours,
            "ng_m3": hourly["ng_m3"] * dt_hours,
            "lpg_kg": hourly["lpg_kg"] * dt_hours,
            "fuel_cost_bdt": hourly["fuel_cost_bdt"] * dt_hours,
        }

    def can_sustain_mode(
        self,
        load_kw: float,
        mode: str,
        gas_available_ratio: float,
        diesel_available: bool,
        lpg_available: bool,
        diesel_inventory_l: float | None,
        lpg_inventory_kg: float | None,
        dt_hours: float,
    ) -> bool:
        """Check whether remaining tank inventories and fuel availability can sustain `mode`."""
        if load_kw <= 0:
            return True
        if not diesel_available:
            return False
        if mode == MODE_DUAL_NG and gas_available_ratio <= 0.0:
            return False
        if mode == MODE_DUAL_LPG and not lpg_available:
            return False

        req = self.estimate_mode_requirements(load_kw, mode, gas_available_ratio, dt_hours)
        if diesel_inventory_l is not None and req["diesel_l"] > diesel_inventory_l + 1e-9:
            return False
        if lpg_inventory_kg is not None and req["lpg_kg"] > lpg_inventory_kg + 1e-9:
            return False
        return True

    def estimate_mode_cost_per_hr(self, load_kw: float, mode: str, gas_available_ratio: float = 1.0) -> float:
        """Helper for controllers to compare hourly fuel cost across modes."""
        return self.estimate_mode_requirements(load_kw, mode, gas_available_ratio, dt_hours=1.0)["fuel_cost_bdt"]
