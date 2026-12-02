import React, { useState } from "react";
import { Pause, Play, RotateCcw, SkipForward, FastForward } from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { DigitalTwin3D } from "../components/DigitalTwin3D";
import { ComponentInspectorDrawer, IndustrialInstruments } from "../components/Instruments";
import type { ComponentId, SimSnapshot } from "../types";

interface Props {
  snapshot: SimSnapshot;
  onControl: (
    action: "start" | "pause" | "resume" | "step" | "run_all" | "reset" | "set_speed",
    extra?: Record<string, unknown>
  ) => Promise<void>;
  onIntervene: (kind: string, params?: Record<string, unknown>) => Promise<void>;
}

function formatClock(simHours: number): string {
  const day = Math.floor(simHours / 24) + 1;
  const rem = simHours % 24;
  const hh = Math.floor(rem);
  const mm = Math.round((rem - hh) * 60);
  return `Day ${day} · ${String(hh).padStart(2, "0")}:${String(mm % 60).padStart(2, "0")}`;
}

export const LiveTwinPage: React.FC<Props> = ({ snapshot, onControl, onIntervene }) => {
  const [selectedComponent, setSelectedComponent] = useState<ComponentId>(null);
  const [reduceAnimations, setReduceAnimations] = useState(false);
  const [exactKw, setExactKw] = useState(300);
  const [gasPct, setGasPct] = useState(50);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);

  const { state, latest_record: latestRecord, metrics, config, specs, status, speed_sec, total_steps, history, event_log } = snapshot;
  const ratedKw = Number(specs.rated_power_kw ?? 400);

  const triggerIntervention = async (label: string, kind: string, params: Record<string, unknown> = {}) => {
    await onIntervene(kind, params);
    setFeedback(`Applied: ${label}`);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* Top Control & Simulation Clock Bar */}
      <div className="panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          {status === "running" ? (
            <button className="btn" onClick={() => onControl("pause")}>
              <Pause size={14} /> Pause
            </button>
          ) : (
            <button
              className="btn btn-primary"
              onClick={() => onControl(status === "paused" ? "resume" : "start")}
            >
              <Play size={14} /> {status === "paused" ? "Resume" : "Start"}
            </button>
          )}
          <button className="btn" onClick={() => onControl("step")}>
            <SkipForward size={14} /> Step (+1)
          </button>
          <button className="btn" onClick={() => onControl("run_all")}>
            <FastForward size={14} /> Run All
          </button>
          {!confirmReset ? (
            <button
              className="btn"
              onClick={() => (state.step_index > 0 ? setConfirmReset(true) : onControl("reset"))}
            >
              <RotateCcw size={14} /> Reset
            </button>
          ) : (
            <div style={{ display: "flex", gap: 4 }}>
              <button
                className="btn btn-danger"
                onClick={() => {
                  setConfirmReset(false);
                  onControl("reset");
                }}
              >
                Confirm Reset
              </button>
              <button className="btn" onClick={() => setConfirmReset(false)}>Cancel</button>
            </div>
          )}

          <select
            className="select-field"
            style={{ width: 130 }}
            value={speed_sec}
            onChange={(e) => onControl("set_speed", { speed_sec: Number(e.target.value) })}
            aria-label="Simulation speed"
          >
            <option value={0.25}>Speed: 0.25s</option>
            <option value={0.5}>Speed: 0.50s</option>
            <option value={1.0}>Speed: 1.00s</option>
            <option value={2.0}>Speed: 2.00s</option>
          </select>

          <label style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 12, color: "var(--text-secondary)", cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={reduceAnimations}
              onChange={(e) => setReduceAnimations(e.target.checked)}
            />
            Reduce Animations
          </label>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 12.5 }}>
          <span className="badge">{formatClock(state.sim_time_hours)}</span>
          <span className="badge">Step {state.step_index} / {total_steps}</span>
          <span className="badge" style={{ color: status === "running" ? "var(--success)" : "var(--text-primary)" }}>
            {status.toUpperCase()}
          </span>
        </div>
      </div>

      {/* Main Centerpiece: Interactive 3D Digital Twin */}
      <DigitalTwin3D
        state={state}
        latestRecord={latestRecord}
        ratedPowerKw={ratedKw}
        selectedComponent={selectedComponent}
        onSelectComponent={setSelectedComponent}
        reduceAnimations={reduceAnimations}
      />

      {/* Contextual Component Inspection Drawer */}
      <ComponentInspectorDrawer
        selected={selectedComponent}
        onClose={() => setSelectedComponent(null)}
        state={state}
        latestRecord={latestRecord}
        config={config}
        specs={specs}
      />

      {/* Key Industrial Instruments */}
      <IndustrialInstruments
        state={state}
        latestRecord={latestRecord}
        metrics={metrics}
        config={config}
        ratedPowerKw={ratedKw}
      />

      {/* Compact Live Timeline */}
      {history.length > 0 && (
        <div className="grid-2">
          <div className="panel">
            <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 8 }}>
              Power Timeline: Demand vs. Generated (kW)
            </div>
            <div style={{ width: "100%", height: 210 }}>
              <ResponsiveContainer>
                <AreaChart data={history}>
                  <CartesianGrid stroke="#1e2d3d" strokeDasharray="3 3" />
                  <XAxis dataKey="sim_time_hours" stroke="#94A3B3" fontSize={11} unit="h" />
                  <YAxis stroke="#94A3B3" fontSize={11} />
                  <Tooltip contentStyle={{ background: "#111B26", border: "1px solid #263746", fontSize: 12 }} />
                  <Area type="monotone" dataKey="demand_kw" name="Demand (kW)" stroke="#4DA3FF" fill="rgba(77,163,255,0.15)" />
                  <Area type="monotone" dataKey="generated_kw" name="Generated (kW)" stroke="#39C98A" fill="rgba(57,201,138,0.15)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="panel">
            <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 8 }}>
              Natural Gas Flow Timeline (m³/hr)
            </div>
            <div style={{ width: "100%", height: 210 }}>
              <ResponsiveContainer>
                <AreaChart data={history}>
                  <CartesianGrid stroke="#1e2d3d" strokeDasharray="3 3" />
                  <XAxis dataKey="sim_time_hours" stroke="#94A3B3" fontSize={11} unit="h" />
                  <YAxis stroke="#94A3B3" fontSize={11} />
                  <Tooltip contentStyle={{ background: "#111B26", border: "1px solid #263746", fontSize: 12 }} />
                  <Area type="monotone" dataKey="gas_flow_m3_hr" name="Gas Flow (m³/hr)" stroke="#36C98F" fill="rgba(54,201,143,0.18)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* Manual Interventions & Live Event Log */}
      <div className="grid-2">
        <div className="panel">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
            <div style={{ fontWeight: 700, fontSize: 13.5 }}>Manual Interventions (Next Step & Beyond)</div>
            {feedback && <span style={{ fontSize: 11.5, color: "var(--success)" }}>{feedback}</span>}
          </div>

          <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginBottom: 6 }}>Electricity Demand</div>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 }}>
            <button className="btn" onClick={() => triggerIntervention("Demand +25 kW", "demand_delta", { delta_kw: 25 })}>+25 kW</button>
            <button className="btn" onClick={() => triggerIntervention("Demand -25 kW", "demand_delta", { delta_kw: -25 })}>-25 kW</button>
            <input
              type="number"
              className="input-field"
              style={{ width: 85 }}
              value={exactKw}
              min={0}
              max={600}
              onChange={(e) => setExactKw(Number(e.target.value))}
            />
            <button className="btn" onClick={() => triggerIntervention(`Set ${exactKw} kW`, "demand_set", { demand_kw: exactKw })}>Set kW</button>
            <button className="btn" onClick={() => triggerIntervention("Spike 440 kW (2h)", "demand_spike", { spike_kw: 440, duration_hours: 2 })}>Spike 440 kW</button>
            <button className="btn btn-danger" onClick={() => triggerIntervention("Factory Shutdown (2h)", "shutdown", { duration_hours: 2 })}>Shutdown</button>
            <button className="btn" onClick={() => triggerIntervention("Cleared demand override", "clear_demand")}>Clear</button>
          </div>

          <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginBottom: 6 }}>Natural Gas & Fuel Availability</div>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            <input
              type="number"
              className="input-field"
              style={{ width: 75 }}
              value={gasPct}
              min={0}
              max={100}
              onChange={(e) => setGasPct(Number(e.target.value))}
            />
            <button className="btn" onClick={() => triggerIntervention(`Gas set to ${gasPct}% (3h)`, "gas_ratio", { ratio: gasPct / 100, duration_hours: 3 })}>Set Gas %</button>
            <button className="btn btn-danger" onClick={() => triggerIntervention("Gas Outage 0% (3h)", "gas_ratio", { ratio: 0, duration_hours: 3 })}>Gas Outage</button>
            <button className="btn" onClick={() => triggerIntervention("Gas Restored", "gas_restore")}>Restore Gas</button>
            <button className="btn" onClick={() => triggerIntervention(state.diesel_available ? "Diesel Disabled" : "Diesel Enabled", "diesel_available", { available: !state.diesel_available })}>
              {state.diesel_available ? "Disable Diesel" : "Enable Diesel"}
            </button>
            <button className="btn" onClick={() => triggerIntervention(state.lpg_available ? "LPG Disabled" : "LPG Enabled", "lpg_available", { available: !state.lpg_available })}>
              {state.lpg_available ? "Disable LPG" : "Enable LPG"}
            </button>
          </div>
        </div>

        <div className="panel">
          <div style={{ fontWeight: 700, fontSize: 13.5, marginBottom: 10 }}>Live Event & Intervention Log</div>
          {event_log.length === 0 ? (
            <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>No events recorded yet. Step or trigger an intervention.</div>
          ) : (
            <div className="table-wrap" style={{ maxHeight: 190, overflowY: "auto" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Source</th>
                    <th>Action</th>
                    <th>Detail</th>
                  </tr>
                </thead>
                <tbody>
                  {event_log.map((ev, i) => (
                    <tr key={i}>
                      <td>{ev.sim_time_hours.toFixed(1)}h</td>
                      <td>{ev.source}</td>
                      <td>{ev.action}</td>
                      <td>{ev.detail}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
