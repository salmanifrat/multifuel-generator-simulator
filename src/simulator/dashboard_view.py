"""
Pure RMG Factory Simulator (Digital Twin) UI — Disconnected from Optimizer.

Simulates factory-floor electricity demand, natural gas flow (with hysteresis
limits), Diesel/LPG availability, and 400 kW generator capacity limits without
running any fuel-cost optimization. Produces a clean time-series stream ready
for an external optimizer or a 15/30/60-minute demand forecaster.
"""

from __future__ import annotations

import json
from typing import Any

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.simulator.engine import DieselBaselineController, SimulationEngine
from src.simulator.scenario_manager import (
    ScheduledEvent,
    get_predefined_scenario,
    list_predefined_scenarios,
)
from src.simulator.simulation_config import SimulationConfig
from src.simulator.state import SimulationStatus

PLOTLY_CONFIG = {"displayModeBar": False}


def _init_session_state(base_specs: dict[str, Any]) -> None:
    if "sim_engine" not in st.session_state:
        cfg = get_predefined_scenario("normal").apply_to_config(
            SimulationConfig(controller_mode="diesel_only")
        )
        st.session_state.sim_engine = SimulationEngine(
            config=cfg,
            specs=base_specs,
            controller=DieselBaselineController(),
        )
    if "sim_custom_events" not in st.session_state:
        st.session_state.sim_custom_events = []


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
                name="Over-Capacity Demand (>400 kW)",
                marker_color="rgba(239, 68, 68, 0.75)",
            )
        )
    fig.add_hline(
        y=rated_kw,
        line_dash="dot",
        line_color="#94A3B8",
        annotation_text=f"Generator Rated Limit: {rated_kw:.0f} kW",
        annotation_position="top left",
    )
    fig.update_layout(
        xaxis_title="Simulation Time (hours)",
        yaxis_title="Electricity Demand (kW)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=370,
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
        annotation_text=f"Low Cutoff: {cutoff_m3_hr:.1f} m³/hr",
        annotation_position="bottom left",
    )
    fig.add_hline(
        y=resume_m3_hr,
        line_dash="dash",
        line_color="#F59E0B",
        annotation_text=f"Resume Threshold: {resume_m3_hr:.1f} m³/hr",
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
        height=350,
        margin=dict(t=40, b=45, l=55, r=55 if has_inventory else 30),
    )
    fig.update_yaxes(title_text="Gas Flow (m³/hr)", rangemode="tozero", secondary_y=False)
    if has_inventory:
        fig.update_yaxes(title_text="Tank Inventory (L / kg)", secondary_y=True)
    return fig


