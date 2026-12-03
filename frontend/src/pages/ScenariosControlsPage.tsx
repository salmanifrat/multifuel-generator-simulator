import React, { useState } from "react";
import { ArrowRight, ChevronDown, ChevronUp, Info } from "lucide-react";
import type { ScenarioItem, SimConfig } from "../types";

interface Props {
  scenarios: ScenarioItem[];
  config: SimConfig;
  specs: Record<string, any>;
  onApplyAndContinue: (payload: Record<string, unknown>) => Promise<void>;
}

const CONTROLLERS = [
  {
    key: "optimizer",
    title: "Greedy Smart Optimizer (Mode C)",
    tooltip: "Evaluates all available fuels at each step and picks the lowest-cost sustainable option.",
    desc: "Switches automatically between Natural Gas, LPG, and Diesel to minimize step operating cost.",
  },
  {
    key: "milp",
    title: "MILP Multi-Period Optimizer",
    tooltip: "Mixed-Integer Linear Programming across a lookahead horizon with tank and switching constraints.",
    desc: "Optimizes dispatch over a planning horizon subject to tank limits, capacity, and switching costs.",
  },
  {
    key: "baseline",
    title: "Gas + Diesel Baseline (Mode B)",
    tooltip: "Uses Dual-Fuel Natural Gas when usable; otherwise falls back to 100% Diesel.",
    desc: "Standard dual-fuel operation without LPG backup switching.",
  },
  {
    key: "diesel_only",
    title: "Diesel Baseline (Mode A)",
    tooltip: "Runs 100% Diesel at every step regardless of gas or LPG availability.",
    desc: "Reference baseline representing an unmodified diesel-only generator.",
  },
];

