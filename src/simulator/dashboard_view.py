"""
Streamlit UI components and Plotly visualizations for the Dynamic Simulator.

Kept modular so `app.py` preserves the existing Static Optimizer dashboard intact
while providing a full interactive Digital Twin simulation tab.
"""

from __future__ import annotations

import json
from typing import Any

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.optimizer import MODE_DIESEL, MODE_DUAL_LPG, MODE_DUAL_NG
from src.simulator.engine import SimulationEngine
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
        line_color="#64748B",
        annotation_text=f"Rated Capacity ({rated_kw:.0f} kW)",
        annotation_position="top left",
    )
    fig.update_layout(
        title="Electricity Demand vs. Actual Generation vs. Unserved Demand",
        xaxis_title="Simulation Time (hours)",
        yaxis_title="Power (kW)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=380,
        margin=dict(t=55, b=40, l=50, r=30),
    )
    return fig


def _create_fuel_supply_chart(df: pd.DataFrame) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=df["sim_time_hours"],
            y=df["gas_available_ratio"] * 100.0,
            name="Natural Gas Availability (%)",
            line=dict(color="#10B981", width=2.5),
            fill="tozeroy",
            fillcolor="rgba(16, 185, 129, 0.10)",
        ),
        secondary_y=False,
    )
    if df["diesel_inventory_l"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=df["sim_time_hours"],
                y=df["diesel_inventory_l"],
                name="Diesel Inventory (L)",
                line=dict(color="#EF4444", width=2, dash="dash"),
            ),
            secondary_y=True,
        )
    if df["lpg_inventory_kg"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=df["sim_time_hours"],
                y=df["lpg_inventory_kg"],
                name="LPG Inventory (kg)",
                line=dict(color="#F59E0B", width=2, dash="dot"),
            ),
            secondary_y=True,
        )
    fig.update_layout(
        title="Fuel Availability & Inventory Over Time",
        xaxis_title="Simulation Time (hours)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=340,
        margin=dict(t=55, b=40, l=50, r=50),
    )
    fig.update_yaxes(title_text="Gas Availability (%)", range=[0, 105], secondary_y=False)
    fig.update_yaxes(title_text="Fuel Inventory (L / kg)", secondary_y=True)
    return fig


def _create_consumption_cost_chart(df: pd.DataFrame) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=df["sim_time_hours"],
            y=df["diesel_l"],
            name="Diesel (L)",
            marker_color="#EF4444",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            x=df["sim_time_hours"],
            y=df["ng_m3"],
            name="Natural Gas (m³)",
            marker_color="#10B981",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            x=df["sim_time_hours"],
            y=df["lpg_kg"],
            name="LPG (kg)",
            marker_color="#F59E0B",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=df["sim_time_hours"],
            y=df["total_cost_bdt"],
            name="Operating Cost (BDT/step)",
            line=dict(color="#6366F1", width=2.5),
        ),
        secondary_y=True,
    )
    fig.update_layout(
        title="Fuel Consumption & Operating Cost per Step",
        barmode="group",
        xaxis_title="Simulation Time (hours)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        height=340,
        margin=dict(t=55, b=40, l=50, r=50),
    )
    fig.update_yaxes(title_text="Fuel Consumed (L / m³ / kg)", secondary_y=False)
    fig.update_yaxes(title_text="Cost (BDT)", secondary_y=True)
    return fig


def _create_utilization_chart(df: pd.DataFrame) -> go.Figure:
    colors = [MODE_COLORS.get(m, "#64748B") for m in df["mode"]]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=df["sim_time_hours"],
            y=df["utilization_pct"],
            marker_color=colors,
            name="Generator Utilization (%)",
            customdata=df["mode"],
            hovertemplate=(
                "Time: %{x:.2f} hr<br>"
                "Utilization: %{y:.1f}%<br>"
                "Mode: %{customdata}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        title="Generator Utilization (%) Colored by Operating Mode",
        xaxis_title="Simulation Time (hours)",
        yaxis_title="Utilization (%)",
        yaxis=dict(range=[0, 105]),
        height=320,
        margin=dict(t=50, b=40, l=50, r=30),
    )
    return fig


