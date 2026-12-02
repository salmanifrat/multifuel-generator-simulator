"""
Fuel availability and optional inventory tracking for Natural Gas, Diesel, and LPG.
"""

from __future__ import annotations

import numpy as np

from src.simulator.simulation_config import SimulationConfig
from src.simulator.supply_model import FactoryGasSupplyModel


class FuelAvailabilityModel:
    """Manages time-varying availability and optional storage inventory for all 3 fuels."""

    def __init__(self, config: SimulationConfig) -> None:
        self.config = config
        self.gas_supply = FactoryGasSupplyModel(config)
        self.diesel_available: bool = config.diesel_available
        self.lpg_available: bool = config.lpg_available
        self.diesel_inventory_l: float | None = config.diesel_initial_inventory_l
        self.lpg_inventory_kg: float | None = config.lpg_initial_inventory_kg

    def reset(self) -> None:
        self.gas_supply.reset()
        self.diesel_available = self.config.diesel_available
        self.lpg_available = self.config.lpg_available
        self.diesel_inventory_l = self.config.diesel_initial_inventory_l
        self.lpg_inventory_kg = self.config.lpg_initial_inventory_kg

    # --- Manual controls ---
    def set_gas_ratio(
        self,
        ratio: float,
        duration_hours: float | None = None,
        current_sim_hour: float = 0.0,
    ) -> None:
        self.gas_supply.set_manual_ratio(ratio, duration_hours=duration_hours, current_sim_hour=current_sim_hour)

    def adjust_gas_ratio(self, delta: float, current_sim_hour: float = 0.0, rng: np.random.Generator | None = None) -> float:
        gen = rng if rng is not None else np.random.default_rng(self.config.seed)
        current = self.gas_supply.get_gas_availability_ratio(current_sim_hour, gen)
        new_ratio = float(np.clip(current + delta, 0.0, 1.0))
        self.gas_supply.set_manual_ratio(new_ratio, current_sim_hour=current_sim_hour)
        return new_ratio

    def trigger_gas_shortage(
        self,
        target_ratio: float = 0.0,
        duration_hours: float = 2.0,
        current_sim_hour: float = 0.0,
    ) -> None:
        self.gas_supply.set_manual_ratio(
            target_ratio,
            duration_hours=duration_hours,
            current_sim_hour=current_sim_hour,
        )

    def restore_gas(self) -> None:
        self.gas_supply.clear_manual_override()

    def set_diesel_available(self, available: bool) -> None:
        self.diesel_available = bool(available)

    def set_lpg_available(self, available: bool) -> None:
        self.lpg_available = bool(available)

    def refill_diesel(self, liters: float) -> None:
        if liters < 0:
            raise ValueError("Refill amount must be >= 0.")
        if self.diesel_inventory_l is not None:
            self.diesel_inventory_l += float(liters)

    def refill_lpg(self, kg: float) -> None:
        if kg < 0:
            raise ValueError("Refill amount must be >= 0.")
        if self.lpg_inventory_kg is not None:
            self.lpg_inventory_kg += float(kg)

    def get_availability_snapshot(self, sim_time_hours: float, rng: np.random.Generator) -> dict:
        """Return current availability and inventory snapshot for all three fuels."""
        gas_ratio = self.gas_supply.get_gas_availability_ratio(sim_time_hours, rng)
        diesel_ok = self.diesel_available and (
            self.diesel_inventory_l is None or self.diesel_inventory_l > 1e-9
        )
        lpg_ok = self.lpg_available and (
            self.lpg_inventory_kg is None or self.lpg_inventory_kg > 1e-9
        )
        return {
            "gas_available_ratio": gas_ratio,
            "diesel_available": diesel_ok,
            "lpg_available": lpg_ok,
            "diesel_inventory_l": self.diesel_inventory_l,
            "lpg_inventory_kg": self.lpg_inventory_kg,
        }

    def consume(self, diesel_l: float, lpg_kg: float) -> list[str]:
        """Deduct consumed fuel from tracked inventories and return any depletion warnings."""
        warnings: list[str] = []
        if self.diesel_inventory_l is not None:
            self.diesel_inventory_l = max(0.0, self.diesel_inventory_l - diesel_l)
            if self.diesel_inventory_l <= 1e-9:
                warnings.append("Diesel inventory depleted (0.0 L remaining).")
        if self.lpg_inventory_kg is not None:
            self.lpg_inventory_kg = max(0.0, self.lpg_inventory_kg - lpg_kg)
            if self.lpg_inventory_kg <= 1e-9:
                warnings.append("LPG inventory depleted (0.0 kg remaining).")
        return warnings
