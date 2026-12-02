"""
Minimalistic, user-friendly Streamlit UI for the Dynamic Simulator (Digital Twin).

Designed to avoid visual clutter and text/legend overlaps:
- Clean primary control bar (Scenario, Duration, Time Step, Controller, Run/Reset)
- Advanced & live manual controls tucked cleanly into an expander
- Full-width Plotly charts with Streamlit headings (preventing modebar/title overlap)
- Sub-tabs for Power & Demand, Fuel & Cost, and Dispatch Log & Comparison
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
from src.simulator.metrics import compare_runs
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
        st.session_state.sim_engine = SimulationEngine(config=cfg, specs=base_specs)
    if "sim_saved_runs" not in st.session_state:
        st.session_state.sim_saved_runs = {}
    if "sim_custom_events" not in st.session_state:
        st.session_state.sim_custom_events = []


def _create_power_chart(df: pd.DataFrame, rated_kw: float) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["sim_time_hours"],
            y=df["demand_kw"],
            name="Requested Demand (kW)",
            line=dict(color="#3B82F6", width=2.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["sim_time_hours"],
            y=df["generated_kw"],
            name="Actual Generated (kW)",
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
                name="Unserved Demand (kW)",
                marker_color="rgba(239, 68, 68, 0.75)",
            )
        )
    fig.add_hline(
        y=rated_kw,
        line_dash="dot",
        line_color="#94A3B8",
        annotation_text=f"Rated Max: {rated_kw:.0f} kW",
        annotation_position="top left",
    )
    fig.update_layout(
        xaxis_title="Simulation Time (hours)",
        yaxis_title="Power (kW)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=370,
        margin=dict(t=40, b=45, l=55, r=30),
    )
    return fig


def _create_fuel_supply_chart(df: pd.DataFrame, cutoff_m3_hr: float, resume_m3_hr: float) -> go.Figure:
    has_inventory = df["diesel_inventory_l"].notna().any() or df["lpg_inventory_kg"].notna().any()
    fig = make_subplots(specs=[[{"secondary_y": has_inventory}]])

    fig.add_trace(
        go.Scatter(
            x=df["sim_time_hours"],
            y=df["gas_flow_m3_hr"],
            name="Gas Flow (m³/hr)",
            line=dict(color="#10B981", width=2.5),
            fill="tozeroy",
            fillcolor="rgba(16, 185, 129, 0.10)",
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
        height=330,
        margin=dict(t=40, b=45, l=55, r=55 if has_inventory else 30),
    )
    fig.update_yaxes(title_text="Gas Flow (m³/hr)", rangemode="tozero", secondary_y=False)
    if has_inventory:
        fig.update_yaxes(title_text="Tank Inventory (L / kg)", secondary_y=True)
    return fig


def _create_consumption_cost_chart(df: pd.DataFrame) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=df["sim_time_hours"], y=df["diesel_l"], name="Diesel (L)", marker_color="#EF4444"),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(x=df["sim_time_hours"], y=df["ng_m3"], name="Natural Gas (m³)", marker_color="#10B981"),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(x=df["sim_time_hours"], y=df["lpg_kg"], name="LPG (kg)", marker_color="#F59E0B"),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=df["sim_time_hours"],
            y=df["total_cost_bdt"],
            name="Step Cost (BDT)",
            line=dict(color="#6366F1", width=2.5),
        ),
        secondary_y=True,
    )
    fig.update_layout(
        barmode="group",
        xaxis_title="Simulation Time (hours)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=350,
        margin=dict(t=40, b=45, l=55, r=55),
    )
    fig.update_yaxes(title_text="Fuel Used (L / m³ / kg)", secondary_y=False)
    fig.update_yaxes(title_text="Operating Cost (BDT)", secondary_y=True)
    return fig


def _create_utilization_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for mode_name, color in MODE_COLORS.items():
        mask = df["mode"] == mode_name
        if mask.any():
            sub = df[mask]
            fig.add_trace(
                go.Bar(
                    x=sub["sim_time_hours"],
                    y=sub["utilization_pct"],
                    name=mode_name,
                    marker_color=color,
                    hovertemplate=(
                        f"<b>{mode_name}</b><br>"
                        "Time: %{x:.2f} hr<br>"
                        "Utilization: %{y:.1f}%<extra></extra>"
                    ),
                )
            )
    fig.update_layout(
        barmode="stack",
        xaxis_title="Simulation Time (hours)",
        yaxis_title="Utilization (%)",
        yaxis=dict(range=[0, 105]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=330,
        margin=dict(t=40, b=45, l=55, r=30),
    )
    return fig


def render_simulator_tab(base_specs: dict[str, Any]) -> None:
    """Render a clean, minimalistic Dynamic Simulator tab."""
    _init_session_state(base_specs)
    engine: SimulationEngine = st.session_state.sim_engine

    scenarios = list_predefined_scenarios()
    scen_map = {s.key: s for s in scenarios}

    # --- 1. Minimalistic Primary Control Bar ---
    st.markdown("#### Step 1: Choose Scenario & Gas Auto-Switch Limits")
    c1, c2, c3, c4 = st.columns([2.2, 1, 1, 1.4])
    with c1:
        selected_scen_key = st.selectbox(
            "Scenario",
            options=list(scen_map.keys()),
            format_func=lambda k: scen_map[k].title.split(" (")[0],
            help="Choose a predefined operating or disruption scenario.",
        )
    with c2:
        duration_hours = st.selectbox("Duration", [24, 48, 72, 168], format_func=lambda h: f"{h} hrs")
    with c3:
        dt_minutes = st.selectbox("Time Interval", [60, 30, 15], format_func=lambda m: f"{m} min")
    with c4:
        controller_labels = {
            "optimizer": "Smart Optimizer (C)",
            "baseline": "NG + Diesel Only (B)",
            "diesel_only": "100% Diesel Only (A)",
        }
        controller_mode = st.selectbox(
            "Operating Mode",
            ["optimizer", "baseline", "diesel_only"],
            format_func=lambda m: controller_labels[m],
        )

    st.caption(scen_map[selected_scen_key].description)

    h1, h2, h3 = st.columns([1.2, 1, 1])
    with h1:
        hysteresis_on = st.checkbox(
            "Enable Gas Flow Auto-Switch Gap",
            value=True,
            help="Prevents rapid switching: stops NG below the low limit and only resumes NG above the high limit.",
        )
    with h2:
        gas_cutoff = float(
            st.number_input("Stop NG below (m³/hr)", min_value=0.0, max_value=80.0, value=5.0, step=0.5)
        )
    with h3:
        gas_resume = float(
            st.number_input("Resume NG above (m³/hr)", min_value=gas_cutoff, max_value=80.0, value=max(7.0, gas_cutoff), step=0.5)
        )

    # --- 2. Optional Advanced Parameters & Live Interventions (Collapsed by Default) ---
    with st.expander("Advanced Parameters, Fuel Tanks & Live Manual Overrides", expanded=False):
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
                st.number_input(
                    "Target (kW or 0–1)",
                    0.0,
                    600.0,
                    0.0 if "gas" in ev_type else 440.0,
                    10.0,
                )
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

        st.divider()
        st.markdown("**Step-by-Step & Live Mid-Run Overrides**")
        s1, s2, s3, s4 = st.columns(4)
        with s1:
            if st.button("Step (+1)", use_container_width=True):
                if engine.status == SimulationStatus.PAUSED:
                    engine.resume()
                engine.step()
        with s2:
            if st.button("Pause", use_container_width=True):
                engine.pause()
        with s3:
            if st.button("Resume", use_container_width=True):
                engine.resume()
        with s4:
            if st.button("Reset Engine", use_container_width=True):
                engine.reset()

        m1, m2, m3, m4 = st.columns(4)
        cur_hr = engine.state.sim_time_hours
        with m1:
            if st.button("Spike 440 kW (2h)", use_container_width=True):
                engine.demand_model.trigger_spike(440.0, duration_hours=2.0, current_sim_hour=cur_hr)
        with m2:
            if st.button("Shutdown 0 kW (2h)", use_container_width=True):
                engine.demand_model.trigger_shutdown(duration_hours=2.0, current_sim_hour=cur_hr)
        with m3:
            if st.button("Gas Outage 0% (3h)", use_container_width=True):
                engine.fuel_model.trigger_gas_shortage(0.0, duration_hours=3.0, current_sim_hour=cur_hr)
        with m4:
            if st.button("Restore Normal", use_container_width=True):
                engine.demand_model.clear_manual_override()
                engine.fuel_model.restore_gas()

    # Helper to build config from current UI selections
    def _build_current_config(ctrl_mode: str | None = None) -> SimulationConfig:
        scen_def = get_predefined_scenario(selected_scen_key)
        base_cfg = SimulationConfig(
            duration_hours=float(duration_hours),
            dt_minutes=int(dt_minutes),
            seed=seed,
            controller_mode=ctrl_mode or controller_mode,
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
        return cfg

    # --- Primary Action Buttons ---
    act1, act2, act3 = st.columns([1.4, 1.6, 1])
    with act1:
        if st.button("▶ Run Simulation", type="primary", use_container_width=True):
            cfg = _build_current_config()
            engine = SimulationEngine(config=cfg, specs=base_specs)
            engine.run()
            st.session_state.sim_engine = engine
    with act2:
        if st.button("⚖️ Compare All 3 Modes (A vs. B vs. C)", use_container_width=True):
            cfg_a = _build_current_config("diesel_only")
            cfg_b = _build_current_config("baseline")
            cfg_c = _build_current_config("optimizer")
            eng_a = SimulationEngine(config=cfg_a, specs=base_specs, controller=DieselBaselineController())
            eng_b = SimulationEngine(config=cfg_b, specs=base_specs, controller=BaselineController())
            eng_c = SimulationEngine(config=cfg_c, specs=base_specs, controller=OptimizerController())
            eng_a.run()
            eng_b.run()
            eng_c.run()
            st.session_state.sim_engine = eng_c
            st.session_state.sim_saved_runs[f"{selected_scen_key}_A_diesel_only"] = eng_a.get_metrics()
            st.session_state.sim_saved_runs[f"{selected_scen_key}_B_dual_ng"] = eng_b.get_metrics()
            st.session_state.sim_saved_runs[f"{selected_scen_key}_C_optimizer"] = eng_c.get_metrics()
            engine = eng_c
    with act3:
        if st.button("↺ Reset", use_container_width=True):
            engine.reset()

    st.caption(
        f"Status: **{engine.status.upper()}** · "
        f"Step **{engine.state.step_index}/{engine.config.total_steps}** · "
        f"Scenario: **{engine.config.scenario_name}** · "
        f"Controller: **{engine.config.controller_mode}**"
    )

    df = engine.to_dataframe()
    if df.empty:
        st.info("Click **▶ Run Simulation** above to run the selected scenario and view results.")
        return

    metrics = engine.get_metrics()

    # --- 3. Clean 4-Card KPI Summary ---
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

    st.divider()

    # --- 4. Uncluttered Full-Width Visuals in Sub-Tabs ---
    vtab1, vtab2, vtab3 = st.tabs(
        ["Power & Unserved Demand", "Fuel Supply & Cost", "Generator & Run Comparison"]
    )

    with vtab1:
        st.markdown("**Electricity Demand vs. Actual Generation vs. Unserved Demand**")
        st.plotly_chart(
            _create_power_chart(df, engine.generator.rated_power_kw),
            use_container_width=True,
            config=PLOTLY_CONFIG,
        )

    with vtab2:
        st.markdown("**Natural Gas Flow (with Auto-Switch Limits) & Tank Inventory**")
        st.plotly_chart(
            _create_fuel_supply_chart(
                df,
                engine.config.gas_cutoff_m3_hr,
                engine.config.gas_resume_m3_hr,
            ),
            use_container_width=True,
            config=PLOTLY_CONFIG,
        )
        st.markdown("**Fuel Consumption & Operating Cost per Step**")
        st.plotly_chart(
            _create_consumption_cost_chart(df),
            use_container_width=True,
            config=PLOTLY_CONFIG,
        )

    with vtab3:
        st.markdown("**Generator Utilization (%) by Operating Mode**")
        st.plotly_chart(
            _create_utilization_chart(df),
            use_container_width=True,
            config=PLOTLY_CONFIG,
        )

        if st.session_state.sim_saved_runs:
            st.markdown("**Saved Run Comparison**")
            st.dataframe(compare_runs(st.session_state.sim_saved_runs), use_container_width=True, hide_index=True)

        st.markdown("**Export Simulation Data**")
        ex1, ex2 = st.columns(2)
        with ex1:
            st.download_button(
                label="Download Results CSV",
                data=df.to_csv(index=False).encode("utf-8"),
                file_name=f"sim_{engine.config.scenario_name}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with ex2:
            st.download_button(
                label="Download Config JSON",
                data=json.dumps(engine.config.to_dict(), indent=2).encode("utf-8"),
                file_name=f"config_{engine.config.scenario_name}.json",
                mime="application/json",
                use_container_width=True,
            )

        with st.expander("View Step-by-Step Log & Warnings"):
            st.dataframe(df, use_container_width=True, hide_index=True)
