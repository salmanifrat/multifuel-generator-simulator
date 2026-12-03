import React, { useState } from "react";
import { BookmarkPlus, CheckCircle2, ChevronDown, ChevronUp, Download, Scale } from "lucide-react";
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
  onSaveRun: (name: string) => Promise<void>;
}

export const ResultsComparisonPage: React.FC<Props> = ({
  snapshot,
  comparison,
  onRunCompare,
  onSaveRun,
}) => {
  const [loadingCompare, setLoadingCompare] = useState(false);
  const [savingRun, setSavingRun] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [showCharts, setShowCharts] = useState(true);
  const { history, metrics, config } = snapshot;

  const [runName, setRunName] = useState(
    `${config.scenario_name}_${config.controller_mode}`
  );

  const handleRunCompare = async () => {
    setLoadingCompare(true);
    try {
      await onRunCompare();
    } finally {
      setLoadingCompare(false);
    }
  };

  const handleSave = async () => {
    if (history.length === 0) return;
    setSavingRun(true);
    setSavedNotice(null);
    try {
      await onSaveRun(runName.trim() || `${config.scenario_name}_${config.controller_mode}`);
      setSavedNotice("Saved to persistent run history.");
    } finally {
      setSavingRun(false);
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

  const demandMetFully = metrics.unserved_electricity_kwh <= 0.01;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18, maxWidth: 1220, margin: "0 auto" }}>
      {/* Header + Save Run + Export */}
      <div className="panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 16 }}>Stage 3: Review Results & Controller Comparison</div>
          <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 3 }}>
            Scenario: <b>{config.scenario_name}</b> · Controller: <b>{config.controller_mode}</b> · {history.length} steps recorded
          </div>
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
          <input
            type="text"
            className="input-field"
            style={{ width: 200 }}
            value={runName}
            onChange={(e) => setRunName(e.target.value)}
            placeholder="Run name..."
            aria-label="Run name"
          />
          <button className="btn btn-primary" onClick={handleSave} disabled={savingRun || history.length === 0}>
            <BookmarkPlus size={14} /> {savingRun ? "Saving..." : "Save Run"}
          </button>
          <a className="btn" href="/api/export/csv" download>
            <Download size={14} /> CSV
          </a>
          <button className="btn" onClick={downloadJson}>
            <Download size={14} /> JSON
          </button>
        </div>
      </div>

      {savedNotice && (
        <div className="panel" style={{ borderColor: "var(--gas)", display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
          <CheckCircle2 size={16} color="#36C98F" /> {savedNotice}
        </div>
      )}

      {/* 1. Plain-Language Results Summary FIRST */}
      {history.length === 0 ? (
        <div className="panel" style={{ color: "var(--text-secondary)", fontSize: 13 }}>
          No simulation steps recorded yet. Go to <b>2. Simulate</b> and run or step the simulation first.
        </div>
      ) : (
        <div className="panel" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div>
            <div style={{ fontWeight: 700, fontSize: 14.5 }}>Executive Summary</div>
            <p style={{ fontSize: 13.5, color: "var(--text-primary)", marginTop: 6, marginBottom: 0, lineHeight: 1.6 }}>
              {demandMetFully
                ? `Factory electricity demand was 100% met (${metrics.required_electricity_kwh.toLocaleString(undefined, { maximumFractionDigits: 1 })} kWh demanded and supplied, 0 kWh unserved). `
                : `Factory electricity demand was ${metrics.demand_satisfaction_pct.toFixed(1)}% met: ${metrics.generated_electricity_kwh.toLocaleString(undefined, { maximumFractionDigits: 1 })} kWh supplied out of ${metrics.required_electricity_kwh.toLocaleString(undefined, { maximumFractionDigits: 1 })} kWh demanded, leaving ${metrics.unserved_electricity_kwh.toLocaleString(undefined, { maximumFractionDigits: 1 })} kWh unserved. `}
              The generator consumed <span className="mono">{metrics.diesel_consumed_l.toFixed(1)} L</span> Diesel,{" "}
              <span className="mono">{metrics.ng_consumed_m3.toFixed(1)} m³</span> Natural Gas, and{" "}
              <span className="mono">{metrics.lpg_consumed_kg.toFixed(1)} kg</span> LPG, at a total operating cost of{" "}
              <b className="mono">{metrics.total_operating_cost_bdt.toLocaleString(undefined, { maximumFractionDigits: 0 })} BDT</b>{" "}
              (<span className="mono">{metrics.cost_per_kwh_bdt.toFixed(2)} BDT/kWh</span>) and{" "}
              <span className="mono">{metrics.total_co2_kg.toFixed(1)} kg CO₂</span>.
            </p>
          </div>

          <div className="grid-4">
            <div className="panel-elevated">
              <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>DEMAND MET</div>
              <div className="mono" style={{ fontSize: 19, fontWeight: 700, color: demandMetFully ? "var(--gas)" : "var(--warning)", marginTop: 4 }}>
                {metrics.demand_satisfaction_pct.toFixed(1)}%
              </div>
              <div className="mono" style={{ fontSize: 11.5, color: "var(--text-secondary)", marginTop: 3 }}>
                Unserved: {metrics.unserved_electricity_kwh.toFixed(1)} kWh
              </div>
            </div>
            <div className="panel-elevated">
              <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>ENERGY SUPPLIED</div>
              <div className="mono" style={{ fontSize: 19, fontWeight: 700, color: "var(--electricity)", marginTop: 4 }}>
                {metrics.generated_electricity_kwh.toLocaleString(undefined, { maximumFractionDigits: 0 })} kWh
              </div>
              <div className="mono" style={{ fontSize: 11.5, color: "var(--text-secondary)", marginTop: 3 }}>
                Demanded: {metrics.required_electricity_kwh.toLocaleString(undefined, { maximumFractionDigits: 0 })} kWh
              </div>
            </div>
            <div className="panel-elevated">
              <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>TOTAL OPERATING COST</div>
              <div className="mono" style={{ fontSize: 19, fontWeight: 700, marginTop: 4 }}>
                {metrics.total_operating_cost_bdt.toLocaleString(undefined, { maximumFractionDigits: 0 })} BDT
              </div>
              <div className="mono" style={{ fontSize: 11.5, color: "var(--text-secondary)", marginTop: 3 }}>
                {metrics.cost_per_kwh_bdt.toFixed(2)} BDT/kWh
              </div>
            </div>
            <div className="panel-elevated">
              <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>EMISSIONS & FUEL</div>
              <div className="mono" style={{ fontSize: 19, fontWeight: 700, marginTop: 4 }}>
                {metrics.total_co2_kg.toFixed(0)} kg CO₂
              </div>
              <div className="mono" style={{ fontSize: 11.5, color: "var(--text-secondary)", marginTop: 3 }}>
                D:{metrics.diesel_consumed_l.toFixed(0)}L · NG:{metrics.ng_consumed_m3.toFixed(0)}m³ · LPG:{metrics.lpg_consumed_kg.toFixed(0)}kg
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 2. Controller Comparison */}
      <div className="panel" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
          <div>
            <div style={{ fontWeight: 700, fontSize: 14.5 }}>Controller Comparison</div>
            <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 2 }}>
              Compare Diesel Baseline (A), Gas+Diesel (B), Greedy Smart (C), and MILP Multi-Period on identical conditions.
            </div>
          </div>
          <button className="btn btn-primary" onClick={handleRunCompare} disabled={loadingCompare}>
            <Scale size={14} /> {loadingCompare ? "Comparing..." : "Run 4-Controller Comparison"}
          </button>
        </div>

        {comparison && (
          <div className="grid-2">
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

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Controller</th>
                    <th>Cost (BDT)</th>
                    <th>Cost/kWh</th>
                    <th>Unserved</th>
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
      </div>

      {/* 3. Detailed Engineering Charts */}
      {history.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ fontWeight: 700, fontSize: 14.5 }}>Detailed Engineering Charts</div>
            <button className="btn" onClick={() => setShowCharts((v) => !v)}>
              {showCharts ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
              {showCharts ? "Collapse Charts" : "Expand Charts"}
            </button>
          </div>

          {showCharts && (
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
      )}
    </div>
  );
};
