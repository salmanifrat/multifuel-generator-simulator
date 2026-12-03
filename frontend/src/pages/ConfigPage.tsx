import React, { useState } from "react";
import { Save } from "lucide-react";
import type { SimConfig } from "../types";

interface Props {
  config: SimConfig;
  specs: Record<string, any>;
  onApplyConfig: (payload: Record<string, unknown>) => Promise<void>;
}

const GLOSSARY = [
  ["kW", "Kilowatts: instantaneous electrical power demand or generator output."],
  ["kWh", "Kilowatt-hours: total electrical energy over time (Power × Hours)."],
  ["Generator Capacity", "Maximum rated electrical output (400 kW for Caterpillar C15 Prime)."],
  ["Generator Loading", "Percentage of rated capacity currently in use (Output / 400 kW)."],
  ["Natural Gas Flow", "Factory-gate deliverable gas rate in m³/hr (max 76.16 m³/hr at 100% C15 dual-fuel)."],
  ["Unserved Demand", "Electricity requested by the factory that could not be supplied due to capacity or fuel limits."],
  ["Hysteresis", "A deadband gap between Stop (24.22 m³/hr) and Resume (26.64 m³/hr) to prevent rapid on/off switching."],
  ["Controller", "The decision algorithm choosing the fuel mode and output level at each time step."],
  ["MILP", "Mixed-Integer Linear Programming: optimizes fuel dispatch across a multi-step horizon subject to constraints."],
  ["Lookahead Horizon", "Number of future steps considered by the MILP optimizer."],
];

