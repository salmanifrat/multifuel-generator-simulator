"""
Scenario and disruption management for the dynamic simulation engine.

Implements all 8 predefined industrial scenarios plus custom scenarios,
scheduled timed events, and JSON persistence.
"""

from __future__ import annotations

import copy
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from src.simulator.simulation_config import SimulationConfig


@dataclass
class ScheduledEvent:
    """A timed disruption, recovery, or demand event occurring during simulation."""

    name: str
    event_type: str  # "gas_outage", "gas_ramp", "gas_restore", "demand_spike", "demand_multiplier", "demand_shutdown", "diesel_outage", "lpg_outage"
    start_hour: float
    end_hour: float | None = None
    value: float = 0.0
    from_value: float = 1.0
    to_value: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ScheduledEvent:
        return cls(**data)


@dataclass
class ScenarioDefinition:
    """Configurable scenario template."""

    key: str
    title: str
    description: str
    config_overrides: dict[str, Any] = field(default_factory=dict)
    events: list[ScheduledEvent] = field(default_factory=list)

    def apply_to_config(self, base_config: SimulationConfig | None = None) -> SimulationConfig:
        """Return a new SimulationConfig with this scenario's overrides and events applied."""
        data = base_config.to_dict() if base_config is not None else SimulationConfig().to_dict()
        data.update(copy.deepcopy(self.config_overrides))
        data["scenario_name"] = self.key
        data["scheduled_events"] = [ev.to_dict() for ev in self.events]
        return SimulationConfig.from_dict(data)

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "title": self.title,
            "description": self.description,
            "config_overrides": self.config_overrides,
            "events": [ev.to_dict() for ev in self.events],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ScenarioDefinition:
        events = [ScheduledEvent.from_dict(ev) for ev in data.get("events", [])]
        return cls(
            key=data["key"],
            title=data["title"],
            description=data.get("description", ""),
            config_overrides=data.get("config_overrides", {}),
            events=events,
        )


