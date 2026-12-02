"""
Configuration schemas and persistence for the dynamic simulation engine.

Keeps simulation configuration cleanly separated from execution logic and
validates all physical, temporal, and economic parameters up front.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


# Default 24-hour RMG/textile shift load factors (% of rated power).
# Matches the baseline shift pattern in `src/generate_load_profile.py`.
DEFAULT_HOURLY_LOAD_FACTORS: dict[int, float] = {
    0: 0.33,
    1: 0.32,
    2: 0.31,
    3: 0.31,
    4: 0.32,
    5: 0.34,
    6: 0.37,
    7: 0.39,
    8: 0.78,
    9: 0.84,
    10: 0.87,
    11: 0.89,
    12: 0.88,
    13: 0.77,
    14: 0.86,
    15: 0.89,
    16: 0.87,
    17: 0.81,
    18: 0.64,
    19: 0.62,
    20: 0.60,
    21: 0.58,
    22: 0.56,
    23: 0.35,
}


@dataclass
class SimulationConfig:
    """Complete, serializable configuration for a dynamic simulation run."""

    # Time resolution and duration
    duration_hours: float = 24.0
    dt_minutes: int = 60
    seed: int = 42

    # Scenario and controller selection
    scenario_name: str = "normal"
    controller_mode: str = "optimizer"  # "diesel_only", "baseline", "optimizer", or "milp"

    # Switching & multi-period optimization parameters
    switching_cost_bdt: float = 0.0
    min_mode_hold_steps: int = 0
    lookahead_horizon_steps: int = 6

    # Demand configuration
    hourly_load_factors: dict[int, float] = field(
        default_factory=lambda: dict(DEFAULT_HOURLY_LOAD_FACTORS)
    )
    demand_multiplier: float = 1.0
    demand_noise_amplitude: float = 0.02
    production_cycle_amplitude: float = 0.0
    production_cycle_period_hours: float = 8.0
    min_demand_kw: float = 0.0
    max_demand_kw: float = 600.0

    # Natural gas supply configuration (factory-level deliverable availability)
    gas_availability_mode: str = "baseline_outage_17_22"
    gas_base_ratio: float = 1.0
    gas_noise_amplitude: float = 0.0
    gas_outage_start_hour: int = 17
    gas_outage_end_hour: int = 22
    # Calculated from data/specs.json (Caterpillar C15):
    # - 100% load (400 kW): 108.8 L/hr * 10 kWh/L * 0.70 / 10 kWh/m3 = 76.16 m³/hr
    # - 25% min stable load (100 kW): 34.6 L/hr * 10 kWh/L * 0.70 / 10 kWh/m3 = 24.22 m³/hr
    max_factory_gas_flow_m3_hr: float = 76.16

    # Hysteresis (deadband) switching thresholds for Natural Gas flow (m³/hr)
    # Low cutoff = 24.22 m³/hr (min stable load NG demand); Resume = 26.64 m³/hr (+10% stability margin)
    gas_hysteresis_enabled: bool = True
    gas_cutoff_m3_hr: float = 24.22
    gas_resume_m3_hr: float = 26.64

    # Diesel and LPG availability & optional storage inventory
    diesel_available: bool = True
    lpg_available: bool = True
    diesel_initial_inventory_l: float | None = None
    lpg_initial_inventory_kg: float | None = None

    # Optional fuel price & substitution overrides (None uses data/specs.json)
    diesel_price_bdt: float | None = None
    ng_price_bdt: float | None = None
    lpg_price_bdt: float | None = None
    max_gas_ratio_override: float | None = None

    # Generator operational assumptions (clearly labeled when not in datasheet)
    # Assumption: 25% (100 kW) matches the lowest load point in Caterpillar C15 datasheet.
    min_stable_load_ratio: float = 0.25
    allow_below_min_stable_load: bool = True

    # Scheduled scenario events: list of serialized ScheduledEvent dicts
    scheduled_events: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        # Normalize integer keys if loaded from JSON (JSON keys are strings).
        self.hourly_load_factors = {
            int(k): float(v) for k, v in self.hourly_load_factors.items()
        }
        self.validate()

    def validate(self) -> None:
        """Validate configuration bounds and raise ValueError on invalid inputs."""
        if self.duration_hours <= 0:
            raise ValueError("duration_hours must be > 0.")
        if self.dt_minutes <= 0 or self.dt_minutes > 60:
            raise ValueError("dt_minutes must be between 1 and 60.")
        if self.controller_mode not in ("baseline", "optimizer", "diesel_only", "milp"):
            raise ValueError("controller_mode must be 'baseline', 'optimizer', 'diesel_only', or 'milp'.")
        if self.switching_cost_bdt < 0:
            raise ValueError("switching_cost_bdt must be >= 0.")
        if self.min_mode_hold_steps < 0:
            raise ValueError("min_mode_hold_steps must be >= 0.")
        if self.lookahead_horizon_steps < 1:
            raise ValueError("lookahead_horizon_steps must be >= 1.")
        if self.demand_multiplier < 0:
            raise ValueError("demand_multiplier must be >= 0.")
        if self.demand_noise_amplitude < 0 or self.demand_noise_amplitude > 0.5:
            raise ValueError("demand_noise_amplitude must be between 0.0 and 0.5.")
        if self.min_demand_kw < 0:
            raise ValueError("min_demand_kw must be >= 0.")
        if self.max_demand_kw < self.min_demand_kw:
            raise ValueError("max_demand_kw must be >= min_demand_kw.")
        if not (0.0 <= self.gas_base_ratio <= 1.0):
            raise ValueError("gas_base_ratio must be between 0.0 and 1.0.")
        if not (0.0 <= self.gas_noise_amplitude <= 0.5):
            raise ValueError("gas_noise_amplitude must be between 0.0 and 0.5.")
        if self.max_factory_gas_flow_m3_hr <= 0:
            raise ValueError("max_factory_gas_flow_m3_hr must be > 0.")
        if self.gas_cutoff_m3_hr < 0:
            raise ValueError("gas_cutoff_m3_hr must be >= 0.")
        if self.gas_resume_m3_hr < self.gas_cutoff_m3_hr:
            raise ValueError("gas_resume_m3_hr must be >= gas_cutoff_m3_hr.")
        if self.diesel_initial_inventory_l is not None and self.diesel_initial_inventory_l < 0:
            raise ValueError("diesel_initial_inventory_l must be >= 0 or None.")
        if self.lpg_initial_inventory_kg is not None and self.lpg_initial_inventory_kg < 0:
            raise ValueError("lpg_initial_inventory_kg must be >= 0 or None.")
        if not (0.0 <= self.min_stable_load_ratio <= 1.0):
            raise ValueError("min_stable_load_ratio must be between 0.0 and 1.0.")
        if self.max_gas_ratio_override is not None and not (0.0 <= self.max_gas_ratio_override <= 1.0):
            raise ValueError("max_gas_ratio_override must be between 0.0 and 1.0.")
        for price_name, price_val in (
            ("diesel_price_bdt", self.diesel_price_bdt),
            ("ng_price_bdt", self.ng_price_bdt),
            ("lpg_price_bdt", self.lpg_price_bdt),
        ):
            if price_val is not None and price_val < 0:
                raise ValueError(f"{price_name} must be >= 0 or None.")

    @property
    def dt_hours(self) -> float:
        return self.dt_minutes / 60.0

    @property
    def total_steps(self) -> int:
        return max(1, int(round((self.duration_hours * 60.0) / self.dt_minutes)))

    def to_dict(self) -> dict[str, Any]:
        """Convert configuration to a JSON-serializable dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SimulationConfig:
        """Create a validated SimulationConfig from a dictionary."""
        return cls(**data)


def save_config(config: SimulationConfig, path: str | Path) -> Path:
    """Save a SimulationConfig to a JSON file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as f:
        json.dump(config.to_dict(), f, indent=2)
    return target


def load_config(path: str | Path) -> SimulationConfig:
    """Load and validate a SimulationConfig from a JSON file."""
    with Path(path).open("r", encoding="utf-8") as f:
        data = json.load(f)
    return SimulationConfig.from_dict(data)
