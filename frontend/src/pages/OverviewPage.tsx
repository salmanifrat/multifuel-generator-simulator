import React, { useState } from "react";
import { ArrowRight, Play } from "lucide-react";
import { DigitalTwin3D } from "../components/DigitalTwin3D";
import { ComponentInspectorDrawer } from "../components/Instruments";
import type { ComponentId, PageId, SimSnapshot } from "../types";

interface Props {
  snapshot: SimSnapshot;
  onNavigate: (page: PageId) => void;
  onStartSimulation: () => void;
}

export const OverviewPage: React.FC<Props> = ({
  snapshot,
  onNavigate,
  onStartSimulation,
}) => {
  const [selected, setSelected] = useState<ComponentId>(null);
  const { state, latest_record, config, specs, status, event_log } = snapshot;
  const ratedKw = Number(specs.rated_power_kw ?? 400);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="overview-grid">
        {/* Left: Live 3D Plant Preview */}
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
            <div>
              <div style={{ fontSize: 16, fontWeight: 700 }}>Industrial Power Plant Digital Twin</div>
              <div style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 2 }}>
                Live 3D preview of the Caterpillar C15 (400 kW) multifuel generator, fuel lines, and RMG factory.
              </div>
            </div>
          </div>

          <DigitalTwin3D
            state={state}
            latestRecord={latest_record}
            ratedPowerKw={ratedKw}
            selectedComponent={selected}
            onSelectComponent={setSelected}
            reduceAnimations={false}
            height={420}
          />

          <ComponentInspectorDrawer
            selected={selected}
            onClose={() => setSelected(null)}
            state={state}
            latestRecord={latest_record}
            config={config}
            specs={specs}
          />
        </div>

        {/* Right: Plain-Language Status, Recent Events & Start Action */}
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div className="panel" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            <div>
              <div style={{ fontSize: 15, fontWeight: 700 }}>System Overview</div>
              <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 6, marginBottom: 0, lineHeight: 1.55 }}>
                This simulator models an industrial factory powered by a multifuel generator. It switches
                between <b>Natural Gas</b>, <b>Diesel</b>, and <b>LPG</b> as factory demand and fuel supply change.
              </p>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: 8, borderTop: "1px solid var(--border)", paddingTop: 12 }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                <span style={{ color: "var(--text-secondary)" }}>Status</span>
                <span className="mono" style={{ fontWeight: 600 }}>{status.toUpperCase()}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                <span style={{ color: "var(--text-secondary)" }}>Scenario</span>
                <span style={{ fontWeight: 600 }}>{config.scenario_name}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                <span style={{ color: "var(--text-secondary)" }}>Controller</span>
                <span style={{ fontWeight: 600 }}>{config.controller_mode}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                <span style={{ color: "var(--text-secondary)" }}>Factory Demand</span>
                <span className="mono" style={{ color: "var(--electricity)", fontWeight: 600 }}>{state.demand_kw.toFixed(1)} kW</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                <span style={{ color: "var(--text-secondary)" }}>Available Gas</span>
                <span className="mono" style={{ color: "var(--gas)", fontWeight: 600 }}>{state.gas_flow_m3_hr.toFixed(1)} m³/hr</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                <span style={{ color: "var(--text-secondary)" }}>Generator Status</span>
                <span style={{ fontWeight: 600 }}>{state.generator_status}</span>
              </div>
            </div>

            <div style={{ display: "flex", gap: 10, marginTop: 4 }}>
              <button className="btn btn-primary" style={{ flex: 1, height: 40 }} onClick={onStartSimulation}>
                <Play size={15} /> Start Simulation
              </button>
              <button className="btn" style={{ height: 40 }} onClick={() => onNavigate("scenarios")}>
                Configure <ArrowRight size={14} />
              </button>
            </div>
          </div>

          <div className="panel">
            <div style={{ fontSize: 13.5, fontWeight: 700, marginBottom: 8 }}>Recent Events</div>
            {event_log.length === 0 ? (
              <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
                No events yet. Start the simulation to observe live dispatch decisions.
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                {event_log.slice(0, 5).map((ev, i) => (
                  <div key={i} style={{ display: "flex", justifyContent: "space-between", fontSize: 12, padding: "6px 8px", background: "var(--bg-elevated)", borderRadius: 6 }}>
                    <span><b>{ev.action}</b> · <span style={{ color: "var(--text-secondary)" }}>{ev.detail}</span></span>
                    <span className="mono" style={{ color: "var(--text-secondary)" }}>{ev.sim_time_hours.toFixed(1)}h</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
