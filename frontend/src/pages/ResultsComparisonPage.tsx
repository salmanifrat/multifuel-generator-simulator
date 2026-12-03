import React, { useState } from "react";
import { Download, Scale } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ComparisonItem, SimSnapshot } from "../types";

interface Props {
  snapshot: SimSnapshot;
  comparison: ComparisonItem[] | null;
  onRunCompare: () => Promise<void>;
}

export const ResultsComparisonPage: React.FC<Props> = ({
  snapshot,
  comparison,
  onRunCompare,
}) => {
  const [loading, setLoading] = useState(false);
  const { history, config } = snapshot;

  const handleRunCompare = async () => {
    setLoading(true);
    try {
      await onRunCompare();
    } finally {
      setLoading(false);
    }
  };

  const downloadJson = () => {
    const blob = new Blob([JSON.stringify(snapshot, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `digital_twin_${config.scenario_name}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {/* Header + Export */}
      <div className="panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 16 }}>Results & Controller Comparison</div>
          <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 3 }}>
            Compare all 4 dispatch strategies under identical conditions or inspect step-by-step engineering charts.
          </div>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button className="btn btn-primary" onClick={handleRunCompare} disabled={loading}>
            <Scale size={14} /> {loading ? "Comparing..." : "Run 4-Controller Comparison"}
          </button>
          <a className="btn" href="/api/export/csv" download>
            <Download size={14} /> Export CSV
          </a>
          <button className="btn" onClick={downloadJson}>
            <Download size={14} /> Export JSON
          </button>
        </div>
      </div>

      {/* Controller Comparison Section */}
      {comparison && (
        <div className="grid-2">
          <div className="panel">
            <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 10 }}>Operating Cost by Controller (BDT)</div>
            <div style={{ width: "100%", height: 240 }}>
              <ResponsiveContainer>
                <BarChart
                  data={comparison.map((c) => ({
                    name: c.key === "MILP" ? "MILP" : `Mode ${c.key}`,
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
            <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 10 }}>Comparison Summary</div>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Controller</th>
                  <th>Cost (BDT)</th>
                  <th>Cost/kWh</th>
                  <th>Unserved (kWh)</th>
                  <th>Diesel (L)</th>
                  <th>NG (m³)</th>
                  <th>LPG (kg)</th>
                  <th>CO₂ (kg)</th>
                </tr>
              </thead>
              <tbody>
                {comparison.map((c) => (
                  <tr key={c.key}>
                    <td><b>{c.label}</b></td>
                    <td className="mono">{c.metrics.total_operating_cost_bdt.toLocaleString(undefined, { maximumFractionDigits: 0 })}</td>
                    <td className="mono">{c.metrics.cost_per_kwh_bdt.toFixed(2)}</td>
                    <td className="mono" style={{ color: c.metrics.unserved_electricity_kwh > 0 ? "var(--critical)" : "var(--gas)" }}>
                      {c.metrics.unserved_electricity_kwh.toFixed(1)}
                    </td>
                    <td className="mono">{c.metrics.diesel_consumed_l.toFixed(1)}</td>
                    <td className="mono">{c.metrics.ng_consumed_m3.toFixed(1)}</td>
                    <td className="mono">{c.metrics.lpg_consumed_kg.toFixed(1)}</td>
                    <td className="mono">{c.metrics.total_co2_kg.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Time-Series Engineering Charts */}
      {history.length === 0 ? (
        <div className="panel" style={{ color: "var(--text-secondary)", fontSize: 13 }}>
          No simulation steps recorded yet. Run the simulation in <b>Live Simulation</b> to view time-series charts.
        </div>
      ) : (
        <div className="grid-2">
          <div className="panel">
            <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 8 }}>Demand vs. Generation & Unserved Power (kW)</div>
            <div style={{ width: "100%", height: 240 }}>
              <ResponsiveContainer>
                <AreaChart data={history}>
                  <CartesianGrid stroke="#1e2d3d" strokeDasharray="3 3" />
                  <XAxis dataKey="sim_time_hours" stroke="#94A3B3" fontSize={11} unit="h" />
                  <YAxis stroke="#94A3B3" fontSize={11} unit=" kW" />
                  <Tooltip contentStyle={{ background: "#111B26", border: "1px solid #263746", fontSize: 12 }} />
                  <Legend />
                  <Area type="monotone" dataKey="demand_kw" name="Demand (kW)" stroke="#4DA3FF" fill="rgba(77,163,255,0.12)" />
                  <Area type="monotone" dataKey="generated_kw" name="Generated (kW)" stroke="#36C98F" fill="rgba(54,201,143,0.12)" />
                  <Area type="monotone" dataKey="unserved_kw" name="Unserved (kW)" stroke="#F06464" fill="rgba(240,100,100,0.22)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="panel">
            <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 8 }}>Generator Loading (%) & Gas Flow (m³/hr)</div>
            <div style={{ width: "100%", height: 240 }}>
              <ResponsiveContainer>
                <LineChart data={history}>
                  <CartesianGrid stroke="#1e2d3d" strokeDasharray="3 3" />
                  <XAxis dataKey="sim_time_hours" stroke="#94A3B3" fontSize={11} unit="h" />
                  <YAxis stroke="#94A3B3" fontSize={11} />
                  <Tooltip contentStyle={{ background: "#111B26", border: "1px solid #263746", fontSize: 12 }} />
                  <Legend />
                  <Line type="monotone" dataKey="utilization_pct" name="Loading (%)" stroke="#E6A84A" dot={false} strokeWidth={2} />
                  <Line type="monotone" dataKey="gas_flow_m3_hr" name="Gas Flow (m³/hr)" stroke="#36C98F" dot={false} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="panel">
            <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 8 }}>Fuel Consumption per Step (L, m³, kg)</div>
            <div style={{ width: "100%", height: 240 }}>
              <ResponsiveContainer>
                <BarChart data={history}>
                  <CartesianGrid stroke="#1e2d3d" strokeDasharray="3 3" />
                  <XAxis dataKey="sim_time_hours" stroke="#94A3B3" fontSize={11} unit="h" />
                  <YAxis stroke="#94A3B3" fontSize={11} />
                  <Tooltip contentStyle={{ background: "#111B26", border: "1px solid #263746", fontSize: 12 }} />
                  <Legend />
                  <Bar dataKey="diesel_l" name="Diesel (L)" fill="#E6A84A" />
                  <Bar dataKey="ng_m3" name="Natural Gas (m³)" fill="#36C98F" />
                  <Bar dataKey="lpg_kg" name="LPG (kg)" fill="#A78BFA" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="panel">
            <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 8 }}>Operating Cost (BDT) & CO₂ Emissions (kg)</div>
            <div style={{ width: "100%", height: 240 }}>
              <ResponsiveContainer>
                <LineChart data={history}>
                  <CartesianGrid stroke="#1e2d3d" strokeDasharray="3 3" />
                  <XAxis dataKey="sim_time_hours" stroke="#94A3B3" fontSize={11} unit="h" />
                  <YAxis stroke="#94A3B3" fontSize={11} />
                  <Tooltip contentStyle={{ background: "#111B26", border: "1px solid #263746", fontSize: 12 }} />
                  <Legend />
                  <Line type="monotone" dataKey="total_cost_bdt" name="Step Cost (BDT)" stroke="#4DA3FF" dot={false} strokeWidth={2} />
                  <Line type="monotone" dataKey="co2_kg" name="CO₂ (kg)" stroke="#F0B44D" dot={false} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
