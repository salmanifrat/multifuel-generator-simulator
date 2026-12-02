"""
Time-based Simulation Engine and Closed-Loop Controller Interface.

Architecture:
    Simulation Environment -> SystemState -> Controller -> ControlDecision -> Simulation Environment

Supports:
- Configurable time steps (e.g., 15-min, 30-min, 60-min) and multi-day durations
- Start, step, pause, resume, reset, and full run lifecycle
- Deterministic reproducibility via random seed
- Scheduled scenario events and live manual overrides
- BaselineController (no optimization) and OptimizerController (wrapping src/optimizer.py)
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np
import pandas as pd

from src.optimizer import MODE_DIESEL, MODE_DUAL_LPG, MODE_DUAL_NG, load_specs
from src.simulator.demand_model import DemandModel
from src.simulator.fuel_availability import FuelAvailabilityModel
from src.simulator.generator_model import GeneratorModel
from src.simulator.metrics import compute_simulation_metrics
from src.simulator.scenario_manager import ScheduledEvent
from src.simulator.simulation_config import SimulationConfig
from src.simulator.state import SimulationStatus, StepRecord, SystemState


@dataclass
class ControlDecision:
    """Operational decision returned by a Controller for one simulation step."""

    mode: str  # MODE_DIESEL, MODE_DUAL_NG, MODE_DUAL_LPG
    target_output_kw: float


class Controller(Protocol):
    """Interface for baseline or optimization controllers."""

    def decide(
        self,
        state: SystemState,
        generator: GeneratorModel,
    ) -> ControlDecision: ...


class DieselBaselineController:
    """
    Scenario A operating mode: 100% Diesel only, regardless of NG or LPG availability.
    """

    def decide(self, state: SystemState, generator: GeneratorModel) -> ControlDecision:
        target = min(state.demand_kw, generator.rated_power_kw)
        return ControlDecision(mode=MODE_DIESEL, target_output_kw=target)


class BaselineController:
    """
    Baseline operating mode without cost optimization.

    Uses Dual-Fuel (Diesel + NG) whenever natural gas is available; otherwise falls back
    directly to 100% Diesel (ignoring LPG parity).
    """

    def decide(self, state: SystemState, generator: GeneratorModel) -> ControlDecision:
        target = min(state.demand_kw, generator.rated_power_kw)
        if state.gas_available_ratio > 0.0 and state.diesel_available:
            mode = MODE_DUAL_NG
        else:
            mode = MODE_DIESEL
        return ControlDecision(mode=mode, target_output_kw=target)


class OptimizerController:
    """
    Baseline smart controller integrating `src/optimizer.py` calculations.

    Evaluates all physically available AND inventory-sustainable operating modes
    for the current system state and selects the lowest-cost mode (accounting for
    switching cost and minimum-hold restrictions).
    """

    def decide(self, state: SystemState, generator: GeneratorModel) -> ControlDecision:
        cfg = generator.config
        dt_h = cfg.dt_hours
        target = min(state.demand_kw, generator.rated_power_kw)
        if target <= 0.0 or not state.diesel_available:
            return ControlDecision(mode=MODE_DIESEL, target_output_kw=0.0)

        # Enforce minimum mode hold restriction if configured and current mode is sustainable.
        if (
            state.last_mode is not None
            and cfg.min_mode_hold_steps > 0
            and state.mode_hold_steps < cfg.min_mode_hold_steps
            and generator.can_sustain_mode(
                target,
                state.last_mode,
                state.gas_available_ratio,
                state.diesel_available,
                state.lpg_available,
                state.diesel_inventory_l,
                state.lpg_inventory_kg,
                dt_h,
            )
        ):
            return ControlDecision(mode=state.last_mode, target_output_kw=target)

        candidates: list[str] = []
        for mode in (MODE_DIESEL, MODE_DUAL_LPG, MODE_DUAL_NG):
            if generator.can_sustain_mode(
                target,
                mode,
                state.gas_available_ratio,
                state.diesel_available,
                state.lpg_available,
                state.diesel_inventory_l,
                state.lpg_inventory_kg,
                dt_h,
            ):
                candidates.append(mode)

        if not candidates:
            # No mode can sustain full target load -> fall back to diesel/NG/LPG for partial derated step
            candidates = [MODE_DIESEL]

        def effective_step_cost(m: str) -> float:
            step_cost = generator.estimate_mode_requirements(
                target, m, gas_available_ratio=state.gas_available_ratio, dt_hours=dt_h
            )["fuel_cost_bdt"]
            if state.last_mode is not None and m != state.last_mode:
                step_cost += cfg.switching_cost_bdt
            return step_cost

        best_mode = min(candidates, key=effective_step_cost)
        return ControlDecision(mode=best_mode, target_output_kw=target)


class SimulationEngine:
    """Main time-stepped dynamic simulation engine."""

    def __init__(
        self,
        config: SimulationConfig | None = None,
        specs: dict[str, Any] | None = None,
        controller: Controller | None = None,
    ) -> None:
        self.config = copy.deepcopy(config) if config is not None else SimulationConfig()
        self.base_specs = copy.deepcopy(specs) if specs is not None else load_specs()
        self.effective_specs = self._apply_spec_overrides(self.base_specs, self.config)

        self.demand_model = DemandModel(
            self.config,
            rated_power_kw=float(self.effective_specs["rated_power_kw"]),
        )
        self.fuel_model = FuelAvailabilityModel(self.config)
        self.generator = GeneratorModel(self.effective_specs, self.config)

        if controller is not None:
            self.controller: Controller = controller
        elif self.config.controller_mode == "diesel_only":
            self.controller = DieselBaselineController()
        elif self.config.controller_mode == "baseline":
            self.controller = BaselineController()
        elif self.config.controller_mode == "milp":
            from src.simulator.milp_controller import MILPOptimizerController
            self.controller = MILPOptimizerController(horizon_steps=self.config.lookahead_horizon_steps)
        else:
            self.controller = OptimizerController()

        self._events: list[ScheduledEvent] = [
            ScheduledEvent.from_dict(ev) for ev in self.config.scheduled_events
        ]
        self._triggered_event_indices: set[int] = set()

        self.status: str = SimulationStatus.IDLE
        self._rng: np.random.Generator = np.random.default_rng(self.config.seed)
        self._gas_switch_active: bool = (
            self.config.gas_base_ratio * self.config.max_factory_gas_flow_m3_hr
            >= self.config.gas_cutoff_m3_hr
        )
        self.state: SystemState = self._initial_state()
        self.history: list[StepRecord] = []
        self.event_log: list[dict[str, Any]] = []

    @staticmethod
    def _apply_spec_overrides(base_specs: dict[str, Any], config: SimulationConfig) -> dict[str, Any]:
        specs = copy.deepcopy(base_specs)
        if config.diesel_price_bdt is not None:
            specs["fuel_prices_bdt"]["diesel_per_liter"] = float(config.diesel_price_bdt)
        if config.ng_price_bdt is not None:
            specs["fuel_prices_bdt"]["natural_gas_per_m3"] = float(config.ng_price_bdt)
        if config.lpg_price_bdt is not None:
            specs["fuel_prices_bdt"]["lpg_per_kg"] = float(config.lpg_price_bdt)
        if config.max_gas_ratio_override is not None:
            ratio = float(config.max_gas_ratio_override)
            specs["dual_fuel_substitution"]["max_gas_ratio"] = ratio
            specs["dual_fuel_substitution"]["min_pilot_diesel_ratio"] = round(1.0 - ratio, 6)
        return specs

    def _initial_state(self) -> SystemState:
        return SystemState(
            step_index=0,
            sim_time_hours=0.0,
            day=1,
            hour_of_day=0.0,
            gas_available_ratio=self.config.gas_base_ratio,
            diesel_available=self.config.diesel_available,
            lpg_available=self.config.lpg_available,
            diesel_inventory_l=self.config.diesel_initial_inventory_l,
            lpg_inventory_kg=self.config.lpg_initial_inventory_kg,
        )

    # --- Lifecycle controls ---
    def start(self) -> None:
        if self.status == SimulationStatus.COMPLETED:
            self.reset()
        self.status = SimulationStatus.RUNNING

    def pause(self) -> None:
        if self.status == SimulationStatus.RUNNING:
            self.status = SimulationStatus.PAUSED

    def resume(self) -> None:
        if self.status == SimulationStatus.PAUSED:
            self.status = SimulationStatus.RUNNING

    def reset(self) -> None:
        self._rng = np.random.default_rng(self.config.seed)
        self.demand_model.reset()
        self.fuel_model.reset()
        self._triggered_event_indices.clear()
        self._gas_switch_active = (
            self.config.gas_base_ratio * self.config.max_factory_gas_flow_m3_hr
            >= self.config.gas_cutoff_m3_hr
        )
        self.state = self._initial_state()
        self.history.clear()
        self.event_log.clear()
        self.status = SimulationStatus.IDLE

    # --- Runtime manual interventions with event logging ---
    def log_event(self, source: str, action: str, detail: str) -> None:
        self.event_log.append(
            {
                "step": self.state.step_index,
                "sim_time_hours": round(self.state.step_index * self.config.dt_hours, 2),
                "source": source,
                "action": action,
                "detail": detail,
            }
        )

    def _next_sim_hour(self) -> float:
        return round(self.state.step_index * self.config.dt_hours, 6)

    def intervene_demand_delta(self, delta_kw: float) -> None:
        self.demand_model.adjust_demand(delta_kw)
        self.log_event("Manual", "Demand Adjust", f"{delta_kw:+.1f} kW")

    def intervene_demand_set(self, demand_kw: float) -> None:
        self.demand_model.set_manual_demand(demand_kw, current_sim_hour=self._next_sim_hour())
        self.log_event("Manual", "Demand Override", f"Set to {demand_kw:.1f} kW")

    def intervene_demand_spike(self, spike_kw: float, duration_hours: float = 2.0) -> None:
        self.demand_model.trigger_spike(spike_kw, duration_hours=duration_hours, current_sim_hour=self._next_sim_hour())
        self.log_event("Manual", "Demand Spike", f"{spike_kw:.1f} kW for {duration_hours:.1f}h")

    def intervene_shutdown(self, duration_hours: float = 2.0) -> None:
        self.demand_model.trigger_shutdown(duration_hours=duration_hours, current_sim_hour=self._next_sim_hour())
        self.log_event("Manual", "Factory Shutdown", f"0 kW for {duration_hours:.1f}h")

    def intervene_clear_demand(self) -> None:
        self.demand_model.clear_manual_override()
        self.log_event("Manual", "Demand Restored", "Cleared manual demand overrides")

    def intervene_gas_ratio(self, ratio: float, duration_hours: float | None = None) -> None:
        self.fuel_model.set_gas_ratio(ratio, duration_hours=duration_hours, current_sim_hour=self._next_sim_hour())
        dur_str = "persistent" if duration_hours is None else f"{duration_hours:.1f}h"
        self.log_event("Manual", "Gas Supply Set", f"{ratio * 100:.0f}% ({dur_str})")

    def intervene_gas_restore(self) -> None:
        self.fuel_model.restore_gas()
        self.log_event("Manual", "Gas Supply Restored", "Returned to scenario profile")

    def intervene_diesel_available(self, available: bool) -> None:
        self.fuel_model.set_diesel_available(available)
        self.log_event("Manual", "Diesel Availability", "Available" if available else "Unavailable")

    def intervene_lpg_available(self, available: bool) -> None:
        self.fuel_model.set_lpg_available(available)
        self.log_event("Manual", "LPG Availability", "Available" if available else "Unavailable")

    def _apply_scheduled_events(self, sim_hour: float) -> list[str]:
        """Trigger scheduled events whose start_hour has arrived and track active ones."""
        active_names: list[str] = []
        for idx, ev in enumerate(self._events):
            is_active = sim_hour >= ev.start_hour and (ev.end_hour is None or sim_hour < ev.end_hour)
            if is_active:
                active_names.append(ev.name)

            if idx in self._triggered_event_indices or sim_hour < ev.start_hour:
                continue

            self._triggered_event_indices.add(idx)
            duration = None if ev.end_hour is None else max(0.0, ev.end_hour - ev.start_hour)

            if ev.event_type == "gas_outage":
                self.fuel_model.trigger_gas_shortage(
                    target_ratio=ev.value,
                    duration_hours=duration if duration is not None else 1.0,
                    current_sim_hour=ev.start_hour,
                )
            elif ev.event_type == "gas_ramp":
                end_hr = ev.end_hour if ev.end_hour is not None else ev.start_hour + 1.0
                self.fuel_model.gas_supply.trigger_ramp(
                    start_hour=ev.start_hour,
                    end_hour=end_hr,
                    from_ratio=ev.from_value,
                    to_ratio=ev.to_value,
                )
            elif ev.event_type == "gas_restore":
                self.fuel_model.restore_gas()
            elif ev.event_type == "demand_spike":
                self.demand_model.trigger_spike(
                    spike_kw=ev.value,
                    duration_hours=duration if duration is not None else 1.0,
                    current_sim_hour=ev.start_hour,
                )
            elif ev.event_type == "demand_multiplier":
                self.demand_model.set_multiplier(ev.value)
            elif ev.event_type == "demand_shutdown":
                self.demand_model.trigger_shutdown(
                    duration_hours=duration if duration is not None else 1.0,
                    current_sim_hour=ev.start_hour,
                )
            elif ev.event_type == "diesel_outage":
                self.fuel_model.set_diesel_available(False)
            elif ev.event_type == "lpg_outage":
                self.fuel_model.set_lpg_available(False)

        return active_names

    def step(self) -> StepRecord | None:
        """Advance the simulation by one time step (`dt_minutes`)."""
        if self.status == SimulationStatus.PAUSED:
            return None
        if self.state.step_index >= self.config.total_steps:
            self.status = SimulationStatus.COMPLETED
            return None

        if self.status == SimulationStatus.IDLE:
            self.status = SimulationStatus.RUNNING

        step_idx = self.state.step_index
        sim_hour = round(step_idx * self.config.dt_hours, 6)
        day = int(sim_hour // 24.0) + 1
        hour_of_day = round(sim_hour % 24.0, 4)

        active_events = self._apply_scheduled_events(sim_hour)

        demand_kw = self.demand_model.get_demand_kw(sim_hour, self._rng)
        avail = self.fuel_model.get_availability_snapshot(sim_hour, self._rng)

        gas_flow_m3_hr = round(avail["gas_available_ratio"] * self.config.max_factory_gas_flow_m3_hr, 2)
        hysteresis_warnings: list[str] = []
        if self.config.gas_hysteresis_enabled:
            if self._gas_switch_active and gas_flow_m3_hr < self.config.gas_cutoff_m3_hr:
                self._gas_switch_active = False
                hysteresis_warnings.append(
                    f"Gas flow {gas_flow_m3_hr:.1f} < {self.config.gas_cutoff_m3_hr:.1f} m³/hr: switched OFF NG."
                )
            elif not self._gas_switch_active and gas_flow_m3_hr >= self.config.gas_resume_m3_hr:
                self._gas_switch_active = True
                hysteresis_warnings.append(
                    f"Gas flow {gas_flow_m3_hr:.1f} >= {self.config.gas_resume_m3_hr:.1f} m³/hr: resumed NG."
                )
            effective_gas_ratio = avail["gas_available_ratio"] if self._gas_switch_active else 0.0
        else:
            self._gas_switch_active = avail["gas_available_ratio"] > 0.0
            effective_gas_ratio = avail["gas_available_ratio"]

        prev_mode = self.state.last_mode
        prev_hold = self.state.mode_hold_steps
        self.state = SystemState(
            step_index=step_idx,
            sim_time_hours=sim_hour,
            day=day,
            hour_of_day=hour_of_day,
            demand_kw=demand_kw,
            gas_available_ratio=effective_gas_ratio,
            gas_flow_m3_hr=gas_flow_m3_hr,
            gas_switch_active=self._gas_switch_active,
            diesel_available=avail["diesel_available"],
            lpg_available=avail["lpg_available"],
            diesel_inventory_l=avail["diesel_inventory_l"],
            lpg_inventory_kg=avail["lpg_inventory_kg"],
            last_mode=prev_mode,
            mode_hold_steps=prev_hold,
            active_events=active_events,
        )

        decision = self.controller.decide(self.state, self.generator)

        eval_res = self.generator.evaluate_step(
            demand_kw=demand_kw,
            requested_mode=decision.mode,
            target_output_kw=decision.target_output_kw,
            gas_available_ratio=effective_gas_ratio,
            diesel_available=avail["diesel_available"],
            lpg_available=avail["lpg_available"],
            diesel_inventory_l=avail["diesel_inventory_l"],
            lpg_inventory_kg=avail["lpg_inventory_kg"],
            dt_hours=self.config.dt_hours,
        )

        depletion_warnings = self.fuel_model.consume(eval_res["diesel_l"], eval_res["lpg_kg"])
        all_warnings = hysteresis_warnings + eval_res["warnings"] + depletion_warnings

        self.state.generator_status = eval_res["generator_status"]
        if eval_res["mode"] == prev_mode:
            self.state.mode_hold_steps = prev_hold + 1
        else:
            if prev_mode is not None:
                self.log_event("Controller", "Mode Switched", f"{prev_mode} -> {eval_res['mode']}")
            self.state.mode_hold_steps = 1
        self.state.last_mode = eval_res["mode"]
        self.state.last_output_kw = eval_res["generated_kw"]
        self.state.last_unserved_kw = eval_res["unserved_kw"]
        self.state.diesel_inventory_l = self.fuel_model.diesel_inventory_l
        self.state.lpg_inventory_kg = self.fuel_model.lpg_inventory_kg
        self.state.warnings = all_warnings

        record = StepRecord(
            step_index=step_idx,
            sim_time_hours=sim_hour,
            day=day,
            hour_of_day=hour_of_day,
            demand_kw=demand_kw,
            generated_kw=eval_res["generated_kw"],
            unserved_kw=eval_res["unserved_kw"],
            gas_available_ratio=avail["gas_available_ratio"],
            gas_flow_m3_hr=gas_flow_m3_hr,
            gas_switch_active=self._gas_switch_active,
            diesel_available=avail["diesel_available"],
            lpg_available=avail["lpg_available"],
            diesel_inventory_l=self.fuel_model.diesel_inventory_l,
            lpg_inventory_kg=self.fuel_model.lpg_inventory_kg,
            mode=eval_res["mode"],
            diesel_l=eval_res["diesel_l"],
            ng_m3=eval_res["ng_m3"],
            lpg_kg=eval_res["lpg_kg"],
            fuel_cost_bdt=eval_res["fuel_cost_bdt"],
            om_cost_bdt=eval_res["om_cost_bdt"],
            total_cost_bdt=eval_res["total_cost_bdt"],
            co2_kg=eval_res["co2_kg"],
            generator_status=eval_res["generator_status"],
            utilization_pct=eval_res["utilization_pct"],
            warnings=" | ".join(all_warnings),
            active_events=" | ".join(active_events),
        )
        self.history.append(record)
        self.state.step_index = step_idx + 1

        if self.state.step_index >= self.config.total_steps:
            self.status = SimulationStatus.COMPLETED

        return record

    def run(self, steps: int | None = None) -> pd.DataFrame:
        """Run the simulation for `steps` (or until completion) and return history DataFrame."""
        if self.status == SimulationStatus.IDLE:
            self.start()
        count = 0
        while self.status == SimulationStatus.RUNNING:
            if steps is not None and count >= steps:
                break
            rec = self.step()
            if rec is None:
                break
            count += 1
        return self.to_dataframe()

    def to_dataframe(self) -> pd.DataFrame:
        """Return simulation history as a pandas DataFrame."""
        if not self.history:
            return pd.DataFrame()
        return pd.DataFrame([r.to_dict() for r in self.history])

    def get_metrics(self) -> dict[str, Any]:
        """Compute summary metrics for the simulation run so far."""
        return compute_simulation_metrics(
            self.to_dataframe(),
            dt_hours=self.config.dt_hours,
            rated_power_kw=self.generator.rated_power_kw,
        )
