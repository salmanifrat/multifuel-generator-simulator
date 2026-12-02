"""
Live Time-Stepped Digital Twin UI:
1. Live Factory Simulator — Non-blocking step-by-step execution (`@st.fragment`),
   live manual interventions, event log, and state-driven system flow diagram.
2. Optimizer Comparison & Results — Side-by-side comparison of Mode A (100% Diesel),
   Mode B (NG + Diesel), Mode C (Greedy Smart), and MILP Multi-Period Optimizer.
"""

from __future__ import annotations

import json
from typing import Any

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.optimizer import MODE_DIESEL, MODE_DUAL_LPG, MODE_DUAL_NG
from src.simulator.engine import (
    BaselineController,
    DieselBaselineController,
    OptimizerController,
    SimulationEngine,
)
from src.simulator.milp_controller import MILPOptimizerController
from src.simulator.scenario_manager import (
    ScheduledEvent,
    get_predefined_scenario,
    list_predefined_scenarios,
)
from src.simulator.simulation_config import SimulationConfig
from src.simulator.state import SimulationStatus, SystemState

MODE_COLORS = {
    MODE_DUAL_NG: "#10B981",
    MODE_DUAL_LPG: "#F59E0B",
    MODE_DIESEL: "#EF4444",
}

PLOTLY_CONFIG = {"displayModeBar": False}


def _init_session_state(base_specs: dict[str, Any]) -> None:
    if "sim_engine" not in st.session_state:
        cfg = get_predefined_scenario("normal").apply_to_config(SimulationConfig())
        st.session_state.sim_engine = SimulationEngine(config=cfg, specs=base_specs)
    if "sim_custom_events" not in st.session_state:
        st.session_state.sim_custom_events = []
    if "sim_opt_comparison" not in st.session_state:
        st.session_state.sim_opt_comparison = None
    if "sim_tick_speed" not in st.session_state:
        st.session_state.sim_tick_speed = 0.5