export const ScenariosControlsPage: React.FC<Props> = ({
  scenarios,
  config,
  specs,
  onApplyAndContinue,
}) => {
  const defaultPrices = specs.fuel_prices_bdt ?? {};
  const defaultMaxGasPct = Math.round(Number(specs.dual_fuel_substitution?.max_gas_ratio ?? 0.7) * 100);

  const [selectedScenario, setSelectedScenario] = useState(config.scenario_name);
  const [selectedController, setSelectedController] = useState(config.controller_mode);
  const [durationHours, setDurationHours] = useState(config.duration_hours);
  const [dtMinutes, setDtMinutes] = useState(config.dt_minutes);
  const [cutoff, setCutoff] = useState(config.gas_cutoff_m3_hr);
  const [resume, setResume] = useState(config.gas_resume_m3_hr);
  const [dieselPrice, setDieselPrice] = useState(config.diesel_price_bdt ?? Number(defaultPrices.diesel_per_liter ?? 135));
  const [ngPrice, setNgPrice] = useState(config.ng_price_bdt ?? Number(defaultPrices.natural_gas_per_m3 ?? 42));
  const [lpgPrice, setLpgPrice] = useState(config.lpg_price_bdt ?? Number(defaultPrices.lpg_per_kg ?? 171.68));
  const [maxGasPct, setMaxGasPct] = useState(
    config.max_gas_ratio_override != null ? Math.round(config.max_gas_ratio_override * 100) : defaultMaxGasPct
  );
  const [demandMult, setDemandMult] = useState(config.demand_multiplier);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [seed, setSeed] = useState(config.seed);
  const [dieselTank, setDieselTank] = useState(
    config.diesel_initial_inventory_l === null ? "" : String(config.diesel_initial_inventory_l)
  );
  const [lpgTank, setLpgTank] = useState(
    config.lpg_initial_inventory_kg === null ? "" : String(config.lpg_initial_inventory_kg)
  );
  const [switchCost, setSwitchCost] = useState(config.switching_cost_bdt);
  const [minHold, setMinHold] = useState(config.min_mode_hold_steps);
  const [saving, setSaving] = useState(false);

  const chosenScenarioObj = scenarios.find((s) => s.key === selectedScenario);

  const handleLaunch = async () => {
    setSaving(true);
    try {
      await onApplyAndContinue({
        scenario_name: selectedScenario,
        controller_mode: selectedController,
        duration_hours: durationHours,
        dt_minutes: dtMinutes,
        demand_multiplier: demandMult,
        gas_cutoff_m3_hr: cutoff,
        gas_resume_m3_hr: resume,
        diesel_price_bdt: dieselPrice,
        ng_price_bdt: ngPrice,
        lpg_price_bdt: lpgPrice,
        max_gas_ratio_override: maxGasPct / 100,
        seed,
        diesel_initial_inventory_l: dieselTank.trim() === "" ? null : Number(dieselTank),
        lpg_initial_inventory_kg: lpgTank.trim() === "" ? null : Number(lpgTank),
        switching_cost_bdt: switchCost,
        min_mode_hold_steps: minHold,
        apply_scenario: true,
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18, maxWidth: 1180, margin: "0 auto" }}>
      {/* Plain-language introduction */}
      <div className="panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 16 }}>Stage 1: Configure Your Simulation</div>
          <div style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 4 }}>
            Model an industrial RMG factory powered by a <b>Caterpillar C15 (400 kW)</b> multifuel generator.
            Pick a scenario, choose a controller, and proceed to the live 3D simulation.
          </div>
        </div>
      </div>

      {/* Step 1: Scenario */}
      <div className="panel">
        <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 4 }}>A. Operating Scenario</div>
        <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginBottom: 12 }}>
          Determines factory electricity demand and natural gas availability over time.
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
                <div style={{ fontSize: 13.5, fontWeight: 700, marginTop: 3, color: "var(--text-primary)" }}>
                  {s.title}
                </div>
                <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 5, lineHeight: 1.45 }}>
                  {s.description}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Step 2: Controller */}
      <div className="panel">
        <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 4 }}>B. Dispatch Controller</div>
        <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginBottom: 12 }}>
          Controls how the generator switches between Natural Gas, LPG, and Diesel.
        </div>
        <div className="grid-2">
          {CONTROLLERS.map((c) => {
            const active = c.key === selectedController;
            return (
              <button
                key={c.key}
                className="panel-elevated"
                title={c.tooltip}
                onClick={() => setSelectedController(c.key as any)}
                style={{
                  textAlign: "left",
                  cursor: "pointer",
                  borderColor: active ? "var(--electricity)" : "var(--border)",
                  background: active ? "#1a2b3d" : "var(--bg-elevated)",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span style={{ fontSize: 13.5, fontWeight: 700, color: "var(--text-primary)" }}>{c.title}</span>
                  <Info size={14} color="#94A3B3" />
                </div>
                <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 5, lineHeight: 1.45 }}>
                  {c.desc}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Step 3: Essential Conditions + Progressive Advanced Disclosure */}
      <div className="panel">
        <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 12 }}>C. Essential Simulation Conditions</div>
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
            <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Time Step Resolution</label>
            <select className="select-field" value={dtMinutes} onChange={(e) => setDtMinutes(Number(e.target.value))}>
              <option value={60}>60 minutes</option>
              <option value={30}>30 minutes</option>
              <option value={15}>15 minutes</option>
            </select>
          </div>
          <div>
            <label style={{ fontSize: 12, color: "var(--text-secondary)" }} title="Minimum flow (m³/hr) before gas is cut off">
              Stop NG Below (m³/hr)
            </label>
            <input type="number" className="input-field mono" value={cutoff} step={0.5} onChange={(e) => setCutoff(Number(e.target.value))} />
          </div>
          <div>
            <label style={{ fontSize: 12, color: "var(--text-secondary)" }} title="Flow (m³/hr) required to resume gas after cutoff">
              Resume NG Above (m³/hr)
            </label>
            <input type="number" className="input-field mono" value={resume} step={0.5} onChange={(e) => setResume(Number(e.target.value))} />
          </div>
        </div>

        <div style={{ marginTop: 14 }}>
          <button className="btn" onClick={() => setShowAdvanced((v) => !v)}>
            {showAdvanced ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            {showAdvanced ? "Hide Advanced Technical Parameters" : "Advanced Technical Parameters"}
          </button>
          {showAdvanced && (
            <div style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--border)", display: "flex", flexDirection: "column", gap: 12 }}>
              <div className="grid-4">
                <div>
                  <label style={{ fontSize: 12, color: "var(--diesel)" }}>Diesel Price (BDT/L)</label>
                  <input type="number" className="input-field mono" value={dieselPrice} min={0} step={0.5} onChange={(e) => setDieselPrice(Number(e.target.value))} />
                </div>
                <div>
                  <label style={{ fontSize: 12, color: "var(--gas)" }}>Natural Gas Price (BDT/m³)</label>
                  <input type="number" className="input-field mono" value={ngPrice} min={0} step={0.5} onChange={(e) => setNgPrice(Number(e.target.value))} />
                </div>
                <div>
                  <label style={{ fontSize: 12, color: "var(--lpg)" }}>LPG Price (BDT/kg)</label>
                  <input type="number" className="input-field mono" value={lpgPrice} min={0} step={0.5} onChange={(e) => setLpgPrice(Number(e.target.value))} />
                </div>
                <div>
                  <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Max Gas Substitution (%)</label>
                  <input type="number" className="input-field mono" value={maxGasPct} min={0} max={75} step={1} onChange={(e) => setMaxGasPct(Number(e.target.value))} />
                </div>
              </div>

              <div className="grid-4">
                <div>
                  <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Demand Multiplier</label>
                  <input type="number" className="input-field mono" value={demandMult} min={0.3} max={1.8} step={0.05} onChange={(e) => setDemandMult(Number(e.target.value))} />
                </div>
                <div>
                  <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Random Seed</label>
                  <input type="number" className="input-field mono" value={seed} min={0} onChange={(e) => setSeed(Number(e.target.value))} />
                </div>
                <div>
                  <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Diesel / LPG Tank (blank = ∞)</label>
                  <div style={{ display: "flex", gap: 6 }}>
                    <input type="text" className="input-field mono" value={dieselTank} placeholder="Diesel L" onChange={(e) => setDieselTank(e.target.value)} />
                    <input type="text" className="input-field mono" value={lpgTank} placeholder="LPG kg" onChange={(e) => setLpgTank(e.target.value)} />
                  </div>
                </div>
                <div>
                  <label style={{ fontSize: 12, color: "var(--text-secondary)" }}>Switch Cost (BDT) / Min Hold</label>
                  <div style={{ display: "flex", gap: 6 }}>
                    <input type="number" className="input-field mono" value={switchCost} min={0} onChange={(e) => setSwitchCost(Number(e.target.value))} />
                    <input type="number" className="input-field mono" value={minHold} min={0} onChange={(e) => setMinHold(Number(e.target.value))} />
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Review & Proceed */}
      <div className="panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12, borderColor: "var(--electricity)" }}>
        <div style={{ fontSize: 13 }}>
          <b>Configuration Summary:</b> {chosenScenarioObj?.title ?? selectedScenario} ·{" "}
          <span style={{ color: "var(--electricity)" }}>{selectedController}</span> ·{" "}
          <span className="mono">{durationHours}h ({dtMinutes}m steps)</span>
        </div>
        <button className="btn btn-primary" style={{ height: 40, padding: "0 20px" }} onClick={handleLaunch} disabled={saving}>
          {saving ? "Applying..." : "Apply & Continue to Simulate"} <ArrowRight size={15} />
        </button>
      </div>
    </div>
  );
};