export const ConfigPage: React.FC<Props> = ({ config, specs, onApplyConfig }) => {
  const [durationHours, setDurationHours] = useState(config.duration_hours);
  const [dtMinutes, setDtMinutes] = useState(config.dt_minutes);
  const [seed, setSeed] = useState(config.seed);
  const [controllerMode, setControllerMode] = useState(config.controller_mode);
  const [cutoff, setCutoff] = useState(config.gas_cutoff_m3_hr);
  const [resume, setResume] = useState(config.gas_resume_m3_hr);
  const [dieselTank, setDieselTank] = useState<string>(config.diesel_initial_inventory_l === null ? "" : String(config.diesel_initial_inventory_l));
  const [lpgTank, setLpgTank] = useState<string>(config.lpg_initial_inventory_kg === null ? "" : String(config.lpg_initial_inventory_kg));
  const [switchCost, setSwitchCost] = useState(config.switching_cost_bdt);
  const [minHold, setMinHold] = useState(config.min_mode_hold_steps);
  const [horizon, setHorizon] = useState(config.lookahead_horizon_steps);
  const [dieselPrice, setDieselPrice] = useState(config.diesel_price_bdt ?? Number(specs.fuel_prices_bdt?.diesel_per_liter ?? 135));
  const [ngPrice, setNgPrice] = useState(config.ng_price_bdt ?? Number(specs.fuel_prices_bdt?.natural_gas_per_m3 ?? 42));
  const [lpgPrice, setLpgPrice] = useState(config.lpg_price_bdt ?? Number(specs.fuel_prices_bdt?.lpg_per_kg ?? 171.68));
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const handleSave = async () => {
    await onApplyConfig({
      duration_hours: durationHours,
      dt_minutes: dtMinutes,
      seed,
      controller_mode: controllerMode,
      gas_cutoff_m3_hr: cutoff,
      gas_resume_m3_hr: resume,
      diesel_price_bdt: dieselPrice,
      ng_price_bdt: ngPrice,
      lpg_price_bdt: lpgPrice,
      diesel_initial_inventory_l: dieselTank.trim() === "" ? null : Number(dieselTank),
      lpg_initial_inventory_kg: lpgTank.trim() === "" ? null : Number(lpgTank),
      switching_cost_bdt: switchCost,
      min_mode_hold_steps: minHold,
      lookahead_horizon_steps: horizon,
      apply_scenario: false,
    });
    setSavedMsg("Configuration applied & engine reset.");
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="panel" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 16 }}>System Configuration & Glossary</div>
          <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 3 }}>
            Manufacturer specifications are separated from operational assumptions and user settings.
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          {savedMsg && <span style={{ fontSize: 12, color: "var(--success)" }}>{savedMsg}</span>}
          <button className="btn btn-primary" onClick={handleSave}>
            <Save size={14} /> Apply & Reset Engine
          </button>
        </div>
      </div>

      <div className="grid-2">
        <div className="panel">
          <div style={{ fontWeight: 700, fontSize: 13.5, marginBottom: 10 }}>User-Configurable Simulation Settings</div>
          <div className="grid-2">
            <div>
              <label style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>Duration (hours)</label>
              <input type="number" className="input-field" value={durationHours} min={1} max={168} onChange={(e) => setDurationHours(Number(e.target.value))} />
            </div>
            <div>
              <label style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>Time Step (minutes)</label>
              <select className="select-field" value={dtMinutes} onChange={(e) => setDtMinutes(Number(e.target.value))}>
                <option value={60}>60 min</option>
                <option value={30}>30 min</option>
                <option value={15}>15 min</option>
              </select>
            </div>
            <div>
              <label style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>Random Seed</label>
              <input type="number" className="input-field" value={seed} min={0} onChange={(e) => setSeed(Number(e.target.value))} />
            </div>
            <div>
              <label style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>Controller Mode</label>
              <select className="select-field" value={controllerMode} onChange={(e) => setControllerMode(e.target.value as any)}>
                <option value="optimizer">Smart Optimizer (Mode C)</option>
                <option value="milp">MILP Multi-Period</option>
                <option value="baseline">NG + Diesel (Mode B)</option>
                <option value="diesel_only">100% Diesel (Mode A)</option>
              </select>
            </div>
            <div>
              <label style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>Diesel Tank Limit (L, blank=∞)</label>
              <input type="text" className="input-field" value={dieselTank} placeholder="Unlimited" onChange={(e) => setDieselTank(e.target.value)} />
            </div>
            <div>
              <label style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>LPG Tank Limit (kg, blank=∞)</label>
              <input type="text" className="input-field" value={lpgTank} placeholder="Unlimited" onChange={(e) => setLpgTank(e.target.value)} />
            </div>
            <div>
              <label style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>Gas Cutoff (m³/hr)</label>
              <input type="number" className="input-field" value={cutoff} step={0.5} onChange={(e) => setCutoff(Number(e.target.value))} />
            </div>
            <div>
              <label style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>Gas Resume (m³/hr)</label>
              <input type="number" className="input-field" value={resume} step={0.5} onChange={(e) => setResume(Number(e.target.value))} />
            </div>
            <div>
              <label style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>Switching Cost (BDT)</label>
              <input type="number" className="input-field" value={switchCost} min={0} onChange={(e) => setSwitchCost(Number(e.target.value))} />
            </div>
            <div>
              <label style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>Min Hold (steps) / MILP Horizon</label>
              <div style={{ display: "flex", gap: 6 }}>
                <input type="number" className="input-field" value={minHold} min={0} onChange={(e) => setMinHold(Number(e.target.value))} />
                <input type="number" className="input-field" value={horizon} min={1} max={24} onChange={(e) => setHorizon(Number(e.target.value))} />
              </div>
            </div>
            <div>
              <label style={{ fontSize: 11.5, color: "var(--diesel)" }}>Diesel Price (BDT/L)</label>
              <input type="number" className="input-field mono" value={dieselPrice} min={0} step={0.5} onChange={(e) => setDieselPrice(Number(e.target.value))} />
            </div>
            <div>
              <label style={{ fontSize: 11.5, color: "var(--gas)" }}>NG Price (BDT/m³) / LPG (BDT/kg)</label>
              <div style={{ display: "flex", gap: 6 }}>
                <input type="number" className="input-field mono" value={ngPrice} min={0} step={0.5} onChange={(e) => setNgPrice(Number(e.target.value))} />
                <input type="number" className="input-field mono" value={lpgPrice} min={0} step={0.5} onChange={(e) => setLpgPrice(Number(e.target.value))} />
              </div>
            </div>
          </div>
        </div>

        <div className="panel">
          <div style={{ fontWeight: 700, fontSize: 13.5, marginBottom: 10 }}>Manufacturer Specs & Documented Assumptions</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8, fontSize: 12.5, color: "var(--text-secondary)" }}>
            <div><b>Manufacturer Spec:</b> {specs.generator} ({specs.rated_power_kw} kW Prime)</div>
            <div><b>Diesel Curve (L/hr):</b> 25%: {specs.diesel_consumption_l_per_hr?.["25"]} | 50%: {specs.diesel_consumption_l_per_hr?.["50"]} | 75%: {specs.diesel_consumption_l_per_hr?.["75"]} | 100%: {specs.diesel_consumption_l_per_hr?.["100"]}</div>
            <div><b>Dual-Fuel Limit:</b> Max {(specs.dual_fuel_substitution?.max_gas_ratio * 100).toFixed(0)}% gas / Min {(specs.dual_fuel_substitution?.min_pilot_diesel_ratio * 100).toFixed(0)}% pilot diesel</div>
            <div><b>Fuel Prices (BDT):</b> Diesel {specs.fuel_prices_bdt?.diesel_per_liter}/L · NG {specs.fuel_prices_bdt?.natural_gas_per_m3}/m³ · LPG {specs.fuel_prices_bdt?.lpg_per_kg}/kg</div>
            <div style={{ borderTop: "1px solid var(--border)", paddingTop: 8 }}>
              <b>Assumptions:</b> Minimum stable load {(config.min_stable_load_ratio * 100).toFixed(0)}% (100 kW) matches lowest C15 datasheet point; factory-gate gas supply (max {config.max_factory_gas_flow_m3_hr} m³/hr) does not model national pipeline hydraulics.
            </div>
          </div>
        </div>
      </div>

      <div className="panel">
        <div style={{ fontWeight: 700, fontSize: 13.5, marginBottom: 10 }}>Technical Glossary</div>
        <div className="grid-2">
          {GLOSSARY.map(([term, def]) => (
            <div key={term} style={{ fontSize: 12.5, padding: "6px 10px", background: "var(--bg-elevated)", borderRadius: 6, border: "1px solid var(--border)" }}>
              <b style={{ color: "var(--electricity)" }}>{term}:</b> <span style={{ color: "var(--text-secondary)" }}>{def}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