def _format_sim_clock(sim_time_hours: float) -> str:
    day = int(sim_time_hours // 24.0) + 1
    rem_hours = sim_time_hours % 24.0
    hh = int(rem_hours)
    mm = int(round((rem_hours - hh) * 60.0))
    if mm == 60:
        hh = (hh + 1) % 24
        mm = 0
    return f"Day {day} · {hh:02d}:{mm:02d}"


def _create_system_flow_diagram(state: SystemState, rated_kw: float) -> go.Figure:
    """State-driven energy & fuel flow diagram reflecting actual `SystemState`."""
    active_mode = state.last_mode or "Standby"
    ng_active = active_mode == MODE_DUAL_NG and state.last_output_kw > 0
    lpg_active = active_mode == MODE_DUAL_LPG and state.last_output_kw > 0
    diesel_active = state.last_output_kw > 0 and state.diesel_available

    fig = go.Figure()

    # Helper to draw directed edges
    def add_edge(x0: float, y0: float, x1: float, y1: float, active: bool, color: str) -> None:
        fig.add_shape(
            type="line",
            x0=x0,
            y0=y0,
            x1=x1,
            y1=y1,
            line=dict(color=color if active else "#334155", width=4 if active else 1.5, dash="solid" if active else "dot"),
        )

    add_edge(0.18, 0.85, 0.44, 0.55, state.demand_kw > 0, "#3B82F6")
    add_edge(0.18, 0.62, 0.44, 0.52, ng_active, "#10B981")
    add_edge(0.18, 0.38, 0.44, 0.48, diesel_active, "#EF4444")
    add_edge(0.18, 0.15, 0.44, 0.45, lpg_active, "#F59E0B")
    add_edge(0.56, 0.54, 0.82, 0.68, state.last_output_kw > 0, "#10B981")
    add_edge(0.56, 0.46, 0.82, 0.32, state.last_unserved_kw > 0, "#EF4444")

    gas_label = f"Natural Gas<br>{state.gas_flow_m3_hr:.1f} m³/hr ({'USABLE' if state.gas_switch_active else 'OFF'})"
    diesel_inv_txt = "∞" if state.diesel_inventory_l is None else f"{state.diesel_inventory_l:.0f} L"
    lpg_inv_txt = "∞" if state.lpg_inventory_kg is None else f"{state.lpg_inventory_kg:.0f} kg"

    gen_color = {
        "running": "#10B981",
        "constrained": "#F59E0B",
        "offline_no_fuel": "#EF4444",
    }.get(state.generator_status, "#64748B")

    nodes_x = [0.12, 0.12, 0.12, 0.12, 0.50, 0.88, 0.88]
    nodes_y = [0.85, 0.62, 0.38, 0.15, 0.50, 0.68, 0.32]
    nodes_text = [
        f"Factory Demand<br><b>{state.demand_kw:.1f} kW</b>",
        gas_label,
        f"Diesel<br>{'OK' if state.diesel_available else 'OUT'} (Tank: {diesel_inv_txt})",
        f"LPG<br>{'OK' if state.lpg_available else 'OUT'} (Tank: {lpg_inv_txt})",
        f"Cat C15 ({rated_kw:.0f} kW)<br><b>{state.generator_status.upper()}</b><br>{active_mode}",
        f"Generated<br><b>{state.last_output_kw:.1f} kW</b>",
        f"Unserved<br><b>{state.last_unserved_kw:.1f} kW</b>",
    ]
    nodes_colors = [
        "#3B82F6",
        "#10B981" if ng_active else ("#64748B" if state.gas_switch_active else "#EF4444"),
        "#EF4444" if diesel_active else "#475569",
        "#F59E0B" if lpg_active else "#475569",
        gen_color,
        "#10B981" if state.last_output_kw > 0 else "#475569",
        "#EF4444" if state.last_unserved_kw > 0 else "#334155",
    ]

    fig.add_trace(
        go.Scatter(
            x=nodes_x,
            y=nodes_y,
            mode="markers+text",
            marker=dict(size=34, color=nodes_colors, line=dict(width=2, color="#E2E8F0")),
            text=nodes_text,
            textposition=["middle right", "middle right", "middle right", "middle right", "top center", "middle left", "middle left"],
            textfont=dict(size=11),
            hoverinfo="skip",
        )
    )

    fig.update_layout(
        xaxis=dict(visible=False, range=[0.0, 1.0]),
        yaxis=dict(visible=False, range=[0.0, 1.05]),
        height=320,
        margin=dict(t=15, b=15, l=15, r=15),
    )
    return fig


def _create_power_chart(df: pd.DataFrame, rated_kw: float) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["sim_time_hours"],
            y=df["demand_kw"],
            name="Factory Demand (kW)",
            line=dict(color="#3B82F6", width=2.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["sim_time_hours"],
            y=df["generated_kw"],
            name="Generated (kW)",
            line=dict(color="#10B981", width=2.5),
            fill="tozeroy",
            fillcolor="rgba(16, 185, 129, 0.12)",
        )
    )
    if (df["unserved_kw"] > 0).any():
        fig.add_trace(
            go.Bar(
                x=df["sim_time_hours"],
                y=df["unserved_kw"],
                name="Unserved (kW)",
                marker_color="rgba(239, 68, 68, 0.75)",
            )
        )
    fig.add_hline(
        y=rated_kw,
        line_dash="dot",
        line_color="#94A3B8",
        annotation_text=f"Max: {rated_kw:.0f} kW",
        annotation_position="top left",
    )
    fig.update_layout(
        xaxis_title="Simulation Time (hours)",
        yaxis_title="Power (kW)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=320,
        margin=dict(t=35, b=40, l=55, r=25),
    )
    return fig


def _create_gas_flow_chart(df: pd.DataFrame, cutoff_m3_hr: float, resume_m3_hr: float) -> go.Figure:
    has_inventory = df["diesel_inventory_l"].notna().any() or df["lpg_inventory_kg"].notna().any()
    fig = make_subplots(specs=[[{"secondary_y": has_inventory}]])

    fig.add_trace(
        go.Scatter(
            x=df["sim_time_hours"],
            y=df["gas_flow_m3_hr"],
            name="Gas Flow (m³/hr)",
            line=dict(color="#10B981", width=2.5),
            fill="tozeroy",
            fillcolor="rgba(16, 185, 129, 0.12)",
        ),
        secondary_y=False,
    )
    fig.add_hline(y=cutoff_m3_hr, line_dash="dot", line_color="#EF4444", annotation_text=f"Stop < {cutoff_m3_hr:.1f}", annotation_position="bottom left")
    fig.add_hline(y=resume_m3_hr, line_dash="dash", line_color="#F59E0B", annotation_text=f"Resume >= {resume_m3_hr:.1f}", annotation_position="top left")

    if df["diesel_inventory_l"].notna().any():
        fig.add_trace(
            go.Scatter(x=df["sim_time_hours"], y=df["diesel_inventory_l"], name="Diesel Tank (L)", line=dict(color="#EF4444", width=2, dash="dash")),
            secondary_y=True,
        )
    if df["lpg_inventory_kg"].notna().any():
        fig.add_trace(
            go.Scatter(x=df["sim_time_hours"], y=df["lpg_inventory_kg"], name="LPG Tank (kg)", line=dict(color="#F59E0B", width=2, dash="dot")),
            secondary_y=True,
        )

    fig.update_layout(
        xaxis_title="Simulation Time (hours)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=300,
        margin=dict(t=35, b=40, l=55, r=55 if has_inventory else 25),
    )
    fig.update_yaxes(title_text="Gas Flow (m³/hr)", rangemode="tozero", secondary_y=False)
    if has_inventory:
        fig.update_yaxes(title_text="Tank (L / kg)", secondary_y=True)
    return fig


