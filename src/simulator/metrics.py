"""
Simulation output metrics, CSV/JSON persistence, and run comparison utilities.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd


def compute_simulation_metrics(history_df: pd.DataFrame, dt_hours: float, rated_power_kw: float) -> dict[str, Any]:
    """
    Compute comprehensive electricity, fuel, operational, economic, and CO2 metrics
    from a simulation history DataFrame.
    """
    if history_df.empty:
        return {
            "total_steps": 0,
            "duration_hours": 0.0,
            "required_electricity_kwh": 0.0,
            "generated_electricity_kwh": 0.0,
            "unserved_electricity_kwh": 0.0,
            "demand_satisfaction_pct": 100.0,
            "peak_demand_kw": 0.0,
            "average_demand_kw": 0.0,
            "diesel_consumed_l": 0.0,
            "ng_consumed_m3": 0.0,
            "lpg_consumed_kg": 0.0,
            "remaining_diesel_l": None,
            "remaining_lpg_kg": None,
            "total_fuel_cost_bdt": 0.0,
            "total_om_cost_bdt": 0.0,
            "total_operating_cost_bdt": 0.0,
            "cost_per_kwh_bdt": 0.0,
            "total_co2_kg": 0.0,
            "avg_generator_utilization_pct": 0.0,
            "gas_shortage_hours": 0.0,
            "unserved_hours": 0.0,
            "constraint_violation_steps": 0,
        }

    req_kwh = float((history_df["demand_kw"] * dt_hours).sum())
    gen_kwh = float((history_df["generated_kw"] * dt_hours).sum())
    unserved_kwh = float((history_df["unserved_kw"] * dt_hours).sum())
    satisfaction_pct = (gen_kwh / req_kwh * 100.0) if req_kwh > 0 else 100.0

    total_fuel_cost = float(history_df["fuel_cost_bdt"].sum())
    total_om_cost = float(history_df["om_cost_bdt"].sum())
    total_op_cost = float(history_df["total_cost_bdt"].sum())
    cost_per_kwh = (total_op_cost / gen_kwh) if gen_kwh > 0 else 0.0

    last_row = history_df.iloc[-1]
    remaining_diesel = (
        None if pd.isna(last_row["diesel_inventory_l"]) else float(last_row["diesel_inventory_l"])
    )
    remaining_lpg = (
        None if pd.isna(last_row["lpg_inventory_kg"]) else float(last_row["lpg_inventory_kg"])
    )

    gas_shortage_steps = int((history_df["gas_available_ratio"] < 1.0).sum())
    unserved_steps = int((history_df["unserved_kw"] > 1e-6).sum())
    warning_steps = int((history_df["warnings"].fillna("") != "").sum())

    return {
        "total_steps": int(len(history_df)),
        "duration_hours": round(len(history_df) * dt_hours, 2),
        "required_electricity_kwh": round(req_kwh, 2),
        "generated_electricity_kwh": round(gen_kwh, 2),
        "unserved_electricity_kwh": round(unserved_kwh, 2),
        "demand_satisfaction_pct": round(satisfaction_pct, 2),
        "peak_demand_kw": round(float(history_df["demand_kw"].max()), 2),
        "average_demand_kw": round(float(history_df["demand_kw"].mean()), 2),
        "diesel_consumed_l": round(float(history_df["diesel_l"].sum()), 2),
        "ng_consumed_m3": round(float(history_df["ng_m3"].sum()), 2),
        "lpg_consumed_kg": round(float(history_df["lpg_kg"].sum()), 2),
        "remaining_diesel_l": None if remaining_diesel is None else round(remaining_diesel, 2),
        "remaining_lpg_kg": None if remaining_lpg is None else round(remaining_lpg, 2),
        "total_fuel_cost_bdt": round(total_fuel_cost, 2),
        "total_om_cost_bdt": round(total_om_cost, 2),
        "total_operating_cost_bdt": round(total_op_cost, 2),
        "cost_per_kwh_bdt": round(cost_per_kwh, 2),
        "total_co2_kg": round(float(history_df["co2_kg"].sum()), 2),
        "avg_generator_utilization_pct": round(float(history_df["utilization_pct"].mean()), 2),
        "gas_shortage_hours": round(gas_shortage_steps * dt_hours, 2),
        "unserved_hours": round(unserved_steps * dt_hours, 2),
        "constraint_violation_steps": warning_steps,
        "rated_power_kw": rated_power_kw,
    }


def export_results_csv(history_df: pd.DataFrame, path: str | Path) -> Path:
    """Save simulation time-series history to a CSV file (never overwriting load_profile.csv)."""
    target = Path(path)
    if target.name == "load_profile.csv" and target.parent.name == "data":
        raise ValueError("Refusing to overwrite baseline data/load_profile.csv.")
    target.parent.mkdir(parents=True, exist_ok=True)
    history_df.to_csv(target, index=False)
    return target


def load_results_csv(path: str | Path) -> pd.DataFrame:
    """Reload a previously exported simulation history CSV."""
    return pd.read_csv(path)


def compare_runs(labeled_metrics: dict[str, dict[str, Any]]) -> pd.DataFrame:
    """Build a side-by-side comparison DataFrame across multiple simulation runs."""
    rows = []
    for label, m in labeled_metrics.items():
        rows.append({"run": label, **m})
    return pd.DataFrame(rows)
