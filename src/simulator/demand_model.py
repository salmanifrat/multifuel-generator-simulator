"""
Dynamic industrial electricity demand model.

Supports:
- Automatic time-varying shift demand (ramp-up, daytime peak, evening shift, night base)
- Optional production-cycle modulation and bounded seeded random fluctuations
- Manual controls: set exact kW, step delta, multiplier, sudden spike, production shutdown
- Strict clamping to configurable physical/operational bounds
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from src.simulator.simulation_config import SimulationConfig


@dataclass
class DemandOverride:
    """Active manual or event-driven demand override."""

    kind: str  # "fixed_kw", "spike_kw", "shutdown", "multiplier"
    value: float
    end_sim_hour: float | None = None  # None means persistent until cleared


class DemandModel:
    """Computes industrial electricity demand (kW) at each simulation time step."""

    def __init__(self, config: SimulationConfig, rated_power_kw: float) -> None:
        self.config = config
        self.rated_power_kw = float(rated_power_kw)
        self._manual_multiplier: float = config.demand_multiplier
        self._manual_delta_kw: float = 0.0
        self._active_override: DemandOverride | None = None

    def reset(self) -> None:
        """Reset manual overrides back to initial configuration."""
        self._manual_multiplier = self.config.demand_multiplier
        self._manual_delta_kw = 0.0
        self._active_override = None

    # --- Manual controls ---
    def set_manual_demand(self, demand_kw: float, duration_hours: float | None = None, current_sim_hour: float = 0.0) -> None:
        """Force a specific electricity demand (kW), optionally for a fixed duration."""
        if demand_kw < 0:
            raise ValueError("demand_kw must be >= 0.")
        end_hr = None if duration_hours is None else current_sim_hour + duration_hours
        self._active_override = DemandOverride(kind="fixed_kw", value=float(demand_kw), end_sim_hour=end_hr)

    def adjust_demand(self, delta_kw: float) -> None:
        """Apply a persistent additive adjustment (increase or decrease) in kW."""
        self._manual_delta_kw += float(delta_kw)

    def set_multiplier(self, multiplier: float) -> None:
        """Set a persistent demand multiplier (e.g., 1.25 for +25% factory production)."""
        if multiplier < 0:
            raise ValueError("multiplier must be >= 0.")
        self._manual_multiplier = float(multiplier)

    def trigger_spike(self, spike_kw: float, duration_hours: float = 1.0, current_sim_hour: float = 0.0) -> None:
        """Trigger a temporary sudden demand spike."""
        if spike_kw < 0:
            raise ValueError("spike_kw must be >= 0.")
        self._active_override = DemandOverride(
            kind="spike_kw",
            value=float(spike_kw),
            end_sim_hour=current_sim_hour + max(0.0, float(duration_hours)),
        )

    def trigger_shutdown(self, duration_hours: float = 1.0, current_sim_hour: float = 0.0) -> None:
        """Simulate a factory production shutdown (0 kW demand)."""
        self._active_override = DemandOverride(
            kind="shutdown",
            value=0.0,
            end_sim_hour=current_sim_hour + max(0.0, float(duration_hours)),
        )

    def clear_manual_override(self) -> None:
        """Clear any active fixed/spike/shutdown override and additive delta."""
        self._active_override = None
        self._manual_delta_kw = 0.0
        self._manual_multiplier = self.config.demand_multiplier

    def _base_shift_factor(self, hour_of_day: float) -> float:
        """Smoothly interpolate hourly shift load factors for sub-hourly resolution."""
        factors = self.config.hourly_load_factors
        h0 = int(math.floor(hour_of_day)) % 24
        h1 = (h0 + 1) % 24
        frac = hour_of_day - math.floor(hour_of_day)
        f0 = float(factors.get(h0, 0.5))
        f1 = float(factors.get(h1, f0))
        return f0 + (f1 - f0) * frac

    def get_demand_kw(self, sim_time_hours: float, rng: np.random.Generator) -> float:
        """Compute bounded electricity demand (kW) for the current simulation time."""
        # Expire timed overrides when their window ends.
        if self._active_override is not None and self._active_override.end_sim_hour is not None:
            if sim_time_hours >= self._active_override.end_sim_hour:
                self._active_override = None

        if self._active_override is not None:
            if self._active_override.kind == "shutdown":
                return self._clamp(0.0)
            if self._active_override.kind in ("fixed_kw", "spike_kw"):
                return self._clamp(self._active_override.value)

        hour_of_day = sim_time_hours % 24.0
        base_factor = self._base_shift_factor(hour_of_day)

        # Optional periodic production-cycle modulation.
        cycle_offset = 0.0
        if self.config.production_cycle_amplitude > 0 and self.config.production_cycle_period_hours > 0:
            phase = (2.0 * math.pi * sim_time_hours) / self.config.production_cycle_period_hours
            cycle_offset = self.config.production_cycle_amplitude * math.sin(phase)

        # Bounded random fluctuation.
        noise = 0.0
        if self.config.demand_noise_amplitude > 0:
            amp = self.config.demand_noise_amplitude
            noise = float(rng.uniform(-amp, amp))

        raw_kw = (
            self.rated_power_kw * max(0.0, base_factor + cycle_offset + noise) * self._manual_multiplier
            + self._manual_delta_kw
        )
        return self._clamp(raw_kw)

    def _clamp(self, demand_kw: float) -> float:
        return round(
            float(np.clip(demand_kw, self.config.min_demand_kw, self.config.max_demand_kw)),
            2,
        )
