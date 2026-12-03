import React, { useState } from "react";
import { ChevronDown, ChevronUp, FastForward, Pause, Play, RotateCcw, SkipForward } from "lucide-react";
import { DigitalTwin3D } from "../components/DigitalTwin3D";
import { CompactInstrumentationRail, ComponentInspectorDrawer } from "../components/Instruments";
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
  const [showInterventions, setShowInterventions] = useState(false);
  const [exactKw, setExactKw] = useState(300);
  const [gasPct, setGasPct] = useState(50);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);

  const { state, latest_record, metrics, config, specs, status, speed_sec, total_steps, event_log } = snapshot;
  const ratedKw = Number(specs.rated_power_kw ?? 400);

  const triggerIntervention = async (label: string, kind: string, params: Record<string, unknown> = {}) => {
    await onIntervene(kind, params);
    setFeedback(label);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* Simulation Toolbar */}
      <div className="panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, padding: "12px 16px" }}>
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
            <SkipForward size={14} /> Step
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
            <div style={{ display: "flex", gap: 6 }}>
              <button className="btn btn-danger" onClick={() => { setConfirmReset(false); onControl("reset"); }}>
                Confirm Reset
              </button>
              <button className="btn" onClick={() => setConfirmReset(false)}>Cancel</button>
            </div>
          )}

          <select
            className="select-field"
            style={{ width: 124 }}
            value={speed_sec}
            onChange={(e) => onControl("set_speed", { speed_sec: Number(e.target.value) })}
            aria-label="Simulation speed"
          >
            <option value={0.25}>0.25s / step</option>
            <option value={0.5}>0.50s / step</option>
            <option value={1.0}>1.00s / step</option>
            <option value={2.0}>2.00s / step</option>
          </select>

          <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12.5, color: "var(--text-secondary)", cursor: "pointer", marginLeft: 4 }}>
            <input
              type="checkbox"
              checked={reduceAnimations}
              onChange={(e) => setReduceAnimations(e.target.checked)}
            />
            Reduce Motion
          </label>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <span className="badge mono">{formatClock(state.sim_time_hours)}</span>
          <span className="badge mono">Step {state.step_index}/{total_steps}</span>
          <span className="badge" style={{ color: status === "running" ? "var(--gas)" : "var(--text-primary)" }}>
            {status.toUpperCase()}
          </span>
        </div>
      </div>

      {/* Centerpiece Split: 3D Factory (Left/Center) + Compact Instrumentation Rail (Right) */}
      <div className="live-grid">
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <DigitalTwin3D
            state={state}
            latestRecord={latest_record}
            ratedPowerKw={ratedKw}
            selectedComponent={selectedComponent}
            onSelectComponent={setSelectedComponent}
            reduceAnimations={reduceAnimations}
            height={530}
          />
          <ComponentInspectorDrawer
            selected={selectedComponent}
            onClose={() => setSelectedComponent(null)}
            state={state}
            latestRecord={latest_record}
            config={config}
            specs={specs}
          />
        </div>

        <CompactInstrumentationRail
          state={state}
          latestRecord={latest_record}
          metrics={metrics}
          config={config}
          ratedPowerKw={ratedKw}
        />
      </div>

      {/* Collapsible Live Interventions & Event Log */}
      <div className="panel" style={{ padding: "12px 16px" }}>
        <div
          style={{ display: "flex", justifyContent: "space-between", alignItems: "center", cursor: "pointer" }}
          onClick={() => setShowInterventions((v) => !v)}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ fontWeight: 700, fontSize: 13.5 }}>Live Manual Interventions & Event Log</span>
            {feedback && <span style={{ fontSize: 12, color: "var(--gas)" }}>({feedback})</span>}
          </div>
          <button className="btn" style={{ height: 28, padding: "0 10px" }}>
            {showInterventions ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            {showInterventions ? "Hide Controls" : "Open Controls"}
          </button>
        </div>

        {showInterventions && (
          <div className="grid-2" style={{ marginTop: 14, paddingTop: 14, borderTop: "1px solid var(--border)" }}>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <div style={{ fontSize: 12, color: "var(--text-secondary)", fontWeight: 600 }}>Electricity Demand</div>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                <button className="btn" onClick={() => triggerIntervention("Demand +25 kW", "demand_delta", { delta_kw: 25 })}>+25 kW</button>
                <button className="btn" onClick={() => triggerIntervention("Demand -25 kW", "demand_delta", { delta_kw: -25 })}>-25 kW</button>
                <input type="number" className="input-field" style={{ width: 82 }} value={exactKw} min={0} max={600} onChange={(e) => setExactKw(Number(e.target.value))} />
                <button className="btn" onClick={() => triggerIntervention(`Set ${exactKw} kW`, "demand_set", { demand_kw: exactKw })}>Set kW</button>
                <button className="btn" onClick={() => triggerIntervention("Spike 440 kW (2h)", "demand_spike", { spike_kw: 440, duration_hours: 2 })}>Spike 440 kW</button>
                <button className="btn btn-danger" onClick={() => triggerIntervention("Shutdown (2h)", "shutdown", { duration_hours: 2 })}>Shutdown</button>
                <button className="btn" onClick={() => triggerIntervention("Demand Restored", "clear_demand")}>Clear</button>
              </div>

              <div style={{ fontSize: 12, color: "var(--text-secondary)", fontWeight: 600, marginTop: 4 }}>Natural Gas & Fuel Availability</div>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                <input type="number" className="input-field" style={{ width: 74 }} value={gasPct} min={0} max={100} onChange={(e) => setGasPct(Number(e.target.value))} />
                <button className="btn" onClick={() => triggerIntervention(`Gas ${gasPct}% (3h)`, "gas_ratio", { ratio: gasPct / 100, duration_hours: 3 })}>Set Gas %</button>
                <button className="btn btn-danger" onClick={() => triggerIntervention("Gas Outage 0% (3h)", "gas_ratio", { ratio: 0, duration_hours: 3 })}>Gas Outage</button>
                <button className="btn" onClick={() => triggerIntervention("Gas Restored", "gas_restore")}>Restore Gas</button>
                <button className="btn" onClick={() => triggerIntervention(state.diesel_available ? "Diesel Off" : "Diesel On", "diesel_available", { available: !state.diesel_available })}>
                  {state.diesel_available ? "Disable Diesel" : "Enable Diesel"}
                </button>
                <button className="btn" onClick={() => triggerIntervention(state.lpg_available ? "LPG Off" : "LPG On", "lpg_available", { available: !state.lpg_available })}>
                  {state.lpg_available ? "Disable LPG" : "Enable LPG"}
                </button>
              </div>
            </div>

            <div>
              <div style={{ fontSize: 12, color: "var(--text-secondary)", fontWeight: 600, marginBottom: 6 }}>Event Log</div>
              {event_log.length === 0 ? (
                <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>No events recorded yet.</div>
              ) : (
                <div className="table-wrap" style={{ maxHeight: 165, overflowY: "auto" }}>
                  <table className="data-table">
                    <thead>
                      <tr><th>Time</th><th>Source</th><th>Action</th><th>Detail</th></tr>
                    </thead>
                    <tbody>
                      {event_log.map((ev, i) => (
                        <tr key={i}>
                          <td className="mono">{ev.sim_time_hours.toFixed(1)}h</td>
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
        )}
      </div>
    </div>
  );
};