def _run_all_controllers(cfg: SimulationConfig, base_specs: dict[str, Any]) -> dict[str, Any]:
    """Run Mode A, B, Greedy C, and MILP on identical factory conditions."""
    runs = {}
    for key, label, ctrl in [
        ("A", "Mode A: 100% Diesel", DieselBaselineController()),
        ("B", "Mode B: NG + Diesel", BaselineController()),
        ("C", "Mode C: Greedy Smart", OptimizerController()),
        ("MILP", "MILP Multi-Period", MILPOptimizerController(horizon_steps=cfg.lookahead_horizon_steps)),
    ]:
        mode_cfg = SimulationConfig.from_dict(cfg.to_dict())
        mode_cfg.controller_mode = {"A": "diesel_only", "B": "baseline", "C": "optimizer", "MILP": "milp"}[key]
        eng = SimulationEngine(config=mode_cfg, specs=base_specs, controller=ctrl)
        df = eng.run()
        runs[key] = {"label": label, "engine": eng, "df": df, "metrics": eng.get_metrics()}
    return runs


def _render_live_simulation_panel(base_specs: dict[str, Any]) -> None:
    engine: SimulationEngine = st.session_state.sim_engine
    scenarios = list_predefined_scenarios()
    scen_map = {s.key: s for s in scenarios}

    # --- 1. Configuration & Setup ---
    with st.expander("Simulation Setup (Scenario, Controller, Tank Limits & Switching Rules)", expanded=(engine.state.step_index == 0)):
        c1, c2, c3, c4 = st.columns([2, 1, 1, 1.5])
        with c1:
            selected_scen_key = st.selectbox(
                "Scenario",
                options=list(scen_map.keys()),
                format_func=lambda k: scen_map[k].title.split(" (")[0],
            )
        with c2:
            duration_hours = st.selectbox("Duration", [24, 48, 72, 168], format_func=lambda h: f"{h} hrs")
        with c3:
            dt_minutes = st.selectbox("Interval", [60, 30, 15], format_func=lambda m: f"{m} min")
        with c4:
            ctrl_labels = {
                "optimizer": "Smart Optimizer (C)",
                "milp": "MILP Multi-Period",
                "baseline": "NG + Diesel (B)",
                "diesel_only": "100% Diesel (A)",
            }
            controller_mode = st.selectbox(
                "Controller",
                ["optimizer", "milp", "baseline", "diesel_only"],
                format_func=lambda m: ctrl_labels[m],
            )

        st.caption(scen_map[selected_scen_key].description)

        h1, h2, h3, h4 = st.columns(4)
        with h1:
            hysteresis_on = st.checkbox("Gas Auto-Switch Gap", value=True)
        with h2:
            gas_cutoff = float(st.number_input("Stop NG < (m³/hr)", 0.0, 76.16, 24.22, 0.5))
        with h3:
            gas_resume = float(st.number_input("Resume NG >= (m³/hr)", gas_cutoff, 76.16, max(26.64, gas_cutoff), 0.5))
        with h4:
            seed = int(st.number_input("Random Seed", 0, 999999, 42, 1))

        t1, t2, t3, t4 = st.columns(4)
        with t1:
            track_diesel = st.checkbox("Limit Diesel Tank", value=False)
            diesel_tank_l = float(st.number_input("Diesel Tank (L)", 0.0, 50000.0, 1000.0, 50.0)) if track_diesel else None
        with t2:
            track_lpg = st.checkbox("Limit LPG Tank", value=False)
            lpg_tank_kg = float(st.number_input("LPG Tank (kg)", 0.0, 50000.0, 300.0, 25.0)) if track_lpg else None
        with t3:
            switch_cost = float(st.number_input("Switching Cost (BDT)", 0.0, 5000.0, 0.0, 50.0))
        with t4:
            min_hold = int(st.number_input("Min Mode Hold (steps)", 0, 12, 0, 1))

        if st.button("Apply Setup & Reset Engine", type="primary"):
            scen_def = get_predefined_scenario(selected_scen_key)
            base_cfg = SimulationConfig(
                duration_hours=float(duration_hours),
                dt_minutes=int(dt_minutes),
                seed=seed,
                controller_mode=controller_mode,
                gas_hysteresis_enabled=hysteresis_on,
                gas_cutoff_m3_hr=gas_cutoff,
                gas_resume_m3_hr=gas_resume,
                diesel_initial_inventory_l=diesel_tank_l,
                lpg_initial_inventory_kg=lpg_tank_kg,
                switching_cost_bdt=switch_cost,
                min_mode_hold_steps=min_hold,
            )
            cfg = scen_def.apply_to_config(base_cfg)
            st.session_state.sim_engine = SimulationEngine(config=cfg, specs=base_specs)
            engine = st.session_state.sim_engine

    # --- 2. Live Execution & Speed Controls ---
    st.markdown("#### Live Simulation Controls")
    e1, e2, e3, e4, e5, e6 = st.columns([1.1, 1, 1, 1, 1, 1.2])
    with e1:
        if st.button("▶ Start / Resume", type="primary", use_container_width=True):
            if engine.status == SimulationStatus.PAUSED:
                engine.resume()
            else:
                engine.start()
    with e2:
        if st.button("⏸ Pause", use_container_width=True):
            engine.pause()
    with e3:
        if st.button("⏭ Step (+1)", use_container_width=True):
            if engine.status == SimulationStatus.PAUSED:
                engine.resume()
            engine.step()
            engine.pause()
    with e4:
        if st.button("⏩ Run All", use_container_width=True):
            engine.run()
    with e5:
        if st.button("↺ Reset", use_container_width=True):
            engine.reset()
    with e6:
        speed_options = {0.25: "Fast (0.25s)", 0.5: "Normal (0.5s)", 1.0: "Slow (1.0s)", 2.0: "2.0s / step"}
        st.session_state.sim_tick_speed = st.selectbox(
            "Speed",
            options=list(speed_options.keys()),
            index=1,
            format_func=lambda s: speed_options[s],
            label_visibility="collapsed",
        )

    # --- 3. Live Manual Intervention Controls ---
    with st.expander("Live Manual Interventions (Demand & Fuel Controls)", expanded=True):
        d1, d2, d3, d4, d5, d6 = st.columns([1, 1, 1.2, 1, 1, 1])
        with d1:
            if st.button("+25 kW", use_container_width=True):
                engine.intervene_demand_delta(25.0)
        with d2:
            if st.button("-25 kW", use_container_width=True):
                engine.intervene_demand_delta(-25.0)
        with d3:
            exact_kw = float(st.number_input("Exact kW", 0.0, 600.0, 300.0, 10.0, label_visibility="collapsed"))
            if st.button(f"Set {exact_kw:.0f} kW", use_container_width=True):
                engine.intervene_demand_set(exact_kw)
        with d4:
            if st.button("⚡ Spike 440 kW", use_container_width=True):
                engine.intervene_demand_spike(440.0, duration_hours=2.0)
        with d5:
            if st.button("🛑 Shutdown", use_container_width=True):
                engine.intervene_shutdown(duration_hours=2.0)
        with d6:
            if st.button("Clear Demand", use_container_width=True):
                engine.intervene_clear_demand()

        f1, f2, f3, f4, f5 = st.columns(5)
        with f1:
            if st.button("Gas 50% (3h)", use_container_width=True):
                engine.intervene_gas_ratio(0.5, duration_hours=3.0)
        with f2:
            if st.button("Gas Outage 0%", use_container_width=True):
                engine.intervene_gas_ratio(0.0, duration_hours=3.0)
        with f3:
            if st.button("Restore Gas", use_container_width=True):
                engine.intervene_gas_restore()
        with f4:
            d_label = "Disable Diesel" if engine.fuel_model.diesel_available else "Enable Diesel"
            if st.button(d_label, use_container_width=True):
                engine.intervene_diesel_available(not engine.fuel_model.diesel_available)
        with f5:
            l_label = "Disable LPG" if engine.fuel_model.lpg_available else "Enable LPG"
            if st.button(l_label, use_container_width=True):
                engine.intervene_lpg_available(not engine.fuel_model.lpg_available)

    # --- 4. Non-Blocking Live Fragment Ticker ---
    run_every = st.session_state.sim_tick_speed if engine.status == SimulationStatus.RUNNING else None

    @st.fragment(run_every=run_every)
    def _live_viewport() -> None:
        eng: SimulationEngine = st.session_state.sim_engine
        if eng.status == SimulationStatus.RUNNING:
            eng.step()

        clock_str = _format_sim_clock(eng.state.sim_time_hours)
        st.info(
            f"**Clock:** {clock_str} · **Status:** {eng.status.upper()} · "
            f"**Step:** {eng.state.step_index} / {eng.config.total_steps} · "
            f"**Controller:** {eng.config.controller_mode} · "
            f"**Active Mode:** {eng.state.last_mode or 'Standby'}"
        )

        st.markdown("**Live System Flow State**")
        st.plotly_chart(
            _create_system_flow_diagram(eng.state, eng.generator.rated_power_kw),
            use_container_width=True,
            config=PLOTLY_CONFIG,
        )

        df = eng.to_dataframe()
        if not df.empty:
            metrics = eng.get_metrics()
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Generated Energy", f"{metrics['generated_electricity_kwh']:,.0f} kWh")
            k2.metric(
                "Unserved Demand",
                f"{metrics['unserved_electricity_kwh']:,.0f} kWh",
                delta=f"{metrics['demand_satisfaction_pct']:.1f}% served",
                delta_color="normal" if metrics["unserved_electricity_kwh"] == 0 else "inverse",
            )
            k3.metric(
                "Operating Cost (BDT)",
                f"{metrics['total_operating_cost_bdt']:,.0f}",
                delta=f"{metrics['cost_per_kwh_bdt']:.2f} BDT/kWh",
                delta_color="off",
            )
            k4.metric("Total CO₂", f"{metrics['total_co2_kg']:,.0f} kg")

            st.markdown("**Live Demand vs. Generation**")
            st.plotly_chart(
                _create_power_chart(df, eng.generator.rated_power_kw),
                use_container_width=True,
                config=PLOTLY_CONFIG,
            )

            st.markdown("**Live Natural Gas Flow & Fuel Tanks**")
            st.plotly_chart(
                _create_gas_flow_chart(df, eng.config.gas_cutoff_m3_hr, eng.config.gas_resume_m3_hr),
                use_container_width=True,
                config=PLOTLY_CONFIG,
            )

        if eng.event_log:
            st.markdown("**Live Event & Intervention Log**")
            log_df = pd.DataFrame(reversed(eng.event_log))
            st.dataframe(log_df, use_container_width=True, hide_index=True)

    _live_viewport()


