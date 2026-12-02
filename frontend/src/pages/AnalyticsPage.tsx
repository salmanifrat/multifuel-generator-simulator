import React from "react";
import { Download } from "lucide-react";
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
import type { SimSnapshot } from "../types";

interface Props {
  snapshot: SimSnapshot;
}

export const AnalyticsPage: React.FC<Props> = ({ snapshot }) => {
  const { history, config } = snapshot;

  const downloadJson = () => {
    const blob = new Blob([JSON.stringify(snapshot, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `digital_twin_${config.scenario_name}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (history.length === 0) {
    return (
      <div className="panel">
        <div style={{ fontWeight: 700, fontSize: 15 }}>Analytics & Reports</div>
        <div style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 6 }}>
          No simulation steps recorded yet. Run or step the simulation in <b>Live Digital Twin</b> first.
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 16 }}>Analytics & Engineering Reports</div>
          <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 3 }}>
            All charts reflect actual Python engine calculations ({history.length} steps, {config.dt_minutes}-min interval).
          </div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <a className="btn btn-primary" href="/api/export/csv" download>
            <Download size={14} /> Export CSV
          </a>
          <button className="btn" onClick={downloadJson}>
            <Download size={14} /> Export JSON
          </button>
        </div>
      </div>

      <div className="grid-2">
        <div className="panel">
          <div style={{ fontWeight: 600, fontSize: 13.5 }}>Demand vs. Generation & Unserved Power (kW)</div>
          <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginBottom: 8 }}>Instantaneous power requested vs. supplied by Caterpillar C15.</div>
          <div style={{ width: "100%", height: 240 }}>
            <ResponsiveContainer>
              <AreaChart data={history}>
                <CartesianGrid stroke="#1e2d3d" strokeDasharray="3 3" />
                <XAxis dataKey="sim_time_hours" stroke="#94A3B3" fontSize={11} unit="h" />
                <YAxis stroke="#94A3B3" fontSize={11} unit=" kW" />
                <Tooltip contentStyle={{ background: "#111B26", border: "1px solid #263746", fontSize: 12 }} />
                <Legend />
                <Area type="monotone" dataKey="demand_kw" name="Demand (kW)" stroke="#4DA3FF" fill="rgba(77,163,255,0.12)" />
                <Area type="monotone" dataKey="generated_kw" name="Generated (kW)" stroke="#39C98A" fill="rgba(57,201,138,0.12)" />
                <Area type="monotone" dataKey="unserved_kw" name="Unserved (kW)" stroke="#F06464" fill="rgba(240,100,100,0.22)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel">
          <div style={{ fontWeight: 600, fontSize: 13.5 }}>Natural Gas Flow (m³/hr) & Generator Loading (%)</div>
          <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginBottom: 8 }}>Tracks gas availability alongside generator load factor.</div>
          <div style={{ width: "100%", height: 240 }}>
            <ResponsiveContainer>
              <LineChart data={history}>
                <CartesianGrid stroke="#1e2d3d" strokeDasharray="3 3" />
                <XAxis dataKey="sim_time_hours" stroke="#94A3B3" fontSize={11} unit="h" />
                <YAxis stroke="#94A3B3" fontSize={11} />
                <Tooltip contentStyle={{ background: "#111B26", border: "1px solid #263746", fontSize: 12 }} />
                <Legend />
                <Line type="monotone" dataKey="gas_flow_m3_hr" name="Gas Flow (m³/hr)" stroke="#36C98F" dot={false} strokeWidth={2} />
                <Line type="monotone" dataKey="utilization_pct" name="Loading (%)" stroke="#E6A84A" dot={false} strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel">
          <div style={{ fontWeight: 600, fontSize: 13.5 }}>Fuel Consumption per Step (L, m³, kg)</div>
          <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginBottom: 8 }}>Actual fuel quantities consumed during each step.</div>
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
          <div style={{ fontWeight: 600, fontSize: 13.5 }}>Step Operating Cost (BDT) & CO₂ Emissions (kg)</div>
          <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginBottom: 8 }}>Fuel + O&M cost and CO₂ emissions per step.</div>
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
    </div>
  );
};