def render_simulator_tab(base_specs: dict[str, Any]) -> None:
    """Render the complete interactive Dynamic Simulator tab."""
    _init_session_state(base_specs)
    engine: SimulationEngine = st.session_state.sim_engine

    st.subheader("Dynamic Gas-to-Electricity Digital Twin")
    st.caption(
        "Time-stepped simulation of industrial electricity demand, factory-level natural gas "
        "availability, Diesel/LPG supply, Caterpillar C15 capacity constraints, and controller dispatch."
    )

    # --- Top Configuration & Scenario Panel ---
    with st.expander("Simulation Configuration & Scenario Setup", expanded=(len(engine.history) == 0)):
        scenarios = list_predefined_scenarios()
        scen_map = {s.key: s for s in scenarios}

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            selected_scen_key = st.selectbox(
                "Predefined Scenario",
                options=list(scen_map.keys()),
                format_func=lambda k: scen_map[k].title,
            )
            st.caption(scen_map[selected_scen_key].description)
        with col2:
            duration_hours = st.selectbox("Duration (hours)", [24, 48, 72, 168], index=0)
            dt_minutes = st.selectbox("Time Step (minutes)", [15, 30, 60], index=2)
        with col3:
            seed = int(st.number_input("Random Seed", min_value=0, max_value=999999, value=42, step=1))
            controller_mode = st.selectbox(
                "Controller Mode",
                ["optimizer", "baseline"],
                format_func=lambda m: "Optimizer (Smart Multi-Fuel)" if m == "optimizer" else "Baseline (NG + Diesel Only)",
            )
        with col4:
            demand_mult = st.slider("Demand Multiplier", 0.3, 1.8, 1.0, 0.05)
            gas_base = st.slider("Base Gas Availability (%)", 0, 100, 100, 5) / 100.0

        col5, col6, col7, col8 = st.columns(4)
        with col5:
            diesel_avail = st.checkbox("Diesel Available", value=True)
            lpg_avail = st.checkbox("LPG Available", value=True)
        with col6:
            track_diesel_tank = st.checkbox("Track Diesel Tank Inventory", value=False)
            diesel_tank_l = (
                float(st.number_input("Initial Diesel (L)", 0.0, 50000.0, 2000.0, 100.0))
                if track_diesel_tank
                else None
            )
        with col7:
            track_lpg_tank = st.checkbox("Track LPG Tank Inventory", value=False)
            lpg_tank_kg = (
                float(st.number_input("Initial LPG (kg)", 0.0, 50000.0, 1000.0, 100.0))
                if track_lpg_tank
                else None
            )
        with col8:
            noise_amp = st.slider("Demand Noise (±%)", 0, 15, 2, 1) / 100.0

        # Custom scheduled event builder
        st.markdown("**Add Custom Scheduled Event (Optional)**")
        ev_c1, ev_c2, ev_c3, ev_c4, ev_c5 = st.columns(5)
        with ev_c1:
            ev_type = st.selectbox(
                "Event Type",
                ["gas_outage", "gas_ramp", "demand_spike", "demand_shutdown"],
            )
        with ev_c2:
            ev_start = float(st.number_input("Start Hour", 0.0, float(duration_hours), 10.0, 0.5))
        with ev_c3:
            ev_end = float(st.number_input("End Hour", 0.0, float(duration_hours), 14.0, 0.5))
        with ev_c4:
            ev_val = float(st.number_input("Target Value (kW or ratio)", 0.0, 600.0, 0.0 if "gas" in ev_type else 440.0, 10.0))
        with ev_c5:
            if st.button("Add Scheduled Event"):
                st.session_state.sim_custom_events.append(
                    ScheduledEvent(
                        name=f"Custom {ev_type} ({ev_start}h-{ev_end}h)",
                        event_type=ev_type,
                        start_hour=ev_start,
                        end_hour=ev_end,
                        value=min(1.0, ev_val) if ev_type == "gas_outage" else ev_val,
                        from_value=1.0,
                        to_value=min(1.0, ev_val),
                    ).to_dict()
                )

        if st.session_state.sim_custom_events:
            st.caption(f"Custom events queued: {len(st.session_state.sim_custom_events)}")
            if st.button("Clear Custom Events"):
                st.session_state.sim_custom_events = []

        if st.button("Apply Configuration & Reset Engine", type="primary"):
            scen_def = get_predefined_scenario(selected_scen_key)
            base_cfg = SimulationConfig(
                duration_hours=float(duration_hours),
                dt_minutes=int(dt_minutes),
                seed=seed,
                controller_mode=controller_mode,
                demand_multiplier=demand_mult,
                demand_noise_amplitude=noise_amp,
                gas_base_ratio=gas_base,
                diesel_available=diesel_avail,
                lpg_available=lpg_avail,
                diesel_initial_inventory_l=diesel_tank_l,
                lpg_initial_inventory_kg=lpg_tank_kg,
            )
            cfg = scen_def.apply_to_config(base_cfg)
            cfg.demand_multiplier = demand_mult if selected_scen_key == "normal" else cfg.demand_multiplier
            cfg.scheduled_events.extend(st.session_state.sim_custom_events)
            st.session_state.sim_engine = SimulationEngine(config=cfg, specs=base_specs)
            engine = st.session_state.sim_engine
            st.success(f"Loaded scenario '{scen_def.title}' ({cfg.total_steps} steps).")

    # --- Execution & Live Manual Controls ---
    st.markdown("### Simulation Execution & Live Manual Controls")
    ctrl_col1, ctrl_col2, ctrl_col3, ctrl_col4, ctrl_col5 = st.columns(5)
    with ctrl_col1:
        if st.button("▶ Run Full Simulation", use_container_width=True):
            engine.run()
    with ctrl_col2:
        if st.button("⏭ Step (+1)", use_container_width=True):
            if engine.status == SimulationStatus.PAUSED:
                engine.resume()
            engine.step()
    with ctrl_col3:
        if st.button("⏸ Pause", use_container_width=True):
            engine.pause()
    with ctrl_col4:
        if st.button("▶ Resume", use_container_width=True):
            engine.resume()
    with ctrl_col5:
        if st.button("↺ Reset", use_container_width=True):
            engine.reset()

    # Manual mid-run intervention controls
    m1, m2, m3, m4 = st.columns(4)
    current_hr = engine.state.sim_time_hours
    with m1:
        if st.button("⚡ Trigger Demand Spike (440 kW, 2h)", use_container_width=True):
            engine.demand_model.trigger_spike(440.0, duration_hours=2.0, current_sim_hour=current_hr)
    with m2:
        if st.button("🛑 Production Shutdown (2h)", use_container_width=True):
            engine.demand_model.trigger_shutdown(duration_hours=2.0, current_sim_hour=current_hr)
    with m3:
        if st.button("🔥 Trigger Gas Outage (0%, 3h)", use_container_width=True):
            engine.fuel_model.trigger_gas_shortage(0.0, duration_hours=3.0, current_sim_hour=current_hr)
    with m4:
        if st.button("✅ Restore Normal Demand & Gas", use_container_width=True):
            engine.demand_model.clear_manual_override()
            engine.fuel_model.restore_gas()

    st.caption(
        f"Status: **{engine.status.upper()}** | "
        f"Step: **{engine.state.step_index} / {engine.config.total_steps}** | "
        f"Sim Time: **{engine.state.sim_time_hours:.2f} hr** | "
        f"Scenario: **{engine.config.scenario_name}** | "
        f"Controller: **{engine.config.controller_mode}**"
    )

    df = engine.to_dataframe()
    if df.empty:
        st.info("Click **Run Full Simulation** or **Step (+1)** to start generating time-series data.")
        return

    metrics = engine.get_metrics()

    # --- KPI Summary ---
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Generated Energy", f"{metrics['generated_electricity_kwh']:,.1f} kWh")
    k2.metric(
        "Unserved Energy",
        f"{metrics['unserved_electricity_kwh']:,.1f} kWh",
        delta=f"{metrics['demand_satisfaction_pct']:.1f}% served",
        delta_color="normal" if metrics["unserved_electricity_kwh"] == 0 else "inverse",
    )
    k3.metric("Operating Cost", f"{metrics['total_operating_cost_bdt']:,.0f} BDT")
    k4.metric("Cost / kWh", f"{metrics['cost_per_kwh_bdt']:.2f} BDT")
    k5.metric("Total CO₂", f"{metrics['total_co2_kg']:,.1f} kg")

    # --- Interactive Plotly Charts ---
    st.plotly_chart(_create_power_chart(df, engine.generator.rated_power_kw), use_container_width=True)

    c_left, c_right = st.columns(2)
    with c_left:
        st.plotly_chart(_create_fuel_supply_chart(df), use_container_width=True)
    with c_right:
        st.plotly_chart(_create_consumption_cost_chart(df), use_container_width=True)

    st.plotly_chart(_create_utilization_chart(df), use_container_width=True)

    # --- Save / Compare Runs & Export ---
    st.markdown("### Run Persistence & Comparison")
    s1, s2, s3 = st.columns([2, 1, 1])
    with s1:
        run_label = st.text_input(
            "Run Label for Comparison",
            value=f"{engine.config.scenario_name}_{engine.config.controller_mode}_seed{engine.config.seed}",
        )
    with s2:
        if st.button("Save Run to Comparison", use_container_width=True):
            st.session_state.sim_saved_runs[run_label] = metrics
            st.success(f"Saved '{run_label}'")
    with s3:
        st.download_button(
            label="Export Run CSV",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name=f"sim_{engine.config.scenario_name}.csv",
            mime="text/csv",
            use_container_width=True,
        )

    st.download_button(
        label="Export Config JSON",
        data=json.dumps(engine.config.to_dict(), indent=2).encode("utf-8"),
        file_name=f"config_{engine.config.scenario_name}.json",
        mime="application/json",
    )

    if st.session_state.sim_saved_runs:
        st.markdown("**Saved Run Comparison**")
        comp_df = compare_runs(st.session_state.sim_saved_runs)
        st.dataframe(comp_df, use_container_width=True, hide_index=True)

    with st.expander("Step-by-Step Simulation Log & Warnings"):
        st.dataframe(df, use_container_width=True, hide_index=True)