def _render_comparison_page(base_specs: dict[str, Any]) -> None:
    engine: SimulationEngine = st.session_state.sim_engine
    st.markdown("#### Compare Baseline vs. Greedy Smart vs. MILP Multi-Period Optimizer")
    st.caption(
        "Runs all 4 controllers on the exact same factory configuration, seed, tank limits, and switching rules."
    )

    if st.button("⚖️ Run 4-Controller Comparison", type="primary"):
        st.session_state.sim_opt_comparison = _run_all_controllers(engine.config, base_specs)

    runs = st.session_state.sim_opt_comparison
    if not runs:
        st.info("Click **⚖️ Run 4-Controller Comparison** to benchmark all controllers.")
        return

    rows = []
    for k in ("A", "B", "C", "MILP"):
        m = runs[k]["metrics"]
        rows.append(
            {
                "Controller": runs[k]["label"],
                "Generated (kWh)": round(m["generated_electricity_kwh"], 1),
                "Unserved (kWh)": round(m["unserved_electricity_kwh"], 1),
                "Diesel (L)": round(m["diesel_consumed_l"], 1),
                "NG (m³)": round(m["ng_consumed_m3"], 1),
                "LPG (kg)": round(m["lpg_consumed_kg"], 1),
                "Operating Cost (BDT)": round(m["total_operating_cost_bdt"], 0),
                "Cost / kWh (BDT)": round(m["cost_per_kwh_bdt"], 2),
                "CO₂ (kg)": round(m["total_co2_kg"], 1),
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    df_c = runs["C"]["df"]
    ex1, ex2 = st.columns(2)
    with ex1:
        st.download_button(
            label="Download Results CSV",
            data=df_c.to_csv(index=False).encode("utf-8"),
            file_name=f"sim_results_{engine.config.scenario_name}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with ex2:
        st.download_button(
            label="Download Config JSON",
            data=json.dumps(engine.config.to_dict(), indent=2).encode("utf-8"),
            file_name=f"sim_config_{engine.config.scenario_name}.json",
            mime="application/json",
            use_container_width=True,
        )


def render_simulator_tab(base_specs: dict[str, Any]) -> None:
    """Render the two-tab Live Factory Simulator & Optimizer Comparison UI."""
    _init_session_state(base_specs)
    tab_live, tab_compare = st.tabs(["1. Live Factory Simulator", "2. Controller Comparison"])
    with tab_live:
        _render_live_simulation_panel(base_specs)
    with tab_compare:
        _render_comparison_page(base_specs)
