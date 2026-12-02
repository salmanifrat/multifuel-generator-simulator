import React, { useState } from "react";
import { Scale } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ComparisonItem, SimConfig } from "../types";

interface Props {
  config: SimConfig;
  comparison: ComparisonItem[] | null;
  onRunCompare: () => Promise<void>;
}

const CONTROLLER_NOTES = [
  {
    name: "Diesel Baseline (Mode A)",
    summary: "Uses the 100% diesel-only operating strategy regardless of natural gas or LPG availability.",
  },
  {
    name: "Gas + Diesel Baseline (Mode B)",
    summary: "Uses Dual-Fuel (Diesel + NG) whenever gas is usable; otherwise falls back to 100% Diesel.",
  },
  {
    name: "Greedy Smart Optimizer (Mode C)",
    summary: "Selects the lowest-cost feasible & inventory-sustainable option at each individual step.",
  },
  {
    name: "MILP Multi-Period Optimizer",
    summary: "Optimizes decisions across a lookahead planning horizon subject to tank, capacity, and switching constraints (persists current state unless future values are supplied).",
  },
];

export const ComparisonPage: React.FC<Props> = ({ config, comparison, onRunCompare }) => {
  const [loading, setLoading] = useState(false);

  const handleRun = async () => {
    setLoading(true);
    try {
      await onRunCompare();
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 16 }}>Controller Comparison</div>
          <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 4 }}>
            Benchmark all 4 controllers on identical conditions (Scenario: <b>{config.scenario_name}</b>, Seed: <b>{config.seed}</b>, {config.duration_hours}h).
          </div>
        </div>
        <button className="btn btn-primary" onClick={handleRun} disabled={loading}>
          <Scale size={14} /> {loading ? "Running..." : "Run 4-Controller Comparison"}
        </button>
      </div>

      <div className="grid-2">
        {CONTROLLER_NOTES.map((c) => (
          <div key={c.name} className="panel-elevated">
            <div style={{ fontWeight: 700, fontSize: 13 }}>{c.name}</div>
            <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 4, lineHeight: 1.45 }}>{c.summary}</div>
          </div>
        ))}
      </div>

      {comparison && (
        <>
          <div className="panel">
            <div style={{ fontWeight: 700, fontSize: 13.5, marginBottom: 10 }}>
              Total Operating Cost Comparison (BDT)
            </div>
            <div style={{ width: "100%", height: 250 }}>
              <ResponsiveContainer>
                <BarChart
                  data={comparison.map((c) => ({
                    name: c.key === "MILP" ? "MILP Horizon" : `Mode ${c.key}`,
                    cost: Math.round(c.metrics.total_operating_cost_bdt),
                  }))}
                >
                  <CartesianGrid stroke="#1e2d3d" strokeDasharray="3 3" />
                  <XAxis dataKey="name" stroke="#94A3B3" fontSize={12} interval={0} />
                  <YAxis stroke="#94A3B3" fontSize={11} />
                  <Tooltip contentStyle={{ background: "#111B26", border: "1px solid #263746", fontSize: 12 }} />
                  <Bar dataKey="cost" name="Operating Cost (BDT)" fill="#4DA3FF" radius={[5, 5, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="panel table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Controller</th>
                  <th>Cost (BDT)</th>
                  <th>Cost/kWh</th>
                  <th>Generated (kWh)</th>
                  <th>Unserved (kWh)</th>
                  <th>Diesel (L)</th>
                  <th>NG (m³)</th>
                  <th>LPG (kg)</th>
                  <th>Util (%)</th>
                  <th>Switches</th>
                  <th>CO₂ (kg)</th>
                </tr>
              </thead>
              <tbody>
                {comparison.map((c) => (
                  <tr key={c.key}>
                    <td><b>{c.label}</b></td>
                    <td>{c.metrics.total_operating_cost_bdt.toLocaleString(undefined, { maximumFractionDigits: 0 })}</td>
                    <td>{c.metrics.cost_per_kwh_bdt.toFixed(2)}</td>
                    <td>{c.metrics.generated_electricity_kwh.toFixed(1)}</td>
                    <td style={{ color: c.metrics.unserved_electricity_kwh > 0 ? "var(--critical)" : "var(--success)" }}>
                      {c.metrics.unserved_electricity_kwh.toFixed(1)}
                    </td>
                    <td>{c.metrics.diesel_consumed_l.toFixed(1)}</td>
                    <td>{c.metrics.ng_consumed_m3.toFixed(1)}</td>
                    <td>{c.metrics.lpg_consumed_kg.toFixed(1)}</td>
                    <td>{c.metrics.avg_generator_utilization_pct.toFixed(1)}%</td>
                    <td>{c.metrics.mode_switches ?? 0}</td>
                    <td>{c.metrics.total_co2_kg.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
};
