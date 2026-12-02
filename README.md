# Multi-Fuel Generator Techno-Economic & Fuel-Mix Optimizer

> **Bangladesh Textile & Garments Captive Power Decision-Support Tool**  
> Evaluating Diesel, Piped Natural Gas, and LPG Dual-Fuel Retrofit Economics for a **Caterpillar C15 (500 kVA / 400 ekW Prime, 50 Hz)** Generator.

**[https://multifuel-generator-optimizer-az9anzuibtg9dr8vrda64g.streamlit.app/](YOUR_STREAMLIT_LINK_HERE)**

---

## Executive Summary

Industrial and Ready-Made Garment (RMG) factories in Bangladesh depend heavily on captive diesel and gas generators to maintain uninterrupted 24-hour production. However, factory operators face a dual energy challenge:

1. **High Diesel Generation Cost:** Running purely on diesel (`135.0 BDT/L`) pushes generation cost above `41 BDT/kWh`.
2. **Peak-Hour Piped Gas Pressure Drops:** Grid natural gas pressure frequently drops during evening residential peak hours (`17:00–22:00`), forcing standard dual-fuel units back onto expensive 100% diesel operation.

This project provides an interactive **Techno-Economic & Fuel-Mix Optimization Engine** that models hourly factory demand across three shifts, simulates dual-fuel energy substitution (`30%` pilot diesel + up to `70%` gas/LPG), and dynamically selects the lowest-cost fuel option every hour—using **Natural Gas** (`42.0 BDT/m³`) when available and automatically dispatching **LPG** (`171.68 BDT/kg`) or **100% Diesel** during gas outages based on live thermal energy parity.

---

## Dashboard Preview

![Dashboard Preview](dashboard.png)

*(Add a screenshot of the running Streamlit app to `assets/dashboard.png` to display it here.)*

---

## Key Results Summary (Baseline Simulation)

Assumptions: `400 kW` rated prime capacity, `300` operating days/year (`1,748,460 kWh/yr` total generation), `1.8 BDT/kWh` O&M cost, and `2,000,000 BDT` (20 Lakh BDT) dual-fuel conversion kit CAPEX amortized over `10 years` at a `10%` discount rate (`325,491 BDT/yr`).

| Scenario | Annual Fuel Cost (BDT) | LCOE (BDT/kWh) | Annual Savings (BDT & %) | Simple Payback Period | Annual CO₂ & Reduction |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Scenario A: 100% Diesel Baseline** | 68,936,500 | 41.23 | 0 (0.0%) | N/A (Baseline) | 1,368.5 t/yr (0.0%) |
| **Scenario B: Dual-Fuel (Diesel + NG)** | 44,433,933 | 27.40 | 24,502,567 (34.0%) | 1.0 mo (0.08 yr) | 1,176.2 t/yr (-14.1%) |
| **Scenario C: Smart Multi-Fuel Optimized** | 44,351,701 | 27.35 | 24,584,799 (34.1%) | 1.0 mo (0.08 yr) | 1,144.6 t/yr (-16.4%) |

*Note: Annual Savings (%) reflects Operating Cost (`Fuel + O&M`) reduction relative to the 100% Diesel Baseline (`35.54%` and `35.66%` on fuel cost alone for Scenarios B and C, respectively).*

---

## Engineering Methodology

1. **Diesel Specific Fuel Consumption (SFC) Curve (`numpy.interp`):**
   - Piecewise linear interpolation over Caterpillar C15 prime load fuel flow points:
     - `25%` (`100 kW`): `34.6 L/hr`
     - `50%` (`200 kW`): `61.1 L/hr`
     - `75%` (`300 kW`): `85.6 L/hr`
     - `100%` (`400 kW`): `108.8 L/hr`
2. **Dual-Fuel Thermal Energy Substitution:**
   - Up to **70% gas substitution** (`max_gas_ratio = 0.70`), maintaining at least **30% pilot diesel** (`min_pilot_diesel_ratio = 0.30`) for compression ignition stability.
   - Displaced diesel thermal energy (`kWh_th`) is converted into fuel volumes using Lower Heating Values (LHV):
     - Diesel: `10.0 kWh/L` (`13.50 BDT/kWh_th`, `2.68 kg CO₂/L`)
     - Natural Gas: `10.0 kWh/m³` (`4.20 BDT/kWh_th`, `1.95 kg CO₂/m³`)
     - LPG: `12.8 kWh/kg` (`13.41 BDT/kWh_th`, `3.00 kg CO₂/kg`)
3. **Hourly Lowest-Cost Dispatch (Scenario C):**
   - Evaluates all physically available operating modes each hour (`100% Diesel`, `Dual-Fuel Diesel + NG` when gas pressure is available, and `Dual-Fuel Diesel + LPG`) and selects the minimum-cost mode.
4. **Annualized LCOE & Simple Payback:**
   - Conversion kit CAPEX is amortized using the Capital Recovery Factor ($\text{CRF} = \frac{r(1+r)^n}{(1+r)^n - 1} \approx 0.1627$ for $r = 10\%, n = 10\text{ yr}$):
     $$\text{LCOE} = \frac{\text{CAPEX} \times \text{CRF} + \text{Annual Fuel Cost} + \text{Annual O\&M Cost}}{\text{Annual Electricity Generated (kWh)}}$$
   - Simple Payback Period measures how rapidly annual operating savings repay the conversion kit CAPEX ($\frac{\text{CAPEX}}{\text{Annual Operating Savings}}$).

---

## Project Structure

```text
multifuel-generator-optimizer/
├── app.py                        # Interactive Streamlit dashboard & Plotly visualizations
├── requirements.txt              # Python dependencies
├── data/
│   ├── specs.json                # Generator curves, fuel prices, LHVs, CO2, financial specs
│   └── load_profile.csv          # 24-hour RMG/textile factory load & gas availability profile
├── src/
│   ├── generate_load_profile.py  # Script to generate the 24-hour factory load CSV
│   └── optimizer.py              # Core interpolation, dispatch & techno-economic engine
└── references/
    └── TSS-EM0430-06-GS-EPG-11058189.pdf  # Caterpillar C15 technical spec sheet
```

---

## Data Sources & References

- **Generator Technical Specification:** Caterpillar C15 (500 kVA / 400 ekW Prime, 50 Hz) datasheet located in `references/TSS-EM0430-06-GS-EPG-11058189.pdf`.
- **Diesel Pricing:** Bangladesh Petroleum Corporation (BPC) industrial diesel reference (`135.0 BDT/L` configured in `data/specs.json`).
- **LPG & Natural Gas Tariffs:** Bangladesh Energy Regulatory Commission (BERC) LPG (`171.68 BDT/kg`) and Captive Power Natural Gas (`42.0 BDT/m³`) reference tariffs configured in `data/specs.json`.

---

## How to Run Locally

1. **Clone the repository and navigate into the folder:**
   ```bash
   git clone <YOUR_REPO_URL>
   cd multifuel-generator-optimizer
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
   *(On Windows if `python`/`pip` is not on your `PATH`, use `py -m pip install -r requirements.txt`.)*

3. **(Optional) Regenerate the 24-hour load profile or run the CLI summary:**
   ```bash
   python src/generate_load_profile.py
   python src/optimizer.py
   ```

4. **Launch the Streamlit dashboard:**
   ```bash
   streamlit run app.py
   ```
   *(Or `py -m streamlit run app.py` on Windows.)* Then open `http://localhost:8501` in your browser.

---

## Dynamic Simulation Engine (`src/simulator/`)

In addition to the static 24-hour optimizer, the repository includes a modular, time-stepped **Dynamic Gas-to-Electricity Digital Twin** under `src/simulator/` that models changing industrial electricity demand, factory-level natural gas availability, Diesel/LPG availability and optional storage inventories, and Caterpillar C15 capacity limits.

### Simulator Architecture
- `src/simulator/simulation_config.py` — Validated `SimulationConfig` schema (time step `dt_minutes`, duration, seed, demand/fuel/generator parameters, scheduled events) and JSON persistence (`save_config`, `load_config`).
- `src/simulator/state.py` — `SystemState`, `StepRecord`, and `SimulationStatus` (`idle`, `running`, `paused`, `completed`).
- `src/simulator/demand_model.py` — `DemandModel` supporting 3-shift industrial curves, production-cycle modulation, bounded seeded noise, and manual controls (set kW, delta, multiplier, spike, shutdown).
- `src/simulator/supply_model.py` & `src/simulator/fuel_availability.py` — Extensible factory-level gas delivery (`FactoryGasSupplyModel`, `GasSupplyNode`) plus Diesel and LPG availability/inventory tracking.
- `src/simulator/generator_model.py` — `GeneratorModel` wrapping `src/optimizer.py` calculations while enforcing `400 kW` rated output, `25%` (`100 kW`) minimum stable load warnings, partial gas substitution, and fuel-inventory derating.
- `src/simulator/scenario_manager.py` — All 8 predefined scenarios, custom `ScenarioDefinition`, and `ScheduledEvent` triggers.
- `src/simulator/engine.py` — `SimulationEngine` (`start`, `step`, `pause`, `resume`, `reset`, `run`) and closed-loop controller interface (`BaselineController` vs. `OptimizerController`).
- `src/simulator/metrics.py` — Electricity, fuel, operational, economic, and CO₂ metrics, CSV export/reload, and multi-run comparison.
- `src/simulator/dashboard_view.py` — Interactive Streamlit **Dynamic Simulator (Digital Twin)** tab in `app.py`.

### Running the Simulator & Tests

Run the automated test suite independently of Streamlit:
```bash
pytest -v
```

Run a quick dynamic simulation from Python:
```python
from src.simulator import SimulationConfig, SimulationEngine, get_predefined_scenario

scenario = get_predefined_scenario("simultaneous_disruptions")
config = scenario.apply_to_config(SimulationConfig(duration_hours=24, dt_minutes=15, seed=42))
engine = SimulationEngine(config=config)
history_df = engine.run()
print(engine.get_metrics())
```

### Predefined Scenarios
1. `normal` — Standard 3-shift demand with baseline `17:00–22:00` gas outage.
2. `high_demand` — `+25%` demand multiplier with a midday `440 kW` spike.
3. `gas_shortage` — Gradual factory gas pressure decline (`100%` → `20%`).
4. `sudden_gas_disruption` — Unexpected complete gas outage (`10:00–14:00`).
5. `prolonged_gas_disruption` — Extended `14`-hour gas outage (`08:00–22:00`).
6. `partial_gas_recovery` — Outage followed by gradual recovery to `75%`.
7. `simultaneous_disruptions` — Concurrent demand surge (`430 kW`) and gas outage.
8. `low_demand` — Reduced `60%` factory demand testing low-load operation.

### Assumptions, Limitations & Future Optimizer Integration
- **Minimum Stable Load**: Default `min_stable_load_ratio = 0.25` (`100 kW`) is a configurable assumption matching the lowest load point in the Caterpillar C15 datasheet.
- **Factory-Level Gas Supply**: Gas availability (`0.0–1.0`) models deliverable gas at the factory gate, not national production or pipeline hydraulics. `GasSupplyNode` provides an extension point for future multi-node pipeline/pressure modeling.
- **Fuel Inventory**: Unlimited by default (`None`), with optional tank capacities (`diesel_initial_inventory_l`, `lpg_initial_inventory_kg`).
- **Closed-Loop Controller Interface**: Any custom optimization algorithm can implement `Controller.decide(state: SystemState, generator: GeneratorModel) -> ControlDecision` and be plugged into `SimulationEngine` to benchmark against `BaselineController` and `OptimizerController` under identical seeded conditions.
