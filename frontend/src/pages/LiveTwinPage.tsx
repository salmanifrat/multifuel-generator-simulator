import React, { useMemo, useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  FastForward,
  Pause,
  Play,
  RotateCcw,
  SkipForward,
} from "lucide-react";
import { DigitalTwin3D } from "../components/DigitalTwin3D";
import { CompactInstrumentationRail, ComponentInspectorDrawer } from "../components/Instruments";
import type { ComponentId, EventLogEntry, SimSnapshot, StepRecord } from "../types";

interface Props {
  snapshot: SimSnapshot;
  onControl: (
    action: "start" | "pause" | "resume" | "step" | "run_all" | "reset" | "set_speed",
    extra?: Record<string, unknown>
  ) => Promise<void>;
  onIntervene: (kind: string, params?: Record<string, unknown>) => Promise<void>;
}

type EventFilter = "all" | "switch" | "fuel" | "manual" | "warnings";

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
  const [eventFilter, setEventFilter] = useState<EventFilter>("all");
  const [inspectedStep, setInspectedStep] = useState<StepRecord | null>(null);
  const [exactKw, setExactKw] = useState(300);
  const [gasPct, setGasPct] = useState(50);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);

  const { state, latest_record, metrics, config, specs, status, speed_sec, total_steps, event_log, history } = snapshot;
  const ratedKw = Number(specs.rated_power_kw ?? 400);
  const progressPct = total_steps > 0 ? Math.min(100, (state.step_index / total_steps) * 100) : 0;

  const triggerIntervention = async (label: string, kind: string, params: Record<string, unknown> = {}) => {
    await onIntervene(kind, params);
    setFeedback(label);
  };

  // Merge chronological event_log with step warnings so users can inspect any event or warning
  const timelineEvents = useMemo(() => {
    const combined: Array<EventLogEntry & { category: EventFilter }> = event_log.map((ev) => {
      const cat: EventFilter =
        ev.action === "Mode Switched"
          ? "switch"
          : ev.source === "Manual"
          ? "manual"
          : "fuel";
      return { ...ev, category: cat };
    });

    history.forEach((rec) => {
      if (rec.warnings && rec.warnings.trim().length > 0) {
        combined.push({
          step: rec.step_index,
          sim_time_hours: rec.sim_time_hours,
          source: "System",
          action: "Warning",
          detail: rec.warnings,
          category: "warnings",
        });
      }
    });

    combined.sort((a, b) => b.step - a.step);
    if (eventFilter === "all") return combined;
    return combined.filter((item) => item.category === eventFilter);
  }, [event_log, history, eventFilter]);

  const handleInspectEvent = (stepIdx: number) => {
    const rec = history.find((r) => r.step_index === stepIdx) ?? history[Math.max(0, stepIdx - 1)] ?? null;
    setInspectedStep(rec);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* Top Bar: Simulation Identity, Status, Clock & Playback Controls */}
      <div className="panel" style={{ display: "flex", flexDirection: "column", gap: 12, padding: "12px 16px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <span style={{ fontWeight: 700, fontSize: 14 }}>RMG Plant Simulation</span>
            <span className="badge">Scenario: {config.scenario_name}</span>
            <span className="badge">Controller: {config.controller_mode}</span>
            <span className="badge" style={{ color: status === "running" ? "var(--gas)" : "var(--text-primary)" }}>
              {status.toUpperCase()}
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span className="badge mono">{formatClock(state.sim_time_hours)} / {config.duration_hours}h</span>
            <span className="badge mono">Step {state.step_index}/{total_steps}</span>
          </div>
        </div>

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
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
                <button className="btn btn-danger" onClick={() => { setConfirmReset(false); setInspectedStep(null); onControl("reset"); }}>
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

            <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12.5, color: "var(--text-secondary)", cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={reduceAnimations}
                onChange={(e) => setReduceAnimations(e.target.checked)}
              />
              Reduce Motion
            </label>
          </div>

          <button className="btn" onClick={() => setShowInterventions((v) => !v)}>
            {showInterventions ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            Manual Interventions
          </button>
        </div>

        {/* Collapsible Live Manual Interventions */}
        {showInterventions && (
          <div className="grid-2" style={{ paddingTop: 10, borderTop: "1px solid var(--border)" }}>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
              <span style={{ fontSize: 12, color: "var(--text-secondary)", marginRight: 4 }}>Demand:</span>
              <button className="btn" onClick={() => triggerIntervention("Demand +25 kW", "demand_delta", { delta_kw: 25 })}>+25 kW</button>
              <button className="btn" onClick={() => triggerIntervention("Demand -25 kW", "demand_delta", { delta_kw: -25 })}>-25 kW</button>
              <input type="number" className="input-field mono" style={{ width: 78 }} value={exactKw} min={0} max={600} onChange={(e) => setExactKw(Number(e.target.value))} />
              <button className="btn" onClick={() => triggerIntervention(`Set ${exactKw} kW`, "demand_set", { demand_kw: exactKw })}>Set kW</button>
              <button className="btn" onClick={() => triggerIntervention("Spike 440 kW (2h)", "demand_spike", { spike_kw: 440, duration_hours: 2 })}>Spike</button>
              <button className="btn btn-danger" onClick={() => triggerIntervention("Shutdown (2h)", "shutdown", { duration_hours: 2 })}>Shutdown</button>
              <button className="btn" onClick={() => triggerIntervention("Demand Restored", "clear_demand")}>Clear</button>
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
              <span style={{ fontSize: 12, color: "var(--text-secondary)", marginRight: 4 }}>Fuels:</span>
              <input type="number" className="input-field mono" style={{ width: 68 }} value={gasPct} min={0} max={100} onChange={(e) => setGasPct(Number(e.target.value))} />
              <button className="btn" onClick={() => triggerIntervention(`Gas ${gasPct}% (3h)`, "gas_ratio", { ratio: gasPct / 100, duration_hours: 3 })}>Set Gas %</button>
              <button className="btn btn-danger" onClick={() => triggerIntervention("Gas Outage 0% (3h)", "gas_ratio", { ratio: 0, duration_hours: 3 })}>Gas Outage</button>
              <button className="btn" onClick={() => triggerIntervention("Gas Restored", "gas_restore")}>Restore Gas</button>
              <button className="btn" onClick={() => triggerIntervention(state.diesel_available ? "Diesel Off" : "Diesel On", "diesel_available", { available: !state.diesel_available })}>
                {state.diesel_available ? "Disable Diesel" : "Enable Diesel"}
              </button>
              <button className="btn" onClick={() => triggerIntervention(state.lpg_available ? "LPG Off" : "LPG On", "lpg_available", { available: !state.lpg_available })}>
                {state.lpg_available ? "Disable LPG" : "Enable LPG"}
              </button>
              {feedback && <span style={{ fontSize: 12, color: "var(--gas)" }}>{feedback}</span>}
            </div>
          </div>
        )}
      </div>

      {/* Center Stage: Large Interactive 3D Digital Twin + Compact Right Instrumentation Rail */}
      <div className="live-grid">
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <DigitalTwin3D
            state={state}
            latestRecord={latest_record}
            ratedPowerKw={ratedKw}
            selectedComponent={selectedComponent}
            onSelectComponent={setSelectedComponent}
            reduceAnimations={reduceAnimations}
            height={520}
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

      {/* Bottom: Intelligent Simulation Timeline & Clickable Event History */}
      <div className="panel" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <span style={{ fontWeight: 700, fontSize: 13.5 }}>Simulation Timeline & Event History</span>
            <span className="mono" style={{ fontSize: 12, color: "var(--text-secondary)" }}>
              {progressPct.toFixed(0)}% complete
            </span>
          </div>

          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            {(
              [
                ["all", "All"],
                ["switch", "Fuel Switch"],
                ["manual", "Manual"],
                ["warnings", "Warnings"],
              ] as Array<[EventFilter, string]>
            ).map(([key, label]) => (
              <button
                key={key}
                className={`btn ${eventFilter === key ? "btn-primary" : ""}`}
                style={{ height: 28, padding: "0 10px", fontSize: 12 }}
                onClick={() => setEventFilter(key)}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {/* Visual Progress Bar */}
        <div style={{ height: 8, borderRadius: 99, background: "var(--bg-main)", border: "1px solid var(--border)", overflow: "hidden" }}>
          <div style={{ width: `${progressPct}%`, height: "100%", background: "var(--electricity)", transition: "width 0.25s ease" }} />
        </div>

        <div className={inspectedStep ? "grid-2" : ""}>
          <div>
            {timelineEvents.length === 0 ? (
              <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
                No matching events yet. Start or step the simulation to track fuel switches, interventions, and warnings.
              </div>
            ) : (
              <div className="table-wrap" style={{ maxHeight: 190, overflowY: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr><th>Time</th><th>Source</th><th>Event</th><th>Detail</th><th>Inspect</th></tr>
                  </thead>
                  <tbody>
                    {timelineEvents.map((ev, i) => (
                      <tr key={`${ev.step}-${i}`}>
                        <td className="mono">{ev.sim_time_hours.toFixed(1)}h</td>
                        <td>{ev.source}</td>
                        <td><b>{ev.action}</b></td>
                        <td style={{ maxWidth: 340, overflow: "hidden", textOverflow: "ellipsis" }}>{ev.detail}</td>
                        <td>
                          <button
                            className="btn"
                            style={{ height: 26, padding: "0 8px", fontSize: 11.5 }}
                            onClick={() => handleInspectEvent(ev.step)}
                          >
                            State
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {inspectedStep && (
            <div className="panel-elevated" style={{ borderColor: "var(--electricity)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                <b style={{ fontSize: 13 }}>Step {inspectedStep.step_index} Snapshot ({inspectedStep.sim_time_hours.toFixed(1)}h)</b>
                <button className="btn" style={{ height: 26, padding: "0 8px", fontSize: 11.5 }} onClick={() => setInspectedStep(null)}>
                  Close
                </button>
              </div>
              <div className="grid-2 mono" style={{ fontSize: 12, gap: 6 }}>
                <div>Demand: <b>{inspectedStep.demand_kw.toFixed(1)} kW</b></div>
                <div>Generated: <b>{inspectedStep.generated_kw.toFixed(1)} kW</b></div>
                <div>Unserved: <b style={{ color: inspectedStep.unserved_kw > 0 ? "var(--critical)" : "var(--gas)" }}>{inspectedStep.unserved_kw.toFixed(1)} kW</b></div>
                <div>Gas Flow: <b>{inspectedStep.gas_flow_m3_hr.toFixed(1)} m³/hr</b></div>
                <div>Mode: <b>{inspectedStep.mode}</b></div>
                <div>Step Cost: <b>{inspectedStep.total_cost_bdt.toFixed(0)} BDT</b></div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
