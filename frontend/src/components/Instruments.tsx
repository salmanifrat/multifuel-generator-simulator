import React from "react";
import { X } from "lucide-react";
import type { ComponentId, SimConfig, SimMetrics, StepRecord, SystemState } from "../types";

interface InstrumentsProps {
  state: SystemState;
  latestRecord: StepRecord | null;
  metrics: SimMetrics;
  config: SimConfig;
  ratedPowerKw: number;
}

export const IndustrialInstruments: React.FC<InstrumentsProps> = ({
  state,
  latestRecord,
  metrics,
  config,
  ratedPowerKw,
}) => {
  const loadPct = ratedPowerKw > 0 ? Math.min(100, (state.last_output_kw / ratedPowerKw) * 100) : 0;
  const loadColor = loadPct > 92 ? "var(--warning)" : loadPct > 0 && loadPct < config.min_stable_load_ratio * 100 ? "var(--warning)" : "var(--electricity)";

  return (
    <div className="grid-4">
      <div className="panel-elevated">
        <div style={{ fontSize: 11, color: "var(--text-secondary)", textTransform: "uppercase" }}>Generator Output</div>
        <div style={{ fontSize: 22, fontWeight: 700, color: "var(--electricity)", marginTop: 4 }}>
          {state.last_output_kw.toFixed(1)} <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>/ {ratedPowerKw.toFixed(0)} kW</span>
        </div>
        <div style={{ marginTop: 8, height: 6, borderRadius: 99, background: "#0B1118", overflow: "hidden" }}>
          <div style={{ width: `${loadPct}%`, height: "100%", background: loadColor, transition: "width 0.25s" }} />
        </div>
        <div style={{ fontSize: 11, color: "var(--text-secondary)", marginTop: 4 }}>Loading: {loadPct.toFixed(1)}%</div>
      </div>

      <div className="panel-elevated">
        <div style={{ fontSize: 11, color: "var(--text-secondary)", textTransform: "uppercase" }}>Factory Demand</div>
        <div style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>
          {state.demand_kw.toFixed(1)} <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>kW</span>
        </div>
        <div style={{ fontSize: 11.5, marginTop: 6, color: state.last_unserved_kw > 0 ? "var(--critical)" : "var(--success)" }}>
          {state.last_unserved_kw > 0
            ? `Unserved: ${state.last_unserved_kw.toFixed(1)} kW`
            : "100% Demand Supplied"}
        </div>
      </div>

      <div className="panel-elevated">
        <div style={{ fontSize: 11, color: "var(--text-secondary)", textTransform: "uppercase" }}>Natural Gas Flow</div>
        <div style={{ fontSize: 22, fontWeight: 700, color: state.gas_switch_active ? "var(--gas)" : "var(--critical)", marginTop: 4 }}>
          {state.gas_flow_m3_hr.toFixed(1)} <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>m³/hr</span>
        </div>
        <div style={{ fontSize: 11.5, marginTop: 6, color: "var(--text-secondary)" }}>
          Used: {(latestRecord?.ng_m3 ?? 0).toFixed(1)} m³ · {state.gas_switch_active ? "Usable" : "Cutoff Active"}
        </div>
      </div>

      <div className="panel-elevated">
        <div style={{ fontSize: 11, color: "var(--text-secondary)", textTransform: "uppercase" }}>Operating Cost & CO₂</div>
        <div style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>
          {metrics.total_operating_cost_bdt.toLocaleString(undefined, { maximumFractionDigits: 0 })}{" "}
          <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>BDT</span>
        </div>
        <div style={{ fontSize: 11.5, marginTop: 6, color: "var(--text-secondary)" }}>
          {metrics.cost_per_kwh_bdt.toFixed(2)} BDT/kWh · {metrics.total_co2_kg.toFixed(0)} kg CO₂
        </div>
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
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Specification</div><div>{specs.generator}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Operating Mode</div><div>{state.last_mode ?? "Standby"}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Output / Load</div><div>{state.last_output_kw.toFixed(1)} kW ({loadPct.toFixed(1)}%)</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Status & Min Stable</div><div>{state.generator_status} (Min {(config.min_stable_load_ratio * 100).toFixed(0)}%)</div></div>
        </div>
      )}

      {selected === "gas" && (
        <div className="grid-4">
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Available Flow</div><div style={{ color: "var(--gas)" }}>{state.gas_flow_m3_hr.toFixed(1)} m³/hr</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Step Consumption</div><div>{(latestRecord?.ng_m3 ?? 0).toFixed(2)} m³</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Hysteresis Thresholds</div><div>Stop &lt; {config.gas_cutoff_m3_hr} · Resume ≥ {config.gas_resume_m3_hr}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Supply Status</div><div>{state.gas_switch_active ? "Active & Usable" : "Cutoff / Unavailable"}</div></div>
        </div>
      )}

      {selected === "diesel" && (
        <div className="grid-4">
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Availability</div><div>{state.diesel_available ? "Available" : "Unavailable"}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Step Consumption</div><div>{(latestRecord?.diesel_l ?? 0).toFixed(2)} L</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Tank Inventory</div><div>{state.diesel_inventory_l === null ? "Unlimited" : `${state.diesel_inventory_l.toFixed(1)} L`}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Pilot Diesel Role</div><div>Required for compression ignition</div></div>
        </div>
      )}

      {selected === "lpg" && (
        <div className="grid-4">
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Availability</div><div>{state.lpg_available ? "Available" : "Unavailable"}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Step Consumption</div><div>{(latestRecord?.lpg_kg ?? 0).toFixed(2)} kg</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Tank Inventory</div><div>{state.lpg_inventory_kg === null ? "Unlimited" : `${state.lpg_inventory_kg.toFixed(1)} kg`}</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Backup Role</div><div>Used during NG outage when cheaper than Diesel</div></div>
        </div>
      )}

      {selected === "factory" && (
        <div className="grid-4">
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Current Demand</div><div>{state.demand_kw.toFixed(1)} kW</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Electricity Supplied</div><div style={{ color: "var(--electricity)" }}>{state.last_output_kw.toFixed(1)} kW</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Unserved Demand</div><div style={{ color: state.last_unserved_kw > 0 ? "var(--critical)" : "var(--success)" }}>{state.last_unserved_kw.toFixed(1)} kW</div></div>
          <div><div style={{ fontSize: 11, color: "var(--text-secondary)" }}>Active Events</div><div>{state.active_events.length ? state.active_events.join(", ") : "None"}</div></div>
        </div>
      )}
    </div>
  );
};
