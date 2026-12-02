"""
Simulation state representations for time-stepped execution.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


class SimulationStatus:
    """Lifecycle states of the simulation engine."""

    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"


@dataclass
class SystemState:
    """Current physical and operational state of the simulated energy system."""

    step_index: int = 0
    sim_time_hours: float = 0.0
    day: int = 1
    hour_of_day: float = 0.0

    # Demand and supply at the current step
    demand_kw: float = 0.0
    gas_available_ratio: float = 1.0  # 0.0 = unavailable, 1.0 = full factory pressure
    gas_flow_m3_hr: float = 76.16
    gas_switch_active: bool = True
    diesel_available: bool = True
    lpg_available: bool = True
    diesel_inventory_l: float | None = None
    lpg_inventory_kg: float | None = None

    # Generator state
    generator_status: str = "standby"  # "running", "standby", "constrained", "offline_no_fuel"
    last_mode: str | None = None
    mode_hold_steps: int = 0
    last_output_kw: float = 0.0
    last_unserved_kw: float = 0.0

    # Active warnings and event tags for observability
    warnings: list[str] = field(default_factory=list)
    active_events: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class StepRecord:
    """Immutable record of one completed simulation time step."""

    step_index: int
    sim_time_hours: float
    day: int
    hour_of_day: float
    demand_kw: float
    generated_kw: float
    unserved_kw: float
    gas_available_ratio: float
    gas_flow_m3_hr: float
    gas_switch_active: bool
    diesel_available: bool
    lpg_available: bool
    diesel_inventory_l: float | None
    lpg_inventory_kg: float | None
    mode: str
    diesel_l: float
    ng_m3: float
    lpg_kg: float
    fuel_cost_bdt: float
    om_cost_bdt: float
    total_cost_bdt: float
    co2_kg: float
    generator_status: str
    utilization_pct: float
    warnings: str = ""
    active_events: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
