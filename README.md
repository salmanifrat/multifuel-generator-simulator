# Industrial Gas-to-Electricity Simulator (Digital Twin)

A modular, time-stepped **Digital Twin Simulation Engine** for modeling industrial and Ready-Made Garment (RMG) factory electricity demand, factory-level natural gas availability, fuel-flow hysteresis switching, and closed-loop multi-fuel generator dispatch.

Built to simulate realistic, changing operating conditions at **15-, 30-, and 60-minute** intervals—and designed to plug cleanly into external optimization controllers and short-term (`15 / 30 / 60-min`) demand forecasters.

---

## Key Capabilities

- **Dynamic Factory Demand (`src/simulator/demand_model.py`)**:
  - Configurable 3-shift industrial load profiles, production-cycle modulation, and bounded seeded noise.
  - Live manual overrides: set exact load (`kW`), step adjustments, production multipliers, sudden spikes, and shutdowns.
- **Dynamic Natural Gas & Fuel Supply (`src/simulator/supply_model.py`, `fuel_availability.py`)**:
  - Models factory-gate deliverable gas flow (`m³/hr`), gradual shortages, sudden outages, partial recovery, and unpredictable/random drops.
  - **Hysteresis (Deadband) Auto-Switch**: Calculated from the Caterpillar C15 datasheet (`34.6 L/hr × 70% = 24.22 m³/hr` at 25% minimum stable load; `26.64 m³/hr` with +10% stability margin to resume), preventing rapid fuel-switching chatter. Max 100%-load NG demand is `76.16 m³/hr` (`108.8 L/hr × 70%`).
  - Supports Diesel and LPG availability toggles and optional tank inventory depletion.
- **Generator Physics & Capacity Limits (`src/simulator/generator_model.py`)**:
  - Enforces rated capacity (`400 kW` default for Caterpillar C15), tracks unserved/over-capacity demand, flags low-load warnings (`25%` min stable assumption), and computes fuel use, cost (`BDT`), and `CO₂` (`kg`).
- **Closed-Loop Optimizer Integration (`src/simulator/engine.py`)**:
  - Connects directly to the multi-fuel optimizer (`src/optimizer.py`) via `OptimizerController` (`Smart Optimizer - Scenario C`), alongside `BaselineController` (`NG + Diesel - Scenario B`) and `DieselBaselineController` (`100% Diesel - Scenario A`) for side-by-side comparison under identical seeded conditions.
- **9 Predefined Scenarios & Custom Events (`src/simulator/scenario_manager.py`)**:
  1. Normal Operation (baseline `17:00–22:00` gas drop)
  2. High Electricity Demand (`+25%` & peak spike)
  3. Natural Gas Shortage (gradual pressure decline)
  4. Sudden Gas Disruption
  5. Prolonged Gas Disruption
  6. Partial Gas Recovery
  7. Multiple Simultaneous Disruptions
  8. Low Demand (`60%` load)
  9. Unpredictable Gas Drops (random fluctuations, no fixed outage window)

---

## Project Structure

```text
multifuel-generator-simulator/
├── app.py                              # Streamlit Digital Twin web interface
├── requirements.txt                    # Python dependencies
├── pyproject.toml                      # Pytest configuration
├── data/
│   ├── specs.json                      # Default generator curves, fuel prices, LHVs, CO2
│   └── load_profile.csv                # Reference 24-hour baseline profile
├── src/
│   ├── optimizer.py                    # Connected multi-fuel dispatch & techno-economic engine
│   └── simulator/
│       ├── engine.py                   # SimulationEngine & closed-loop Controller interface
│       ├── simulation_config.py        # Validated config schema & JSON save/load
│       ├── state.py                    # SystemState, StepRecord, SimulationStatus
│       ├── demand_model.py             # Dynamic demand & manual overrides
│       ├── supply_model.py             # Extensible factory-level gas supply node
│       ├── fuel_availability.py        # NG, Diesel, LPG availability & tank inventory
│       ├── generator_model.py          # Capacity, low-load, and fuel-consumption model
│       ├── scenario_manager.py         # 9 predefined scenarios & custom ScheduledEvents
│       ├── metrics.py                  # Summary KPIs, CSV export/reload, run comparison
│       └── dashboard_view.py           # Streamlit UI & Plotly visualizations
└── tests/
    └── test_simulator.py               # 16 automated validation tests
```

---

## Quick Start

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the automated test suite:**
   ```bash
   pytest -v
   ```

3. **Launch the Streamlit Simulator:**
   ```bash
   streamlit run app.py
   ```
   Then open `http://localhost:8501` in your browser.

---

## Python Usage & Future Forecaster Integration

```python
from src.simulator import SimulationConfig, SimulationEngine, get_predefined_scenario

scenario = get_predefined_scenario("unpredictable_gas")
config = scenario.apply_to_config(
    SimulationConfig(duration_hours=24, dt_minutes=15, seed=42)
)
engine = SimulationEngine(config=config)
history_df = engine.run()
print(engine.get_metrics())
```

To plug in a custom optimizer or a **15 / 30 / 60-minute demand forecaster**, implement `Controller.decide(state, generator) -> ControlDecision` and pass it to `SimulationEngine(config=config, controller=YourController())`.

---

## Assumptions & Limitations
- **Factory-Gate Gas Flow**: Gas availability models deliverable factory-gate flow (`0–80 m³/hr` default), not national pipeline hydraulics. `GasSupplyNode` provides an extension point for future network constraints.
- **Minimum Stable Load**: Default `25%` (`100 kW`) is a configurable assumption matching the lowest load point in the reference generator curve.
- **Fuel Inventory**: Unlimited by default (`None`), with optional tank capacity tracking (`diesel_initial_inventory_l`, `lpg_initial_inventory_kg`).
