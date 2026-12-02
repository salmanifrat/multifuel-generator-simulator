"""
Dynamic Gas-to-Electricity Simulation Engine for Multi-Fuel Industrial Generators.

Provides a time-stepped, reproducible digital twin around the Caterpillar C15
generator specifications and the existing `src/optimizer.py` techno-economic model.
"""

from __future__ import annotations

from src.simulator.demand_model import DemandModel
from src.simulator.engine import (
    BaselineController,
    Controller,
    ControlDecision,
    DieselBaselineController,
    OptimizerController,
    SimulationEngine,
)
from src.simulator.fuel_availability import FuelAvailabilityModel
from src.simulator.generator_model import GeneratorModel
from src.simulator.milp_controller import MILPOptimizerController
from src.simulator.metrics import (
    compare_runs,
    compute_simulation_metrics,
    export_results_csv,
    load_results_csv,
)
from src.simulator.scenario_manager import (
    PREDEFINED_SCENARIOS,
    ScenarioDefinition,
    ScheduledEvent,
    get_predefined_scenario,
    list_predefined_scenarios,
)
from src.simulator.simulation_config import (
    SimulationConfig,
    load_config,
    save_config,
)
from src.simulator.state import SimulationStatus, StepRecord, SystemState
from src.simulator.supply_model import FactoryGasSupplyModel, GasSupplyNode

__all__ = [
    "BaselineController",
    "ControlDecision",
    "Controller",
    "DemandModel",
    "DieselBaselineController",
    "FactoryGasSupplyModel",
    "FuelAvailabilityModel",
    "GasSupplyNode",
    "GeneratorModel",
    "MILPOptimizerController",
    "OptimizerController",
    "PREDEFINED_SCENARIOS",
    "ScenarioDefinition",
    "ScheduledEvent",
    "SimulationConfig",
    "SimulationEngine",
    "SimulationStatus",
    "StepRecord",
    "SystemState",
    "compare_runs",
    "compute_simulation_metrics",
    "export_results_csv",
    "get_predefined_scenario",
    "list_predefined_scenarios",
    "load_config",
    "load_results_csv",
    "save_config",
]
