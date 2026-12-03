import React, { useState } from "react";
import { ChevronDown, ChevronUp, X } from "lucide-react";
import type { ComponentId, SimConfig, SimMetrics, StepRecord, SystemState } from "../types";

interface InstrumentsProps {
  state: SystemState;
  latestRecord: StepRecord | null;
  metrics: SimMetrics;
  config: SimConfig;
  ratedPowerKw: number;
}

export const CompactInstrumentationRail: React.FC<InstrumentsProps> = ({
  state,
  latestRecord,
  metrics,
  config,
  ratedPowerKw,
}) => {
  const [showSecondary, setShowSecondary] = useState(false);
  const loadPct = ratedPowerKw > 0 ? Math.min(100, (state.last_output_kw / ratedPowerKw) * 100) : 0;
  const loadColor =
    loadPct > 92
      ? "#F0B44D"
      : loadPct > 0 && loadPct < config.min_stable_load_ratio * 100
      ? "#F0B44D"
      : "#4DA3FF";

  const r = 30;
  const circ = 2 * Math.PI * r;
  const dashOffset = circ * (1 - loadPct / 100);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      {/* Circular Generator Load & Power Meter */}
      <div className="panel" style={{ display: "flex", alignItems: "center", gap: 14 }}>
        <svg width="74" height="74" viewBox="0 0 74 74" style={{ flexShrink: 0 }}>
          <circle cx="37" cy="37" r={r} fill="none" stroke="#172330" strokeWidth="7" />
          <circle
            cx="37"
            cy="37"
            r={r}
            fill="none"
            stroke={loadColor}
            strokeWidth="7"
            strokeDasharray={circ}
            strokeDashoffset={dashOffset}
            strokeLinecap="round"
            transform="rotate(-90 37 37)"
            style={{ transition: "stroke-dashoffset 0.25s ease" }}
          />
          <text x="37" y="41" textAnchor="middle" fill="#E8EEF4" fontSize="12" fontWeight="700" fontFamily="IBM Plex Mono, monospace">
            {loadPct.toFixed(0)}%
          </text>
        </svg>
        <div style={{ minWidth: 0 }}>
          <div style={{ fontSize: 11, color: "var(--text-secondary)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
            Generator Output
          </div>
          <div className="mono" style={{ fontSize: 20, fontWeight: 700, color: "var(--electricity)", marginTop: 2 }}>
            {state.last_output_kw.toFixed(1)} <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>/ {ratedPowerKw.toFixed(0)} kW</span>
          </div>
          <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginTop: 2 }}>
            {state.last_mode ?? "Standby"}
          </div>
        </div>
      </div>

      {/* Factory Demand & Unserved */}
      <div className="panel">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
          <span style={{ fontSize: 11, color: "var(--text-secondary)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
            Factory Demand
          </span>
          <span className="mono" style={{ fontSize: 17, fontWeight: 700 }}>
            {state.demand_kw.toFixed(1)} kW
          </span>
        </div>
        <div style={{ marginTop: 8, height: 6, borderRadius: 99, background: "#0B1118", overflow: "hidden" }}>
          <div
            style={{
              width: `${state.demand_kw > 0 ? Math.min(100, (state.last_output_kw / state.demand_kw) * 100) : 100}%`,
              height: "100%",
              background: state.last_unserved_kw > 0 ? "#F0B44D" : "#36C98F",
              transition: "width 0.25s ease",
            }}
          />
        </div>
        <div className="mono" style={{ fontSize: 11.5, marginTop: 6, color: state.last_unserved_kw > 0 ? "var(--critical)" : "var(--gas)" }}>
          {state.last_unserved_kw > 0
            ? `Unserved: ${state.last_unserved_kw.toFixed(1)} kW`
            : "100% Demand Supplied"}
        </div>
      </div>

      {/* Fuel Flow Meters */}
      <div className="panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <div style={{ fontSize: 11, color: "var(--text-secondary)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
          Fuel Supply & Flow
        </div>

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ fontSize: 12.5, color: "var(--gas)", fontWeight: 600 }}>Natural Gas</span>
          <span className="mono" style={{ fontSize: 13.5, fontWeight: 600 }}>
            {state.gas_flow_m3_hr.toFixed(1)} m³/hr
          </span>
        </div>

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ fontSize: 12.5, color: "var(--diesel)", fontWeight: 600 }}>Diesel</span>
          <span className="mono" style={{ fontSize: 13 }}>
            {(latestRecord?.diesel_l ?? 0).toFixed(1)} L/step
            {state.diesel_inventory_l !== null && ` · ${state.diesel_inventory_l.toFixed(0)} L`}
          </span>
        </div>

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ fontSize: 12.5, color: "var(--lpg)", fontWeight: 600 }}>LPG</span>
          <span className="mono" style={{ fontSize: 13 }}>
            {(latestRecord?.lpg_kg ?? 0).toFixed(1)} kg/step
            {state.lpg_inventory_kg !== null && ` · ${state.lpg_inventory_kg.toFixed(0)} kg`}
          </span>
        </div>
      </div>

      {/* Operating Cost & Expandable Secondary Details */}
      <div className="panel">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
          <span style={{ fontSize: 11, color: "var(--text-secondary)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
            Operating Cost
          </span>
          <span className="mono" style={{ fontSize: 17, fontWeight: 700 }}>
            {metrics.total_operating_cost_bdt.toLocaleString(undefined, { maximumFractionDigits: 0 })} BDT
          </span>
        </div>
        <button
          className="btn"
          style={{ width: "100%", height: 28, marginTop: 10, fontSize: 12 }}
          onClick={() => setShowSecondary((v) => !v)}
        >
          {showSecondary ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
          {showSecondary ? "Hide Technical Details" : "Technical Details"}
        </button>
        {showSecondary && (
          <div className="mono" style={{ fontSize: 11.5, color: "var(--text-secondary)", marginTop: 10, paddingTop: 8, borderTop: "1px solid var(--border)", display: "flex", flexDirection: "column", gap: 4 }}>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Unit Cost:</span><span>{metrics.cost_per_kwh_bdt.toFixed(2)} BDT/kWh</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Total CO₂:</span><span>{metrics.total_co2_kg.toFixed(1)} kg</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Min Stable Load:</span><span>{(config.min_stable_load_ratio * 100).toFixed(0)}%</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Mode Hold:</span><span>{state.mode_hold_steps} steps</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

interface DrawerProps {
  selected: ComponentId;
  onClose: () => void;
  state: SystemState;
  latestRecord: StepRecord | null;
  config: SimConfig;
  specs: Record<string, any>;
}

export const ComponentInspectorDrawer: React.FC<DrawerProps> = ({
  selected,
  onClose,
  state,
  latestRecord,
  config,
  specs,
}) => {
  if (!selected) return null;
  const rated = Number(specs.rated_power_kw ?? 400);
  const loadPct = rated > 0 ? (state.last_output_kw / rated) * 100 : 0;

  return (
    <div className="panel" style={{ borderColor: "var(--electricity)", marginTop: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
        <div style={{ fontWeight: 700, fontSize: 14 }}>
          Component Inspector:{" "}
          {selected === "generator"
            ? "Caterpillar C15 Multifuel Generator"
            : selected === "gas"
            ? "Natural Gas Pipeline & Valve"
            : selected === "diesel"
            ? "Diesel Storage & Supply"
            : selected === "lpg"
            ? "LPG Storage & Supply"
            : "RMG Industrial Factory"}
        </div>
        <button className="btn" onClick={onClose} aria-label="Close inspector">
          <X size={14} /> Close
        </button>
      </div>

      {selected === "generator" && (
        <div className="grid-4">
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Specification</div><div style={{ fontSize: 13 }}>{specs.generator}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Operating Mode</div><div style={{ fontSize: 13 }}>{state.last_mode ?? "Standby"}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Output / Load</div><div className="mono" style={{ fontSize: 13 }}>{state.last_output_kw.toFixed(1)} kW ({loadPct.toFixed(1)}%)</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Status & Min Stable</div><div style={{ fontSize: 13 }}>{state.generator_status} (Min {(config.min_stable_load_ratio * 100).toFixed(0)}%)</div></div>
        </div>
      )}

      {selected === "gas" && (
        <div className="grid-4">
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Available Flow</div><div className="mono" style={{ color: "var(--gas)", fontSize: 13 }}>{state.gas_flow_m3_hr.toFixed(1)} m³/hr</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Step Consumption</div><div className="mono" style={{ fontSize: 13 }}>{(latestRecord?.ng_m3 ?? 0).toFixed(2)} m³</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Hysteresis Limits</div><div className="mono" style={{ fontSize: 13 }}>Stop &lt; {config.gas_cutoff_m3_hr} · Resume ≥ {config.gas_resume_m3_hr}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Supply Status</div><div style={{ fontSize: 13 }}>{state.gas_switch_active ? "Active & Usable" : "Cutoff / Unavailable"}</div></div>
        </div>
      )}

      {selected === "diesel" && (
        <div className="grid-4">
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Availability</div><div style={{ fontSize: 13 }}>{state.diesel_available ? "Available" : "Unavailable"}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Step Consumption</div><div className="mono" style={{ fontSize: 13 }}>{(latestRecord?.diesel_l ?? 0).toFixed(2)} L</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Tank Inventory</div><div className="mono" style={{ fontSize: 13 }}>{state.diesel_inventory_l === null ? "Unlimited" : `${state.diesel_inventory_l.toFixed(1)} L`}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Pilot Diesel Role</div><div style={{ fontSize: 13 }}>Required for compression ignition</div></div>
        </div>
      )}

      {selected === "lpg" && (
        <div className="grid-4">
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Availability</div><div style={{ fontSize: 13 }}>{state.lpg_available ? "Available" : "Unavailable"}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Step Consumption</div><div className="mono" style={{ fontSize: 13 }}>{(latestRecord?.lpg_kg ?? 0).toFixed(2)} kg</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Tank Inventory</div><div className="mono" style={{ fontSize: 13 }}>{state.lpg_inventory_kg === null ? "Unlimited" : `${state.lpg_inventory_kg.toFixed(1)} kg`}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Backup Role</div><div style={{ fontSize: 13 }}>Used during NG outage when cheaper than Diesel</div></div>
        </div>
      )}

      {selected === "factory" && (
        <div className="grid-4">
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Current Demand</div><div className="mono" style={{ fontSize: 13 }}>{state.demand_kw.toFixed(1)} kW</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Electricity Supplied</div><div className="mono" style={{ color: "var(--electricity)", fontSize: 13 }}>{state.last_output_kw.toFixed(1)} kW</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Unserved Demand</div><div className="mono" style={{ color: state.last_unserved_kw > 0 ? "var(--critical)" : "var(--gas)", fontSize: 13 }}>{state.last_unserved_kw.toFixed(1)} kW</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Active Events</div><div style={{ fontSize: 13 }}>{state.active_events.length ? state.active_events.join(", ") : "None"}</div></div>
        </div>
      )}
    </div>
  );
};
