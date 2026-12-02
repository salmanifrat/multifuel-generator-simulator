"""
Extensible factory-level natural gas supply model.

Models deliverable gas availability at the facility boundary rather than national
production. Designed around `GasSupplyNode` so future pipeline capacity, pressure,
and regional distribution constraints can be plugged in without rewriting the engine.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.simulator.simulation_config import SimulationConfig


@dataclass
class GasSupplyNode:
    """
    Represents a gas delivery point (e.g., factory gate / pressure regulator).

    `capacity_ratio` (0.0–1.0) models deliverable share of full dual-fuel gas demand.
    Future extensions can add `max_flow_m3_per_hr` or `pressure_bar` constraints.
    """

    name: str = "factory_gate"
    capacity_ratio: float = 1.0
    outage_active: bool = False


class FactoryGasSupplyModel:
    """Determines deliverable natural gas availability ratio (0.0 to 1.0) over time."""

    def __init__(self, config: SimulationConfig) -> None:
        self.config = config
        self.node = GasSupplyNode(capacity_ratio=config.gas_base_ratio)
        self._manual_ratio: float | None = None
        self._manual_end_hour: float | None = None
        self._ramp_start_hour: float | None = None
        self._ramp_end_hour: float | None = None
        self._ramp_from: float = 1.0
        self._ramp_to: float = 1.0

    def reset(self) -> None:
        self.node = GasSupplyNode(capacity_ratio=self.config.gas_base_ratio)
        self._manual_ratio = None
        self._manual_end_hour = None
        self._ramp_start_hour = None
        self._ramp_end_hour = None

    def set_manual_ratio(
        self,
        ratio: float,
        duration_hours: float | None = None,
        current_sim_hour: float = 0.0,
    ) -> None:
        """Manually set deliverable gas ratio (0.0 = outage, 1.0 = full supply)."""
        if not (0.0 <= ratio <= 1.0):
            raise ValueError("Gas availability ratio must be between 0.0 and 1.0.")
        self._ramp_start_hour = None
        self._manual_ratio = float(ratio)
        self._manual_end_hour = None if duration_hours is None else current_sim_hour + duration_hours

    def trigger_ramp(
        self,
        start_hour: float,
        end_hour: float,
        from_ratio: float,
        to_ratio: float,
    ) -> None:
        """Schedule a gradual gas reduction or recovery between `start_hour` and `end_hour`."""
        if not (0.0 <= from_ratio <= 1.0 and 0.0 <= to_ratio <= 1.0):
            raise ValueError("Ramp ratios must be between 0.0 and 1.0.")
        self._manual_ratio = None
        self._ramp_start_hour = float(start_hour)
        self._ramp_end_hour = float(end_hour)
        self._ramp_from = float(from_ratio)
        self._ramp_to = float(to_ratio)

    def clear_manual_override(self) -> None:
        self._manual_ratio = None
        self._manual_end_hour = None
        self._ramp_start_hour = None
        self._ramp_end_hour = None

    def get_gas_availability_ratio(self, sim_time_hours: float, rng: np.random.Generator) -> float:
        """Return factory-level deliverable gas ratio in [0.0, 1.0] for this time step."""
        # 1. Check timed manual override expiration.
        if self._manual_ratio is not None:
            if self._manual_end_hour is not None and sim_time_hours >= self._manual_end_hour:
                self._manual_ratio = None
                self._manual_end_hour = None
            else:
                self.node.capacity_ratio = self._manual_ratio
                self.node.outage_active = self._manual_ratio <= 0.0
                return self._manual_ratio

        # 2. Check active ramp (gradual shortage or gradual recovery).
        if self._ramp_start_hour is not None and self._ramp_end_hour is not None:
            if sim_time_hours >= self._ramp_start_hour:
                if self._ramp_end_hour <= self._ramp_start_hour or sim_time_hours >= self._ramp_end_hour:
                    ratio = self._ramp_to
                else:
                    progress = (sim_time_hours - self._ramp_start_hour) / (
                        self._ramp_end_hour - self._ramp_start_hour
                    )
                    ratio = self._ramp_from + (self._ramp_to - self._ramp_from) * progress
                ratio = float(np.clip(ratio, 0.0, 1.0))
                self.node.capacity_ratio = ratio
                self.node.outage_active = ratio <= 0.0
                return ratio

        # 3. Baseline mode evaluation.
        hour_of_day = int(sim_time_hours % 24.0)
        mode = self.config.gas_availability_mode

        if mode == "always_available":
            base_ratio = 1.0
        elif mode == "always_unavailable":
            base_ratio = 0.0
        elif mode == "baseline_outage_17_22":
            start_hr, end_hr = sorted((self.config.gas_outage_start_hour, self.config.gas_outage_end_hour))
            base_ratio = 0.0 if (start_hr <= hour_of_day <= end_hr) else self.config.gas_base_ratio
        elif mode == "random_disruptions":
            # Unpredictable gas availability: random drops & partial pressures at any time.
            roll = float(rng.random())
            if roll < 0.22:
                base_ratio = float(rng.uniform(0.0, 0.28))   # Severe drop (< 24.22 m3/hr cutoff)
            elif roll < 0.38:
                base_ratio = float(rng.uniform(0.28, 0.40))  # Borderline / deadband zone (~21–30 m3/hr)
            else:
                base_ratio = float(rng.uniform(0.65, 1.00))  # Normal / strong flow
        else:
            # "normal" or "custom"
            base_ratio = self.config.gas_base_ratio

        noise = 0.0
        if self.config.gas_noise_amplitude > 0 and base_ratio > 0:
            amp = self.config.gas_noise_amplitude
            noise = float(rng.uniform(-amp, amp))

        ratio = round(float(np.clip(base_ratio + noise, 0.0, 1.0)), 4)
        self.node.capacity_ratio = ratio
        self.node.outage_active = ratio <= 0.0
        return ratio