def render_simulator_tab(base_specs: dict[str, Any]) -> None:
    """Render the standalone Pure RMG Factory Simulator (no optimizer attached)."""
    _init_session_state(base_specs)
    engine: SimulationEngine = st.session_state.sim_engine

    scenarios = list_predefined_scenarios()
    scen_map = {s.key: s for s in scenarios}

    # --- 1. Factory Scenario & Time Settings ---
    st.markdown("#### Factory Simulation Setup")
    c1, c2, c3 = st.columns([2.4, 1, 1])
    with c1:
        selected_scen_key = st.selectbox(
            "Scenario",
            options=list(scen_map.keys()),
            format_func=lambda k: scen_map[k].title.split(" (")[0],
            help="Choose a factory demand and gas-supply scenario.",
        )
    with c2:
        duration_hours = st.selectbox("Duration", [24, 48, 72, 168], format_func=lambda h: f"{h} hrs")
    with c3:
        dt_minutes = st.selectbox("Time Interval", [60, 30, 15], format_func=lambda m: f"{m} min")

    st.caption(scen_map[selected_scen_key].description)

    h1, h2, h3 = st.columns([1.4, 1, 1])
    with h1:
        hysteresis_on = st.checkbox(
            "Enable Gas Flow Switch Limits",
            value=True,
            help="Marks gas unusable below the low limit and usable again only above the resume limit.",
        )
    with h2:
        gas_cutoff = float(
            st.number_input("Low Cutoff (m³/hr)", min_value=0.0, max_value=80.0, value=5.0, step=0.5)
        )
    with h3:
        gas_resume = float(
            st.number_input("Resume Limit (m³/hr)", min_value=gas_cutoff, max_value=80.0, value=max(7.0, gas_cutoff), step=0.5)
        )

    # --- 2. Optional Advanced Parameters ---
    with st.expander("Advanced Factory Settings, Custom Events & Manual Overrides", expanded=False):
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

    # --- Primary Action Buttons ---
    act1, act2 = st.columns([2, 1])
    with act1:
        if st.button("▶ Run Factory Simulation", type="primary", use_container_width=True):
            scen_def = get_predefined_scenario(selected_scen_key)
            base_cfg = SimulationConfig(
                duration_hours=float(duration_hours),
                dt_minutes=int(dt_minutes),
                seed=seed,
                controller_mode="diesel_only",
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
            engine = SimulationEngine(
                config=cfg,
                specs=base_specs,
                controller=DieselBaselineController(),
            )
            engine.run()
            st.session_state.sim_engine = engine
    with act2:
        if st.button("↺ Reset", use_container_width=True):
            engine.reset()

    st.caption(
        f"Mode: **Standalone Factory Simulator (Optimizer Disconnected)** · "
        f"Status: **{engine.status.upper()}** · "
        f"Step **{engine.state.step_index}/{engine.config.total_steps}** · "
        f"Scenario: **{engine.config.scenario_name}**"
    )

    df = engine.to_dataframe()
    if df.empty:
        st.info("Click **▶ Run Factory Simulation** above to generate factory demand and gas-flow data.")
        return

    metrics = engine.get_metrics()
    gas_usable_pct = float(df["gas_switch_active"].mean() * 100.0)

    # --- 3. Clean 4-Card Factory KPIs ---
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Demand", f"{metrics['required_electricity_kwh']:,.0f} kWh")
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

    # --- 4. Factory Output Charts & Data Stream ---
    vtab1, vtab2, vtab3 = st.tabs(
        ["Factory Electricity Demand", "Natural Gas Flow & Limits", "Factory Data Stream (CSV/JSON)"]
    )

    with vtab1:
        st.markdown("**Factory Electricity Demand vs. 400 kW Generator Capacity**")
        st.plotly_chart(
            _create_factory_demand_chart(df, engine.generator.rated_power_kw),
            use_container_width=True,
            config=PLOTLY_CONFIG,
        )

    with vtab2:
        st.markdown("**Factory Natural Gas Flow (with Low Cutoff & Resume Thresholds)**")
        st.plotly_chart(
            _create_gas_flow_chart(
                df,
                engine.config.gas_cutoff_m3_hr,
                engine.config.gas_resume_m3_hr,
            ),
            use_container_width=True,
            config=PLOTLY_CONFIG,
        )

    with vtab3:
        factory_stream_cols = [
            "step_index",
            "sim_time_hours",
            "day",
            "hour_of_day",
            "demand_kw",
            "unserved_kw",
            "gas_flow_m3_hr",
            "gas_switch_active",
            "diesel_available",
            "lpg_available",
            "active_events",
            "warnings",
        ]
        stream_df = df[factory_stream_cols].rename(
            columns={
                "unserved_kw": "over_capacity_kw",
                "gas_switch_active": "gas_usable",
            }
        )

        st.markdown("**Export Factory Time-Series Stream (for External Optimizer / Forecaster)**")
        ex1, ex2 = st.columns(2)
        with ex1:
            st.download_button(
                label="Download Factory Stream CSV",
                data=stream_df.to_csv(index=False).encode("utf-8"),
                file_name=f"factory_stream_{engine.config.scenario_name}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with ex2:
            st.download_button(
                label="Download Factory Config JSON",
                data=json.dumps(engine.config.to_dict(), indent=2).encode("utf-8"),
                file_name=f"factory_config_{engine.config.scenario_name}.json",
                mime="application/json",
                use_container_width=True,
            )

        st.dataframe(stream_df, use_container_width=True, hide_index=True)
