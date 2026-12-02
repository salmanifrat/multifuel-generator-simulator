"""
Two-page Digital Twin UI:
1. Factory Simulator — Models real-life RMG factory demand, gas flow & disruptions.
2. Optimizer Results — Runs Mode A, B, and C on the exact simulated factory data
   and shows how the optimizer responded at every step.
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
from src.simulator.scenario_manager import (
    ScheduledEvent,
    get_predefined_scenario,
    list_predefined_scenarios,
)
from src.simulator.simulation_config import SimulationConfig
from src.simulator.state import SimulationStatus

MODE_COLORS = {
    MODE_DUAL_NG: "#10B981",
    MODE_DUAL_LPG: "#F59E0B",
    MODE_DIESEL: "#EF4444",
}

PLOTLY_CONFIG = {"displayModeBar": False}


def _init_session_state(base_specs: dict[str, Any]) -> None:
    if "sim_engine" not in st.session_state:
        cfg = get_predefined_scenario("normal").apply_to_config(SimulationConfig())
        st.session_state.sim_engine = SimulationEngine(
            config=cfg,
            specs=base_specs,
            controller=OptimizerController(),
        )
    if "sim_custom_events" not in st.session_state:
        st.session_state.sim_custom_events = []
    if "sim_opt_comparison" not in st.session_state:
        st.session_state.sim_opt_comparison = None


def _run_all_three_modes(cfg: SimulationConfig, base_specs: dict[str, Any]) -> dict[str, Any]:
    """Run Mode A, Mode B, and Mode C on the exact same factory simulation config & seed."""
    runs = {}
    for key, label, ctrl in [
        ("A", "Mode A: 100% Diesel Only", DieselBaselineController()),
        ("B", "Mode B: NG + Diesel Only", BaselineController()),
        ("C", "Mode C: Smart Optimizer", OptimizerController()),
    ]:
        mode_cfg = SimulationConfig.from_dict(cfg.to_dict())
        mode_cfg.controller_mode = {"A": "diesel_only", "B": "baseline", "C": "optimizer"}[key]
        eng = SimulationEngine(config=mode_cfg, specs=base_specs, controller=ctrl)
        df = eng.run()
        runs[key] = {"label": label, "engine": eng, "df": df, "metrics": eng.get_metrics()}
    return runs


def _create_factory_demand_chart(df: pd.DataFrame, rated_kw: float) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["sim_time_hours"],
            y=df["demand_kw"],
            name="Factory Demand (kW)",
            line=dict(color="#3B82F6", width=2.5),
            fill="tozeroy",
            fillcolor="rgba(59, 130, 246, 0.12)",
        )
    )
    if (df["unserved_kw"] > 0).any():
        fig.add_trace(
            go.Bar(
                x=df["sim_time_hours"],
                y=df["unserved_kw"],
                name="Over-Capacity (>400 kW)",
                marker_color="rgba(239, 68, 68, 0.75)",
            )
        )
    fig.add_hline(
        y=rated_kw,
        line_dash="dot",
        line_color="#94A3B8",
        annotation_text=f"Generator Max: {rated_kw:.0f} kW",
        annotation_position="top left",
    )
    fig.update_layout(
        xaxis_title="Simulation Time (hours)",
        yaxis_title="Electricity Demand (kW)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=360,
        margin=dict(t=40, b=45, l=55, r=30),
    )
    return fig


def _create_gas_flow_chart(df: pd.DataFrame, cutoff_m3_hr: float, resume_m3_hr: float) -> go.Figure:
    has_inventory = df["diesel_inventory_l"].notna().any() or df["lpg_inventory_kg"].notna().any()
    fig = make_subplots(specs=[[{"secondary_y": has_inventory}]])

    fig.add_trace(
        go.Scatter(
            x=df["sim_time_hours"],
            y=df["gas_flow_m3_hr"],
            name="Factory Gas Flow (m³/hr)",
            line=dict(color="#10B981", width=2.5),
            fill="tozeroy",
            fillcolor="rgba(16, 185, 129, 0.12)",
        ),
        secondary_y=False,
    )
    fig.add_hline(
        y=cutoff_m3_hr,
        line_dash="dot",
        line_color="#EF4444",
        annotation_text=f"Stop NG < {cutoff_m3_hr:.1f} m³/hr",
        annotation_position="bottom left",
    )
    fig.add_hline(
        y=resume_m3_hr,
        line_dash="dash",
        line_color="#F59E0B",
        annotation_text=f"Resume NG >= {resume_m3_hr:.1f} m³/hr",
        annotation_position="top left",
    )

    if df["diesel_inventory_l"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=df["sim_time_hours"],
                y=df["diesel_inventory_l"],
                name="Diesel Tank (L)",
                line=dict(color="#EF4444", width=2, dash="dash"),
            ),
            secondary_y=True,
        )
    if df["lpg_inventory_kg"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=df["sim_time_hours"],
                y=df["lpg_inventory_kg"],
                name="LPG Tank (kg)",
                line=dict(color="#F59E0B", width=2, dash="dot"),
            ),
            secondary_y=True,
        )

    fig.update_layout(
        xaxis_title="Simulation Time (hours)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=340,
        margin=dict(t=40, b=45, l=55, r=55 if has_inventory else 30),
    )
    fig.update_yaxes(title_text="Gas Flow (m³/hr)", rangemode="tozero", secondary_y=False)
    if has_inventory:
        fig.update_yaxes(title_text="Tank Inventory (L / kg)", secondary_y=True)
    return fig


def _create_optimizer_dispatch_chart(df_c: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for mode_name, color in MODE_COLORS.items():
        mask = df_c["mode"] == mode_name
        if mask.any():
            sub = df_c[mask]
            fig.add_trace(
                go.Bar(
                    x=sub["sim_time_hours"],
                    y=sub["generated_kw"],
                    name=mode_name,
                    marker_color=color,
                    customdata=sub["total_cost_bdt"],
                    hovertemplate=(
                        f"<b>{mode_name}</b><br>"
                        "Time: %{x:.2f} hr<br>"
                        "Generated: %{y:.1f} kW<br>"
                        "Step Cost: %{customdata:,.0f} BDT<extra></extra>"
                    ),
                )
            )
    fig.update_layout(
        barmode="stack",
        xaxis_title="Simulation Time (hours)",
        yaxis_title="Generator Output (kW)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=350,
        margin=dict(t=40, b=45, l=55, r=30),
    )
    return fig


def _create_mode_cost_bar_chart(runs: dict[str, Any]) -> go.Figure:
    labels = [runs[k]["label"] for k in ("A", "B", "C")]
    costs = [runs[k]["metrics"]["total_operating_cost_bdt"] for k in ("A", "B", "C")]
    colors = ["#EF4444", "#6366F1", "#10B981"]
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=costs,
            marker_color=colors,
            text=[f"{c:,.0f} BDT" for c in costs],
            textposition="outside",
        )
    )
    fig.update_layout(
        yaxis_title="Total Operating Cost (BDT)",
        yaxis=dict(range=[0, max(costs) * 1.18 if max(costs) > 0 else 100]),
        height=320,
        margin=dict(t=30, b=45, l=55, r=30),
    )
    return fig


def _render_factory_page(base_specs: dict[str, Any]) -> None:
    engine: SimulationEngine = st.session_state.sim_engine
    scenarios = list_predefined_scenarios()
    scen_map = {s.key: s for s in scenarios}

    st.markdown("#### 1. Configure Factory Conditions")
    c1, c2, c3 = st.columns([2.4, 1, 1])
    with c1:
        selected_scen_key = st.selectbox(
            "Factory Scenario",
            options=list(scen_map.keys()),
            format_func=lambda k: scen_map[k].title.split(" (")[0],
            help="Choose a factory demand & gas-supply scenario.",
        )
    with c2:
        duration_hours = st.selectbox("Duration", [24, 48, 72, 168], format_func=lambda h: f"{h} hrs")
    with c3:
        dt_minutes = st.selectbox("Time Interval", [60, 30, 15], format_func=lambda m: f"{m} min")

    st.caption(scen_map[selected_scen_key].description)

    h1, h2, h3 = st.columns([1.4, 1, 1])
    with h1:
        hysteresis_on = st.checkbox(
            "Enable Gas Flow Auto-Switch Gap",
            value=True,
            help="Stops NG below the low cutoff and resumes NG only above the resume limit.",
        )
    with h2:
        gas_cutoff = float(
            st.number_input(
                "Stop NG below (m³/hr)",
                min_value=0.0,
                max_value=76.16,
                value=24.22,
                step=0.5,
                help="Calculated C15 25%-load dual-fuel NG requirement: 34.6 L/hr × 70% = 24.22 m³/hr.",
            )
        )
    with h3:
        gas_resume = float(
            st.number_input(
                "Resume NG above (m³/hr)",
                min_value=gas_cutoff,
                max_value=76.16,
                value=max(26.64, gas_cutoff),
                step=0.5,
                help="10% stability margin above the 24.22 m³/hr minimum-load NG requirement.",
            )
        )

    with st.expander("Advanced Factory Settings & Custom Events", expanded=False):
        a1, a2, a3, a4 = st.columns(4)
        with a1:
            seed = int(st.number_input("Random Seed", min_value=0, max_value=999999, value=42, step=1))
        with a2:
            demand_mult = st.slider("Demand Multiplier", 0.3, 1.8, 1.0, 0.05)
        with a3:
            gas_base = st.slider("Base Gas Supply (%)", 0, 100, 100, 5) / 100.0
        with a4:
            noise_amp = st.slider("Demand Noise (±%)", 0, 15, 2, 1) / 100.0

        f1, f2, f3, f4 = st.columns(4)
        with f1:
            diesel_avail = st.checkbox("Diesel Available", value=True)
        with f2:
            lpg_avail = st.checkbox("LPG Available", value=True)
        with f3:
            track_diesel_tank = st.checkbox("Limit Diesel Tank", value=False)
            diesel_tank_l = (
                float(st.number_input("Diesel Tank (L)", 0.0, 50000.0, 2000.0, 100.0))
                if track_diesel_tank
                else None
            )
        with f4:
            track_lpg_tank = st.checkbox("Limit LPG Tank", value=False)
            lpg_tank_kg = (
                float(st.number_input("LPG Tank (kg)", 0.0, 50000.0, 1000.0, 100.0))
                if track_lpg_tank
                else None
            )

        st.divider()
        st.markdown("**Schedule a Custom Event**")
        ev1, ev2, ev3, ev4, ev5 = st.columns([1.4, 1, 1, 1.2, 1])
        with ev1:
            ev_type = st.selectbox("Type", ["gas_outage", "gas_ramp", "demand_spike", "demand_shutdown"])
        with ev2:
            ev_start = float(st.number_input("Start (hr)", 0.0, float(duration_hours), 10.0, 0.5))
        with ev3:
            ev_end = float(st.number_input("End (hr)", 0.0, float(duration_hours), 14.0, 0.5))
        with ev4:
            ev_val = float(
                st.number_input("Target (kW or 0–1)", 0.0, 600.0, 0.0 if "gas" in ev_type else 440.0, 10.0)
            )
        with ev5:
            st.write("")
            if st.button("Queue Event", use_container_width=True):
                st.session_state.sim_custom_events.append(
                    ScheduledEvent(
                        name=f"{ev_type} ({ev_start}h–{ev_end}h)",
                        event_type=ev_type,
                        start_hour=ev_start,
                        end_hour=ev_end,
                        value=min(1.0, ev_val) if ev_type == "gas_outage" else ev_val,
                        from_value=1.0,
                        to_value=min(1.0, ev_val),
                    ).to_dict()
                )
        if st.session_state.sim_custom_events:
            st.caption(f"Queued custom events: {len(st.session_state.sim_custom_events)}")
            if st.button("Clear Queued Events"):
                st.session_state.sim_custom_events = []

    act1, act2 = st.columns([2, 1])
    with act1:
        if st.button("▶ Run Factory Simulation & Evaluate Optimizer", type="primary", use_container_width=True):
            scen_def = get_predefined_scenario(selected_scen_key)
            base_cfg = SimulationConfig(
                duration_hours=float(duration_hours),
                dt_minutes=int(dt_minutes),
                seed=seed,
                controller_mode="optimizer",
                demand_multiplier=demand_mult,
                demand_noise_amplitude=noise_amp,
                gas_base_ratio=gas_base,
                gas_hysteresis_enabled=hysteresis_on,
                gas_cutoff_m3_hr=gas_cutoff,
                gas_resume_m3_hr=gas_resume,
                diesel_available=diesel_avail,
                lpg_available=lpg_avail,
                diesel_initial_inventory_l=diesel_tank_l,
                lpg_initial_inventory_kg=lpg_tank_kg,
            )
            cfg = scen_def.apply_to_config(base_cfg)
            if selected_scen_key == "normal":
                cfg.demand_multiplier = demand_mult
            cfg.scheduled_events.extend(st.session_state.sim_custom_events)

            runs = _run_all_three_modes(cfg, base_specs)
            st.session_state.sim_opt_comparison = runs
            st.session_state.sim_engine = runs["C"]["engine"]
            engine = st.session_state.sim_engine
    with act2:
        if st.button("↺ Reset", use_container_width=True):
            engine.reset()
            st.session_state.sim_opt_comparison = None

    df = engine.to_dataframe()
    if df.empty:
        st.info("Click **▶ Run Factory Simulation & Evaluate Optimizer** to simulate your factory and inspect results in the **Optimizer Results** tab.")
        return

    metrics = engine.get_metrics()
    gas_usable_pct = float(df["gas_switch_active"].mean() * 100.0)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Factory Demand", f"{metrics['required_electricity_kwh']:,.0f} kWh")
    k2.metric(
        "Peak Demand",
        f"{metrics['peak_demand_kw']:,.1f} kW",
        delta=f"Avg {metrics['average_demand_kw']:,.1f} kW",
        delta_color="off",
    )
    k3.metric(
        "Over-Capacity (>400 kW)",
        f"{metrics['unserved_electricity_kwh']:,.0f} kWh",
        delta=f"{metrics['demand_satisfaction_pct']:.1f}% within limit",
        delta_color="normal" if metrics["unserved_electricity_kwh"] == 0 else "inverse",
    )
    k4.metric("Gas Usable Time", f"{gas_usable_pct:.1f}%")

    st.divider()
    st.markdown("**Simulated Factory Electricity Demand**")
    st.plotly_chart(
        _create_factory_demand_chart(df, engine.generator.rated_power_kw),
        use_container_width=True,
        config=PLOTLY_CONFIG,
    )
    st.markdown("**Simulated Natural Gas Flow & Auto-Switch Thresholds**")
    st.plotly_chart(
        _create_gas_flow_chart(df, engine.config.gas_cutoff_m3_hr, engine.config.gas_resume_m3_hr),
        use_container_width=True,
        config=PLOTLY_CONFIG,
    )


def _render_optimizer_results_page() -> None:
    runs = st.session_state.sim_opt_comparison
    if not runs:
        st.info("Run a simulation on the **Factory Simulator** tab first to see how the Optimizer responded to your simulated factory.")
        return

    m_a = runs["A"]["metrics"]
    m_b = runs["B"]["metrics"]
    m_c = runs["C"]["metrics"]
    df_c = runs["C"]["df"]

    sav_vs_a = m_a["total_operating_cost_bdt"] - m_c["total_operating_cost_bdt"]
    sav_vs_a_pct = (sav_vs_a / m_a["total_operating_cost_bdt"] * 100.0) if m_a["total_operating_cost_bdt"] > 0 else 0.0
    sav_vs_b = m_b["total_operating_cost_bdt"] - m_c["total_operating_cost_bdt"]
    co2_saved = m_a["total_co2_kg"] - m_c["total_co2_kg"]

    st.markdown("#### How the Optimizer Responded to Your Simulated Factory")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric(
        "Optimizer Cost (Mode C)",
        f"{m_c['total_operating_cost_bdt']:,.0f}",
        delta=f"{m_c['cost_per_kwh_bdt']:.2f} BDT/kWh",
        delta_color="off",
    )
    k2.metric(
        "Saved vs. Mode A (Diesel)",
        f"{sav_vs_a:,.0f} BDT",
        delta=f"{sav_vs_a_pct:.1f}% lower cost",
    )
    k3.metric(
        "Saved vs. Mode B (NG-Only)",
        f"{sav_vs_b:,.0f} BDT",
        delta="LPG dispatch advantage",
        delta_color="off",
    )
    k4.metric("CO₂ Reduced vs. Mode A", f"{co2_saved:,.0f} kg")

    st.divider()
    st.markdown("**Mode C Dispatch Decisions Over Simulated Time**")
    st.plotly_chart(_create_optimizer_dispatch_chart(df_c), use_container_width=True, config=PLOTLY_CONFIG)

    st.markdown("**3-Mode Cost Comparison on Identical Factory Conditions**")
    st.plotly_chart(_create_mode_cost_bar_chart(runs), use_container_width=True, config=PLOTLY_CONFIG)

    comp_rows = []
    for k in ("A", "B", "C"):
        m = runs[k]["metrics"]
        comp_rows.append(
            {
                "Mode": runs[k]["label"],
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
    st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)

    st.markdown("**Step-by-Step Optimizer Decision Log**")
    log_df = df_c[
        [
            "sim_time_hours",
            "demand_kw",
            "generated_kw",
            "unserved_kw",
            "gas_flow_m3_hr",
            "gas_switch_active",
            "mode",
            "total_cost_bdt",
            "warnings",
        ]
    ].rename(
        columns={
            "sim_time_hours": "Time (hr)",
            "demand_kw": "Demand (kW)",
            "generated_kw": "Generated (kW)",
            "unserved_kw": "Unserved (kW)",
            "gas_flow_m3_hr": "Gas Flow (m³/hr)",
            "gas_switch_active": "Gas Usable",
            "mode": "Chosen Mode",
            "total_cost_bdt": "Step Cost (BDT)",
            "warnings": "Events / Warnings",
        }
    )
    st.dataframe(log_df, use_container_width=True, hide_index=True)

    ex1, ex2 = st.columns(2)
    with ex1:
        st.download_button(
            label="Download Optimizer Results CSV",
            data=df_c.to_csv(index=False).encode("utf-8"),
            file_name=f"optimizer_results_{runs['C']['engine'].config.scenario_name}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with ex2:
        st.download_button(
            label="Download Simulation Config JSON",
            data=json.dumps(runs["C"]["engine"].config.to_dict(), indent=2).encode("utf-8"),
            file_name=f"sim_config_{runs['C']['engine'].config.scenario_name}.json",
            mime="application/json",
            use_container_width=True,
        )


def render_simulator_tab(base_specs: dict[str, Any]) -> None:
    """Render the two-tab Factory Simulator & Optimizer Results workspace."""
    _init_session_state(base_specs)
    tab_factory, tab_results = st.tabs(["1. Factory Simulator", "2. Optimizer Results"])
    with tab_factory:
        _render_factory_page(base_specs)
    with tab_results:
        _render_optimizer_results_page()
