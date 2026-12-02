"""
Automated test suite for the Dynamic Gas-to-Electricity Simulation Engine.

Validates all core physical, temporal, scenario, reproducibility, and error-handling
requirements independently from Streamlit.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.optimizer import (
    MODE_DIESEL,
    MODE_DUAL_LPG,
    MODE_DUAL_NG,
    calculate_hourly_mode_metrics,
    load_specs,
)
from src.simulator import (
    BaselineController,
    DieselBaselineController,
    MILPOptimizerController,
    OptimizerController,
    SimulationConfig,
    SimulationEngine,
    SimulationStatus,
    compare_runs,
    export_results_csv,
    get_predefined_scenario,
    list_predefined_scenarios,
    load_config,
    load_results_csv,
    save_config,
)


@pytest.fixture
def base_specs() -> dict:
    return load_specs()


def test_zero_natural_gas_availability(base_specs: dict) -> None:
    cfg = SimulationConfig(
        duration_hours=6,
        dt_minutes=60,
        gas_availability_mode="always_unavailable",
        gas_base_ratio=0.0,
    )
    engine = SimulationEngine(config=cfg, specs=base_specs)
    df = engine.run()
    assert len(df) == 6
    assert (df["gas_available_ratio"] == 0.0).all()
    assert (df["ng_m3"] == 0.0).all()
    # Optimizer should choose Dual-Fuel (Diesel + LPG) since 13.41 < 13.50 BDT/kWh_th
    assert (df["mode"] == MODE_DUAL_LPG).all()


def test_full_natural_gas_availability(base_specs: dict) -> None:
    cfg = SimulationConfig(
        duration_hours=6,
        dt_minutes=60,
        gas_availability_mode="always_available",
        gas_base_ratio=1.0,
    )
    engine = SimulationEngine(config=cfg, specs=base_specs)
    df = engine.run()
    assert (df["gas_available_ratio"] == 1.0).all()
    assert (df["mode"] == MODE_DUAL_NG).all()
    assert (df["ng_m3"] > 0.0).all()


def test_increasing_and_decreasing_demand(base_specs: dict) -> None:
    cfg = SimulationConfig(duration_hours=4, dt_minutes=60, demand_noise_amplitude=0.0)
    engine = SimulationEngine(config=cfg, specs=base_specs)
    engine.start()

    engine.demand_model.set_manual_demand(150.0)
    r1 = engine.step()
    engine.demand_model.adjust_demand(100.0)  # additive on top of base? No, fixed_kw overrides; test adjust on auto
    engine.demand_model.clear_manual_override()
    engine.demand_model.adjust_demand(120.0)
    r2 = engine.step()
    engine.demand_model.adjust_demand(-180.0)
    r3 = engine.step()

    assert r1 is not None and r1.demand_kw == 150.0
    assert r2 is not None and r3 is not None
    assert r2.demand_kw > r3.demand_kw


def test_demand_exceeding_generator_capacity_unserved(base_specs: dict) -> None:
    cfg = SimulationConfig(duration_hours=2, dt_minutes=60, max_demand_kw=600.0)
    engine = SimulationEngine(config=cfg, specs=base_specs)
    engine.start()
    engine.demand_model.set_manual_demand(480.0)
    rec = engine.step()

    assert rec is not None
    assert rec.demand_kw == 480.0
    assert rec.generated_kw == 400.0  # Caterpillar C15 rated_power_kw
    assert rec.unserved_kw == 80.0
    assert "exceeds generator capacity" in rec.warnings

    metrics = engine.get_metrics()
    assert metrics["unserved_electricity_kwh"] == 80.0
    assert metrics["demand_satisfaction_pct"] < 100.0


def test_insufficient_total_fuel_availability(base_specs: dict) -> None:
    # Very small diesel inventory (only 10 L) and no gas/LPG -> output derated & unserved demand
    cfg = SimulationConfig(
        duration_hours=3,
        dt_minutes=60,
        diesel_initial_inventory_l=10.0,
        lpg_available=False,
        gas_availability_mode="always_unavailable",
    )
    engine = SimulationEngine(config=cfg, specs=base_specs)
    engine.demand_model.set_manual_demand(300.0)
    df = engine.run()

    assert df.iloc[0]["diesel_l"] == pytest.approx(10.0, abs=1e-6)
    assert df.iloc[0]["unserved_kw"] > 0.0
    # Subsequent steps should have 0 generation because diesel is depleted
    assert df.iloc[1]["generated_kw"] == 0.0
    assert df.iloc[1]["generator_status"] == "offline_no_fuel"


def test_sudden_fuel_disruption_and_recovery(base_specs: dict) -> None:
    scen = get_predefined_scenario("partial_gas_recovery")
    cfg = scen.apply_to_config(SimulationConfig(duration_hours=24, dt_minutes=60))
    engine = SimulationEngine(config=cfg, specs=base_specs)
    df = engine.run()

    # Hours 8..13 should be 0% gas, hour 14..19 should recover gradually toward 0.75
    assert df.loc[df["sim_time_hours"] == 10.0, "gas_available_ratio"].iloc[0] == 0.0
    r15 = df.loc[df["sim_time_hours"] == 15.0, "gas_available_ratio"].iloc[0]
    r18 = df.loc[df["sim_time_hours"] == 18.0, "gas_available_ratio"].iloc[0]
    assert 0.0 < r15 < r18 < 0.75


def test_multiple_simultaneous_events(base_specs: dict) -> None:
    scen = get_predefined_scenario("simultaneous_disruptions")
    cfg = scen.apply_to_config(SimulationConfig(duration_hours=24, dt_minutes=60))
    engine = SimulationEngine(config=cfg, specs=base_specs)
    df = engine.run()

    # At hour 14, both demand spike (430 kW -> 30 kW unserved) and gas outage (0.0) are active
    row14 = df.loc[df["sim_time_hours"] == 14.0].iloc[0]
    assert row14["demand_kw"] == 430.0
    assert row14["generated_kw"] == 400.0
    assert row14["unserved_kw"] == 30.0
    assert row14["gas_available_ratio"] == 0.0


def test_simulation_pause_resume_and_reset(base_specs: dict) -> None:
    cfg = SimulationConfig(duration_hours=5, dt_minutes=60, seed=7)
    engine = SimulationEngine(config=cfg, specs=base_specs)
    engine.start()
    engine.step()
    engine.pause()
    assert engine.status == SimulationStatus.PAUSED
    assert engine.step() is None  # Cannot step while paused
    engine.resume()
    assert engine.status == SimulationStatus.RUNNING
    df_first = engine.run()
    assert len(df_first) == 5

    engine.reset()
    assert engine.status == SimulationStatus.IDLE
    assert len(engine.history) == 0
    df_second = engine.run()
    assert df_first.equals(df_second)


def test_reproducibility_with_same_seed(base_specs: dict) -> None:
    cfg1 = SimulationConfig(duration_hours=48, dt_minutes=15, seed=123, demand_noise_amplitude=0.05)
    cfg2 = SimulationConfig(duration_hours=48, dt_minutes=15, seed=123, demand_noise_amplitude=0.05)
    cfg3 = SimulationConfig(duration_hours=48, dt_minutes=15, seed=999, demand_noise_amplitude=0.05)

    df1 = SimulationEngine(config=cfg1, specs=base_specs).run()
    df2 = SimulationEngine(config=cfg2, specs=base_specs).run()
    df3 = SimulationEngine(config=cfg3, specs=base_specs).run()

    assert df1.equals(df2)
    assert not df1["demand_kw"].equals(df3["demand_kw"])


def test_invalid_or_out_of_range_inputs() -> None:
    with pytest.raises(ValueError):
        SimulationConfig(duration_hours=0)
    with pytest.raises(ValueError):
        SimulationConfig(dt_minutes=0)
    with pytest.raises(ValueError):
        SimulationConfig(dt_minutes=90)
    with pytest.raises(ValueError):
        SimulationConfig(gas_base_ratio=1.5)
    with pytest.raises(ValueError):
        SimulationConfig(diesel_initial_inventory_l=-10.0)
    with pytest.raises(ValueError):
        SimulationConfig(controller_mode="unknown")


def test_fuel_consumption_matches_optimizer_calculations(base_specs: dict) -> None:
    # Verify 15-minute step (0.25 hr) at 200 kW equals 0.25x hourly optimizer values
    cfg = SimulationConfig(
        duration_hours=1,
        dt_minutes=15,
        gas_availability_mode="always_available",
    )
    engine = SimulationEngine(config=cfg, specs=base_specs)
    engine.demand_model.set_manual_demand(200.0)
    df = engine.run()

    expected_hourly = calculate_hourly_mode_metrics(200.0, MODE_DUAL_NG, base_specs)
    assert len(df) == 4
    assert df["diesel_l"].sum() == pytest.approx(expected_hourly["diesel_l"], rel=1e-6)
    assert df["ng_m3"].sum() == pytest.approx(expected_hourly["ng_m3"], rel=1e-6)
    assert df["fuel_cost_bdt"].sum() == pytest.approx(expected_hourly["fuel_cost_bdt"], rel=1e-6)
    assert df["co2_kg"].sum() == pytest.approx(expected_hourly["co2_kg"], rel=1e-6)


def test_time_step_progression_multi_day(base_specs: dict) -> None:
    cfg = SimulationConfig(duration_hours=48, dt_minutes=15)
    engine = SimulationEngine(config=cfg, specs=base_specs)
    df = engine.run()
    assert len(df) == 192
    assert df.iloc[0]["day"] == 1
    assert df.iloc[-1]["day"] == 2
    assert df.iloc[-1]["sim_time_hours"] == pytest.approx(47.75)


def test_baseline_vs_optimizer_comparison_and_persistence(tmp_path: Path, base_specs: dict) -> None:
    cfg_base = SimulationConfig(duration_hours=24, dt_minutes=60, seed=42, controller_mode="baseline")
    cfg_opt = SimulationConfig(duration_hours=24, dt_minutes=60, seed=42, controller_mode="optimizer")

    eng_base = SimulationEngine(config=cfg_base, specs=base_specs, controller=BaselineController())
    eng_opt = SimulationEngine(config=cfg_opt, specs=base_specs, controller=OptimizerController())

    df_base = eng_base.run()
    df_opt = eng_opt.run()

    m_base = eng_base.get_metrics()
    m_opt = eng_opt.get_metrics()
    assert m_opt["total_operating_cost_bdt"] <= m_base["total_operating_cost_bdt"]

    comp = compare_runs({"Baseline": m_base, "Optimizer": m_opt})
    assert len(comp) == 2

    # Config & CSV round-trip
    cfg_path = save_config(cfg_opt, tmp_path / "sim_config.json")
    loaded_cfg = load_config(cfg_path)
    assert loaded_cfg.seed == 42

    csv_path = export_results_csv(df_opt, tmp_path / "sim_results.csv")
    reloaded_df = load_results_csv(csv_path)
    assert len(reloaded_df) == len(df_opt)


def test_all_predefined_scenarios_run_cleanly(base_specs: dict) -> None:
    scenarios = list_predefined_scenarios()
    assert len(scenarios) == 9
    for scen in scenarios:
        cfg = scen.apply_to_config(SimulationConfig(duration_hours=24, dt_minutes=60, seed=42))
        df = SimulationEngine(config=cfg, specs=base_specs).run()
        assert len(df) == 24


def test_gas_hysteresis_deadband(base_specs: dict) -> None:
    # Default C15 calculated thresholds: max=76.16 m3/hr, cutoff=24.22, resume=26.64
    cfg = SimulationConfig(
        duration_hours=4,
        dt_minutes=60,
        gas_availability_mode="normal",
        gas_base_ratio=0.50,  # 38.08 m3/hr initially (>= 24.22)
        gas_hysteresis_enabled=True,
    )
    engine = SimulationEngine(config=cfg, specs=base_specs)
    engine.start()

    r0 = engine.step()  # 38.08 m3/hr -> NG ON
    engine.fuel_model.set_gas_ratio(0.25)  # 19.04 m3/hr (< 24.22)
    r1 = engine.step()  # -> NG OFF (switches to LPG)
    engine.fuel_model.set_gas_ratio(0.33)  # 25.13 m3/hr (in 24.22..26.64 deadband)
    r2 = engine.step()  # -> NG STAYS OFF!
    engine.fuel_model.set_gas_ratio(0.40)  # 30.46 m3/hr (>= 26.64)
    r3 = engine.step()  # -> NG RESUMES ON!

    assert r0 is not None and r0.gas_switch_active is True and r0.mode == MODE_DUAL_NG
    assert r1 is not None and r1.gas_switch_active is False and r1.mode == MODE_DUAL_LPG
    assert r2 is not None and r2.gas_switch_active is False and r2.mode == MODE_DUAL_LPG
    assert r3 is not None and r3.gas_switch_active is True and r3.mode == MODE_DUAL_NG


def test_diesel_only_scenario_a_controller(base_specs: dict) -> None:
    cfg_a = SimulationConfig(duration_hours=24, dt_minutes=60, seed=42, controller_mode="diesel_only")
    cfg_b = SimulationConfig(duration_hours=24, dt_minutes=60, seed=42, controller_mode="baseline")
    cfg_c = SimulationConfig(duration_hours=24, dt_minutes=60, seed=42, controller_mode="optimizer")

    eng_a = SimulationEngine(config=cfg_a, specs=base_specs, controller=DieselBaselineController())
    eng_b = SimulationEngine(config=cfg_b, specs=base_specs, controller=BaselineController())
    eng_c = SimulationEngine(config=cfg_c, specs=base_specs, controller=OptimizerController())

    df_a = eng_a.run()
    eng_b.run()
    eng_c.run()

    assert (df_a["mode"] == MODE_DIESEL).all()
    assert (df_a["ng_m3"] == 0.0).all()
    assert (df_a["lpg_kg"] == 0.0).all()
    assert eng_a.get_metrics()["total_operating_cost_bdt"] >= eng_b.get_metrics()["total_operating_cost_bdt"]
    assert eng_b.get_metrics()["total_operating_cost_bdt"] >= eng_c.get_metrics()["total_operating_cost_bdt"]


def test_runtime_manual_interventions_and_event_log(base_specs: dict) -> None:
    cfg = SimulationConfig(duration_hours=6, dt_minutes=60, demand_noise_amplitude=0.0)
    engine = SimulationEngine(config=cfg, specs=base_specs)
    engine.start()

    engine.intervene_demand_set(250.0)
    r0 = engine.step()
    engine.intervene_gas_ratio(0.0, duration_hours=2.0)
    r1 = engine.step()
    engine.intervene_lpg_available(False)
    r2 = engine.step()
    engine.intervene_shutdown(duration_hours=1.0)
    r3 = engine.step()

    assert r0 is not None and r0.demand_kw == 250.0
    assert r1 is not None and r1.mode == MODE_DUAL_LPG
    assert r2 is not None and r2.mode == MODE_DIESEL
    assert r3 is not None and r3.demand_kw == 0.0 and r3.generated_kw == 0.0
    assert len(engine.event_log) >= 4


def test_fuel_inventory_aware_dispatch(base_specs: dict) -> None:
    # At 300 kW, Dual-Fuel LPG needs ~46.8 kg/hr. With only 5 kg LPG and 500 L Diesel,
    # both OptimizerController and MILPOptimizerController must choose 100% Diesel.
    for ctrl_mode in ("optimizer", "milp"):
        cfg = SimulationConfig(
            duration_hours=2,
            dt_minutes=60,
            controller_mode=ctrl_mode,
            gas_availability_mode="always_unavailable",
            diesel_initial_inventory_l=500.0,
            lpg_initial_inventory_kg=5.0,
        )
        engine = SimulationEngine(config=cfg, specs=base_specs)
        engine.demand_model.set_manual_demand(300.0)
        rec = engine.step()
        assert rec is not None
        assert rec.mode == MODE_DIESEL
        assert rec.unserved_kw == 0.0


def test_switching_restriction_min_mode_hold(base_specs: dict) -> None:
    # Start on LPG (gas=0), then restore gas at step 1 -> must hold LPG for 3 steps!
    cfg = SimulationConfig(
        duration_hours=4,
        dt_minutes=60,
        gas_availability_mode="normal",
        gas_base_ratio=0.0,
        gas_hysteresis_enabled=False,
        min_mode_hold_steps=3,
    )
    engine = SimulationEngine(config=cfg, specs=base_specs)
    engine.start()
    r0 = engine.step()  # Step 1 on LPG (hold=1)
    engine.fuel_model.set_gas_ratio(1.0)
    r1 = engine.step()  # hold=1 < 3 -> must stay on LPG!
    r2 = engine.step()  # hold=2 < 3 -> must stay on LPG!
    r3 = engine.step()  # hold=3 >= 3 -> allowed to switch to NG!

    assert r0 is not None and r0.mode == MODE_DUAL_LPG
    assert r1 is not None and r1.mode == MODE_DUAL_LPG
    assert r2 is not None and r2.mode == MODE_DUAL_LPG
    assert r3 is not None and r3.mode == MODE_DUAL_NG


def test_milp_controller_matches_or_beats_baseline(base_specs: dict) -> None:
    cfg_base = SimulationConfig(duration_hours=24, dt_minutes=60, seed=42, controller_mode="baseline")
    cfg_milp = SimulationConfig(duration_hours=24, dt_minutes=60, seed=42, controller_mode="milp")

    eng_base = SimulationEngine(config=cfg_base, specs=base_specs, controller=BaselineController())
    eng_milp = SimulationEngine(config=cfg_milp, specs=base_specs, controller=MILPOptimizerController())

    df_base = eng_base.run()
    df_milp = eng_milp.run()

    assert len(df_base) == 24 and len(df_milp) == 24
    assert eng_milp.get_metrics()["total_operating_cost_bdt"] <= eng_base.get_metrics()["total_operating_cost_bdt"]
