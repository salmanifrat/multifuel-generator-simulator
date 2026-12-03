import React, { useState } from "react";
import { ChevronDown, ChevronUp, Play } from "lucide-react";
import type { ScenarioItem, SimConfig } from "../types";

interface Props {
  scenarios: ScenarioItem[];
  config: SimConfig;
  onApplyAndLaunch: (payload: Record<string, unknown>) => Promise<void>;
}

const CONTROLLERS = [
  {
    key: "optimizer",
    title: "Greedy Smart Optimizer (Mode C)",
    desc: "Automatically picks the cheapest available & sustainable fuel at each step.",
  },
  {
    key: "milp",
    title: "MILP Multi-Period Optimizer",
    desc: "Optimizes across a lookahead horizon subject to tank, capacity, and switching constraints.",
  },
  {
    key: "baseline",
    title: "Gas + Diesel Baseline (Mode B)",
    desc: "Uses Natural Gas when usable, otherwise falls back directly to 100% Diesel.",
  },
  {
    key: "diesel_only",
    title: "Diesel Baseline (Mode A)",
    desc: "Runs 100% Diesel regardless of gas or LPG availability (reference baseline).",
  },
];

export const ScenariosControlsPage: React.FC<Props> = ({
  scenarios,
  config,
  onApplyAndLaunch,
}) => {
  const [selectedScenario, setSelectedScenario] = useState(config.scenario_name);
  const [selectedController, setSelectedController] = useState(config.controller_mode);
  const [durationHours, setDurationHours] = useState(config.duration_hours);
  const [dtMinutes, setDtMinutes] = useState(config.dt_minutes);
  const [cutoff, setCutoff] = useState(config.gas_cutoff_m3_hr);
  const [resume, setResume] = useState(config.gas_resume_m3_hr);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [seed, setSeed] = useState(config.seed);
  const [dieselTank, setDieselTank] = useState(config.diesel_initial_inventory_l === null ? "" : String(config.diesel_initial_inventory_l));
  const [lpgTank, setLpgTank] = useState(config.lpg_initial_inventory_kg === null ? "" : String(config.lpg_initial_inventory_kg));
  const [switchCost, setSwitchCost] = useState(config.switching_cost_bdt);
  const [minHold, setMinHold] = useState(config.min_mode_hold_steps);

  const chosenScenarioObj = scenarios.find((s) => s.key === selectedScenario);

  const handleLaunch = async () => {
    await onApplyAndLaunch({
      scenario_name: selectedScenario,
      controller_mode: selectedController,
      duration_hours: durationHours,
      dt_minutes: dtMinutes,
      gas_cutoff_m3_hr: cutoff,
      gas_resume_m3_hr: resume,
      seed,
      diesel_initial_inventory_l: dieselTank.trim() === "" ? null : Number(dieselTank),
      lpg_initial_inventory_kg: lpgTank.trim() === "" ? null : Number(lpgTank),
      switching_cost_bdt: switchCost,
      min_mode_hold_steps: minHold,
      apply_scenario: true,
    });
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {/* Step 1: Choose Scenario */}
      <div className="panel">
        <div style={{ fontWeight: 700, fontSize: 14.5, marginBottom: 4 }}>1. Choose Operating Scenario</div>
        <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginBottom: 12 }}>
          Select a real-world operating condition or disruption profile to test.
        </div>
        <div className="grid-3">
          {scenarios.map((s) => {
            const active = s.key === selectedScenario;
            return (
              <button
                key={s.key}
                className="panel-elevated"
                onClick={() => setSelectedScenario(s.key)}
                style={{
                  textAlign: "left",
                  cursor: "pointer",
                  borderColor: active ? "var(--electricity)" : "var(--border)",
                  background: active ? "#1a2b3d" : "var(--bg-elevated)",
                }}
              >
                <div style={{ fontSize: 11, color: "var(--gas)", fontWeight: 600 }}>{s.category}</div>
                <div style={{ fontSize: 13.5, fontWeight: 700, marginTop: 3, color: "var(--text-primary)" }}>{s.title}</div>
                <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 5, lineHeight: 1.45 }}>{s.description}</div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Step 2: Choose Controller */}
      <div className="panel">
        <div style={{ fontWeight: 700, fontSize: 14.5, marginBottom: 4 }}>2. Choose Dispatch Controller</div>
        <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginBottom: 12 }}>
          Decides which fuel mode the generator runs at every time step.
        </div>
        <div className="grid-2">
          {CONTROLLERS.map((c) => {
            const active = c.key === selectedController;
            return (
              <button
                key={c.key}
                className="panel-elevated"
                onClick={() => setSelectedController(c.key as any)}
                style={{
                  textAlign: "left",
                  cursor: "pointer",
                  borderColor: active ? "var(--electricity)" : "var(--border)",
                  background: active ? "#1a2b3d" : "var(--bg-elevated)",
                }}
              >
                <div style={{ fontSize: 13.5, fontWeight: 700, color: "var(--text-primary)" }}>{c.title}</div>
                <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 4, lineHeight: 1.45 }}>{c.desc}</div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Step 3: Demand & Supply Conditions + Advanced Accordion */}
      <div className="panel">
        <div style={{ fontWeight: 700, fontSize: 14.5, marginBottom: 12 }}>3. Time Resolution & Gas Switching Conditions</div>
        <div className="grid-4">
          <div>
            <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Duration (hours)</label>
            <select className="select-field" value={durationHours} onChange={(e) => setDurationHours(Number(e.target.value))}>
              <option value={24}>24 hours (1 day)</option>
              <option value={48}>48 hours (2 days)</option>
              <option value={72}>72 hours (3 days)</option>
              <option value={168}>168 hours (7 days)</option>
            </select>
          </div>
          <div>
            <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Time Step</label>
            <select className="select-field" value={dtMinutes} onChange={(e) => setDtMinutes(Number(e.target.value))}>
              <option value={60}>60 minutes</option>
              <option value={30}>30 minutes</option>
              <option value={15}>15 minutes</option>
            </select>
          </div>
          <div>
            <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Stop NG Below (m³/hr)</label>
            <input type="number" className="input-field mono" value={cutoff} step={0.5} onChange={(e) => setCutoff(Number(e.target.value))} />
          </div>
          <div>
            <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Resume NG Above (m³/hr)</label>
            <input type="number" className="input-field mono" value={resume} step={0.5} onChange={(e) => setResume(Number(e.target.value))} />
          </div>
        </div>

        <div style={{ marginTop: 14 }}>
          <button className="btn" onClick={() => setShowAdvanced((v) => !v)}>
            {showAdvanced ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            {showAdvanced ? "Hide Advanced Parameters" : "Advanced Technical Parameters"}
          </button>
          {showAdvanced && (
            <div className="grid-4" style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--border)" }}>
              <div>
                <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Random Seed</label>
                <input type="number" className="input-field mono" value={seed} min={0} onChange={(e) => setSeed(Number(e.target.value))} />
              </div>
              <div>
                <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Diesel Tank (L, blank=∞)</label>
                <input type="text" className="input-field mono" value={dieselTank} placeholder="Unlimited" onChange={(e) => setDieselTank(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>LPG Tank (kg, blank=∞)</label>
                <input type="text" className="input-field mono" value={lpgTank} placeholder="Unlimited" onChange={(e) => setLpgTank(e.target.value)} />
              </div>
              <div>
                <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Switch Cost (BDT) / Min Hold</label>
                <div style={{ display: "flex", gap: 6 }}>
                  <input type="number" className="input-field mono" value={switchCost} min={0} onChange={(e) => setSwitchCost(Number(e.target.value))} />
                  <input type="number" className="input-field mono" value={minHold} min={0} onChange={(e) => setMinHold(Number(e.target.value))} />
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Review & Launch */}
      <div className="panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <div style={{ fontSize: 13 }}>
          <b>Ready to Simulate:</b> {chosenScenarioObj?.title ?? selectedScenario} ·{" "}
          <span style={{ color: "var(--electricity)" }}>{selectedController}</span> ·{" "}
          <span className="mono">{durationHours}h ({dtMinutes} min steps)</span>
        </div>
        <button className="btn btn-primary" style={{ height: 40, padding: "0 20px" }} onClick={handleLaunch}>
          <Play size={15} /> Apply & Open Live Simulation
        </button>
      </div>
    </div>
  );
};