PREDEFINED_SCENARIOS: dict[str, ScenarioDefinition] = {
    "normal": ScenarioDefinition(
        key="normal",
        title="1. Normal Operation (Baseline 17:00–22:00 Gas Drop)",
        description="Standard 3-shift RMG factory demand with baseline evening gas outage (17:00–22:00).",
        config_overrides={
            "gas_availability_mode": "baseline_outage_17_22",
            "demand_multiplier": 1.0,
        },
    ),
    "high_demand": ScenarioDefinition(
        key="high_demand",
        title="2. High Electricity Demand",
        description="Increased factory production (+25% demand multiplier) with peak demand spikes exceeding 400 kW.",
        config_overrides={
            "gas_availability_mode": "baseline_outage_17_22",
            "demand_multiplier": 1.25,
        },
        events=[
            ScheduledEvent(
                name="Midday Peak Surge",
                event_type="demand_spike",
                start_hour=10.0,
                end_hour=12.0,
                value=440.0,
            ),
        ],
    ),
    "gas_shortage": ScenarioDefinition(
        key="gas_shortage",
        title="3. Natural Gas Shortage (Gradual Reduction)",
        description="Factory gas pressure gradually declines from 100% to 20% between 12:00 and 18:00.",
        config_overrides={
            "gas_availability_mode": "normal",
            "gas_base_ratio": 1.0,
        },
        events=[
            ScheduledEvent(
                name="Gradual Gas Pressure Decline",
                event_type="gas_ramp",
                start_hour=12.0,
                end_hour=18.0,
                from_value=1.0,
                to_value=0.2,
            ),
        ],
    ),
    "sudden_gas_disruption": ScenarioDefinition(
        key="sudden_gas_disruption",
        title="4. Sudden Gas Disruption",
        description="Unexpected complete natural gas outage starting at 10:00 for 4 hours.",
        config_overrides={
            "gas_availability_mode": "normal",
            "gas_base_ratio": 1.0,
        },
        events=[
            ScheduledEvent(
                name="Unexpected Gas Pipeline Trip",
                event_type="gas_outage",
                start_hour=10.0,
                end_hour=14.0,
                value=0.0,
            ),
        ],
    ),
    "prolonged_gas_disruption": ScenarioDefinition(
        key="prolonged_gas_disruption",
        title="5. Prolonged Gas Disruption",
        description="Extended 14-hour complete natural gas unavailability (08:00–22:00).",
        config_overrides={
            "gas_availability_mode": "normal",
            "gas_base_ratio": 1.0,
        },
        events=[
            ScheduledEvent(
                name="Prolonged Grid Gas Outage",
                event_type="gas_outage",
                start_hour=8.0,
                end_hour=22.0,
                value=0.0,
            ),
        ],
    ),
    "partial_gas_recovery": ScenarioDefinition(
        key="partial_gas_recovery",
        title="6. Partial Gas Recovery",
        description="Complete gas outage (08:00–14:00) followed by gradual recovery to 75% (14:00–20:00).",
        config_overrides={
            "gas_availability_mode": "normal",
            "gas_base_ratio": 1.0,
        },
        events=[
            ScheduledEvent(
                name="Morning Gas Outage",
                event_type="gas_outage",
                start_hour=8.0,
                end_hour=14.0,
                value=0.0,
            ),
            ScheduledEvent(
                name="Gradual Partial Gas Recovery",
                event_type="gas_ramp",
                start_hour=14.0,
                end_hour=20.0,
                from_value=0.0,
                to_value=0.75,
            ),
        ],
    ),
    "simultaneous_disruptions": ScenarioDefinition(
        key="simultaneous_disruptions",
        title="7. Multiple Simultaneous Disruptions",
        description="Demand surges (+20% & 430 kW spike) while natural gas drops to 0% during peak shift.",
        config_overrides={
            "gas_availability_mode": "normal",
            "gas_base_ratio": 1.0,
            "demand_multiplier": 1.2,
        },
        events=[
            ScheduledEvent(
                name="Peak Production Demand Spike",
                event_type="demand_spike",
                start_hour=13.0,
                end_hour=16.0,
                value=430.0,
            ),
            ScheduledEvent(
                name="Concurrent Gas Supply Failure",
                event_type="gas_outage",
                start_hour=12.0,
                end_hour=18.0,
                value=0.0,
            ),
        ],
    ),
    "low_demand": ScenarioDefinition(
        key="low_demand",
        title="8. Low Demand",
        description="Reduced factory production (60% of normal demand) testing low-load generator operation.",
        config_overrides={
            "gas_availability_mode": "baseline_outage_17_22",
            "demand_multiplier": 0.60,
        },
    ),
    "unpredictable_gas": ScenarioDefinition(
        key="unpredictable_gas",
        title="9. Unpredictable Gas Drops (No Fixed Time)",
        description="Gas flow fluctuates randomly at any hour, testing the calculated 24.2–26.6 m³/hr auto-switch.",
        config_overrides={
            "gas_availability_mode": "random_disruptions",
            "gas_hysteresis_enabled": True,
        },
    ),
}


def list_predefined_scenarios() -> list[ScenarioDefinition]:
    """Return all predefined scenarios in display order."""
    return list(PREDEFINED_SCENARIOS.values())


def get_predefined_scenario(key: str) -> ScenarioDefinition:
    """Retrieve a copy of a predefined scenario by key."""
    if key not in PREDEFINED_SCENARIOS:
        raise ValueError(f"Unknown predefined scenario: '{key}'. Available: {sorted(PREDEFINED_SCENARIOS)}")
    return copy.deepcopy(PREDEFINED_SCENARIOS[key])


def save_scenario(scenario: ScenarioDefinition, path: str | Path) -> Path:
    """Save a ScenarioDefinition to JSON."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as f:
        json.dump(scenario.to_dict(), f, indent=2)
    return target


def load_scenario(path: str | Path) -> ScenarioDefinition:
    """Load a ScenarioDefinition from JSON."""
    with Path(path).open("r", encoding="utf-8") as f:
        return ScenarioDefinition.from_dict(json.load(f))
