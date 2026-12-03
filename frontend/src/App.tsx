import React, { useEffect, useState } from "react";
import { Archive, BookOpen, CheckCircle2, Cpu, FileBarChart2, Sliders, Trash2, X } from "lucide-react";
import {
  deleteSavedRun,
  fetchSavedRuns,
  fetchScenarios,
  fetchState,
  openWsStream,
  postCompare,
  postConfigure,
  postControl,
  postIntervene,
  postSaveRun,
} from "./api";
import { ConfigPage } from "./pages/ConfigPage";
import { LiveTwinPage } from "./pages/LiveTwinPage";
import { ResultsComparisonPage } from "./pages/ResultsComparisonPage";
import { ScenariosControlsPage } from "./pages/ScenariosControlsPage";
import type { ComparisonItem, SavedRunItem, ScenarioItem, SimSnapshot, StageId } from "./types";

const STAGES: Array<{ id: StageId; step: number; label: string; icon: React.ReactNode }> = [
  { id: "configure", step: 1, label: "1. Configure", icon: <Sliders size={15} /> },
  { id: "simulate", step: 2, label: "2. Simulate", icon: <Cpu size={15} /> },
  { id: "results", step: 3, label: "3. Review Results", icon: <FileBarChart2 size={15} /> },
];

export const App: React.FC = () => {
  const [stage, setStage] = useState<StageId>("configure");
  const [snapshot, setSnapshot] = useState<SimSnapshot | null>(null);
  const [scenarios, setScenarios] = useState<ScenarioItem[]>([]);
  const [comparison, setComparison] = useState<ComparisonItem[] | null>(null);
  const [savedRuns, setSavedRuns] = useState<SavedRunItem[]>([]);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [runsOpen, setRunsOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let ws: WebSocket | null = null;
    Promise.all([fetchState(), fetchScenarios(), fetchSavedRuns()])
      .then(([snap, scens, runs]) => {
        setSnapshot(snap);
        setScenarios(scens);
        setSavedRuns(runs);
        ws = openWsStream((nextSnap) => setSnapshot(nextSnap));
      })
      .catch((err) => setError(String(err)));

    return () => {
      if (ws) ws.close();
    };
  }, []);

  const handleControl = async (
    action: "start" | "pause" | "resume" | "step" | "run_all" | "reset" | "set_speed",
    extra: Record<string, unknown> = {}
  ) => {
    const next = await postControl(action, extra);
    setSnapshot(next);
  };

  const handleIntervene = async (kind: string, params: Record<string, unknown> = {}) => {
    const next = await postIntervene(kind, params);
    setSnapshot(next);
  };

  const handleConfigure = async (payload: Record<string, unknown>) => {
    const next = await postConfigure(payload);
    setSnapshot(next);
  };

  const handleApplyAndContinue = async (payload: Record<string, unknown>) => {
    await handleConfigure(payload);
    setStage("simulate");
  };

  const handleRunCompare = async () => {
    const res = await postCompare();
    setComparison(res);
  };

  const handleSaveRun = async (name: string) => {
    await postSaveRun(name);
    const runs = await fetchSavedRuns();
    setSavedRuns(runs);
  };

  const handleDeleteRun = async (runId: string) => {
    await deleteSavedRun(runId);
    setSavedRuns((prev) => prev.filter((r) => r.run_id !== runId));
  };

  return (
    <div className="app-shell" style={{ flexDirection: "column" }}>
      {/* Persistent 3-Stage Top Command Header */}
      <header className="topbar" style={{ height: 62, padding: "0 24px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <div>
            <div className="brand-title" style={{ fontSize: 14 }}>MULTIFUEL GENERATOR DIGITAL TWIN</div>
            <div className="brand-sub" style={{ marginTop: 1 }}>Caterpillar C15 (400 kW) · RMG Industrial Simulator</div>
          </div>
        </div>

        {/* 3-Stage Stepper */}
        <nav style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {STAGES.map((s, idx) => {
            const active = stage === s.id;
            return (
              <React.Fragment key={s.id}>
                <button
                  className={`btn ${active ? "btn-primary" : ""}`}
                  style={{ height: 36, padding: "0 14px", fontWeight: active ? 600 : 500 }}
                  onClick={() => setStage(s.id)}
                >
                  {s.icon}
                  <span>{s.label}</span>
                </button>
                {idx < STAGES.length - 1 && (
                  <span style={{ color: "var(--text-secondary)", fontSize: 12 }}>→</span>
                )}
              </React.Fragment>
            );
          })}
        </nav>

        {/* Secondary Features (Uncluttered) */}
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <button className="btn" onClick={() => setRunsOpen(true)}>
            <Archive size={14} /> Saved Runs ({savedRuns.length})
          </button>
          <button className="btn" onClick={() => setSettingsOpen(true)}>
            <BookOpen size={14} /> Specs & Glossary
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="content">
        {error ? (
          <div className="panel" style={{ borderColor: "var(--critical)" }}>
            <b>Backend Disconnected:</b> {error}. Ensure Uvicorn is running on port 8000.
          </div>
        ) : !snapshot ? (
          <div className="panel">Connecting to Python simulation engine...</div>
        ) : (
          <>
            {stage === "configure" && (
              <ScenariosControlsPage
                scenarios={scenarios}
                config={snapshot.config}
                specs={snapshot.specs}
                onApplyAndContinue={handleApplyAndContinue}
              />
            )}

            {/* Keep 3D Twin mounted across stage switches so WebGL & camera persist */}
            <div style={{ display: stage === "simulate" ? "block" : "none" }}>
              <LiveTwinPage
                snapshot={snapshot}
                onControl={handleControl}
                onIntervene={handleIntervene}
              />
            </div>

            {stage === "results" && (
              <ResultsComparisonPage
                snapshot={snapshot}
                comparison={comparison}
                onRunCompare={handleRunCompare}
                onSaveRun={handleSaveRun}
              />
            )}
          </>
        )}
      </main>

      {/* Saved Runs Persistent History Drawer */}
      {runsOpen && (
        <div className="drawer-backdrop" onClick={() => setRunsOpen(false)}>
          <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
              <div style={{ fontWeight: 700, fontSize: 16 }}>Saved Simulation Runs (Persistent)</div>
              <button className="btn" onClick={() => setRunsOpen(false)}><X size={14} /> Close</button>
            </div>
            {savedRuns.length === 0 ? (
              <div className="panel-elevated" style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                No saved runs yet. Complete a simulation and click <b>Save Run</b> in <b>3. Review Results</b>.
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                {savedRuns.map((r) => (
                  <div key={r.run_id} className="panel-elevated" style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <div style={{ fontWeight: 700, fontSize: 13.5, display: "flex", alignItems: "center", gap: 6 }}>
                        <CheckCircle2 size={14} color="#36C98F" /> {r.name}
                      </div>
                      <button className="btn btn-danger" style={{ height: 28, padding: "0 8px" }} onClick={() => handleDeleteRun(r.run_id)}>
                        <Trash2 size={13} />
                      </button>
                    </div>
                    <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                      Scenario: <b>{r.scenario_name}</b> · Controller: <b>{r.controller_mode}</b> · {r.config.duration_hours}h ({r.config.dt_minutes}m)
                    </div>
                    <div className="mono" style={{ fontSize: 12, display: "flex", gap: 14, flexWrap: "wrap" }}>
                      <span>Cost: <b>{r.metrics.total_operating_cost_bdt.toLocaleString(undefined, { maximumFractionDigits: 0 })} BDT</b></span>
                      <span>Gen: <b>{r.metrics.generated_electricity_kwh.toFixed(0)} kWh</b></span>
                      <span>Unserved: <b style={{ color: r.metrics.unserved_electricity_kwh > 0 ? "var(--critical)" : "var(--gas)" }}>{r.metrics.unserved_electricity_kwh.toFixed(1)} kWh</b></span>
                      <span>CO₂: <b>{r.metrics.total_co2_kg.toFixed(0)} kg</b></span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Secondary Specs, Technical Settings & Glossary Drawer */}
      {settingsOpen && snapshot && (
        <div className="drawer-backdrop" onClick={() => setSettingsOpen(false)}>
          <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
              <div style={{ fontWeight: 700, fontSize: 16 }}>System Specs, Settings & Glossary</div>
              <button className="btn" onClick={() => setSettingsOpen(false)}><X size={14} /> Close</button>
            </div>
            <ConfigPage config={snapshot.config} specs={snapshot.specs} onApplyConfig={handleConfigure} />
          </div>
        </div>
      )}
    </div>
  );
};

export default App;
