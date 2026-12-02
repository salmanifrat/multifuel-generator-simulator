import React from "react";
import { ArrowRight, AlertTriangle, Play } from "lucide-react";
import type { PageId, SimSnapshot } from "../types";

interface Props {
  snapshot: SimSnapshot;
  onNavigate: (page: PageId) => void;
  onStartAndOpenTwin: () => void;
}

const WORKFLOW_STEPS = [
  "1. Choose a scenario (e.g., Normal Operation or Sudden Gas Disruption) in Scenario Library.",
  "2. Select a controller (e.g., Smart Optimizer or MILP Multi-Period).",
  "3. Review initial conditions (factory demand, gas flow, fuel availability).",
  "4. Start the simulation in Live Digital Twin.",
  "5. Observe the 3D plant: watch gas, diesel, LPG, and electricity flows respond.",
  "6. Apply manual interventions (demand spike, gas outage, fuel toggle) mid-run.",
  "7. Review outcomes in Controller Comparison and Analytics & Reports.",
];

export const OverviewPage: React.FC<Props> = ({
  snapshot,
  onNavigate,
  onStartAndOpenTwin,
}) => {
  const { state, metrics, config, status } = snapshot;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 14 }}>
        <div style={{ maxWidth: 680 }}>
          <div style={{ fontSize: 18, fontWeight: 700 }}>
            Industrial Gas-to-Electricity Digital Twin Platform
          </div>
          <p style={{ color: "var(--text-secondary)", fontSize: 13, marginTop: 6, marginBottom: 0, lineHeight: 1.5 }}>
            A real-time virtual RMG factory and <b>Caterpillar C15 (400 kW)</b> multifuel power plant.
            Observe how factory electricity demand, piped Natural Gas availability, Diesel, and LPG
            interact—and benchmark automated dispatch controllers under changing conditions.
          </p>
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <button className="btn btn-primary" onClick={onStartAndOpenTwin}>
            <Play size={14} /> Start Live Digital Twin
          </button>
          <button className="btn" onClick={() => onNavigate("scenarios")}>
            Browse Scenarios <ArrowRight size={14} />
          </button>
        </div>
      </div>

      <div className="grid-4">
        <div className="panel-elevated">
          <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>SIMULATION STATUS</div>
          <div style={{ fontSize: 18, fontWeight: 700, marginTop: 4 }}>{status.toUpperCase()}</div>
          <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 4 }}>
            Scenario: <b>{config.scenario_name}</b> · {config.controller_mode}
          </div>
        </div>
        <div className="panel-elevated">
          <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>DEMAND & OUTPUT</div>
          <div style={{ fontSize: 18, fontWeight: 700, color: "var(--electricity)", marginTop: 4 }}>
            {state.last_output_kw.toFixed(1)} / {state.demand_kw.toFixed(1)} kW
          </div>
          <div style={{ fontSize: 12, color: state.last_unserved_kw > 0 ? "var(--critical)" : "var(--success)", marginTop: 4 }}>
            Unserved: {state.last_unserved_kw.toFixed(1)} kW
          </div>
        </div>
        <div className="panel-elevated">
          <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>GAS & FUEL MODE</div>
          <div style={{ fontSize: 18, fontWeight: 700, color: "var(--gas)", marginTop: 4 }}>
            {state.gas_flow_m3_hr.toFixed(1)} m³/hr
          </div>
          <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 4 }}>
            Mode: {state.last_mode ?? "Standby"}
          </div>
        </div>
        <div className="panel-elevated">
          <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>ACCUMULATED COST</div>
          <div style={{ fontSize: 18, fontWeight: 700, marginTop: 4 }}>
            {metrics.total_operating_cost_bdt.toLocaleString(undefined, { maximumFractionDigits: 0 })} BDT
          </div>
          <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 4 }}>
            Avg Util: {metrics.avg_generator_utilization_pct.toFixed(1)}%
          </div>
        </div>
      </div>

      {state.warnings.length > 0 && (
        <div className="panel" style={{ borderColor: "var(--warning)", display: "flex", gap: 10, alignItems: "flex-start" }}>
          <AlertTriangle size={18} color="#F0B44D" style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <div style={{ fontWeight: 600, fontSize: 13, color: "var(--warning)" }}>Active Operational Warnings</div>
            <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 3 }}>
              {state.warnings.join(" · ")}
            </div>
          </div>
        </div>
      )}

      <div className="grid-2">
        <div className="panel">
          <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 10 }}>First-Time User Workflow</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {WORKFLOW_STEPS.map((step) => (
              <div key={step} style={{ fontSize: 12.5, color: "var(--text-secondary)", padding: "6px 10px", background: "var(--bg-elevated)", borderRadius: 6, border: "1px solid var(--border)" }}>
                {step}
              </div>
            ))}
          </div>
        </div>

        <div className="panel">
          <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 10 }}>How the Energy System Works</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 10, fontSize: 12.5, color: "var(--text-secondary)", lineHeight: 1.5 }}>
            <div><b style={{ color: "var(--electricity)" }}>Electricity (kW / kWh):</b> The factory demands instantaneous power (kW). Energy over time is measured in kWh. If demand exceeds 400 kW or fuel runs out, the gap is <b>unserved demand</b>.</div>
            <div><b style={{ color: "var(--gas)" }}>Natural Gas (m³/hr):</b> Lowest-cost fuel for dual-fuel operation (up to 70% gas + 30% pilot diesel). Uses hysteresis (stop &lt; 24.22, resume ≥ 26.64 m³/hr) to prevent rapid switching.</div>
            <div><b style={{ color: "var(--diesel)" }}>Diesel (L) & <span style={{ color: "var(--lpg)" }}>LPG (kg)</span>:</b> Pilot diesel is required for compression ignition. During gas outages, the optimizer chooses between 100% Diesel and Dual-Fuel LPG based on price and tank inventory.</div>
          </div>
        </div>
      </div>
    </div>
  );
};
