import React, { useEffect, useState } from "react";
import { Activity, BarChart3, Cpu, Home, Settings, Sliders, X } from "lucide-react";
import {
  fetchScenarios,
  fetchState,
  openWsStream,
  postCompare,
  postConfigure,
  postControl,
  postIntervene,
} from "./api";
import { ConfigPage } from "./pages/ConfigPage";
import { LiveTwinPage } from "./pages/LiveTwinPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ResultsComparisonPage } from "./pages/ResultsComparisonPage";
import { ScenariosControlsPage } from "./pages/ScenariosControlsPage";
import type { ComparisonItem, PageId, ScenarioItem, SimSnapshot } from "./types";

const NAV_ITEMS: Array<{ id: PageId; label: string; icon: React.ReactNode }> = [
  { id: "overview", label: "Overview", icon: <Home size={16} /> },
  { id: "live", label: "Live Simulation", icon: <Cpu size={16} /> },
  { id: "scenarios", label: "Scenarios & Controls", icon: <Sliders size={16} /> },
  { id: "results", label: "Results & Comparison", icon: <BarChart3 size={16} /> },
];

export const App: React.FC = () => {
  const [page, setPage] = useState<PageId>("overview");
  const [snapshot, setSnapshot] = useState<SimSnapshot | null>(null);
  const [scenarios, setScenarios] = useState<ScenarioItem[]>([]);
  const [comparison, setComparison] = useState<ComparisonItem[] | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let ws: WebSocket | null = null;
    Promise.all([fetchState(), fetchScenarios()])
      .then(([snap, scens]) => {
        setSnapshot(snap);
        setScenarios(scens);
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

  const handleApplyAndLaunch = async (payload: Record<string, unknown>) => {
    await handleConfigure(payload);
    setPage("live");
  };

  const handleStartFromOverview = async () => {
    setPage("live");
    await handleControl("start");
  };

  const handleRunCompare = async () => {
    const res = await postCompare();
    setComparison(res);
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-box">
          <div className="brand-title">DIGITAL TWIN COMMAND</div>
          <div className="brand-sub">Multifuel Generator Simulator</div>
        </div>

        <nav style={{ flex: 1 }}>
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${page === item.id ? "active" : ""}`}
              onClick={() => setPage(item.id)}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {snapshot && (
            <div className="panel-elevated" style={{ fontSize: 12, color: "var(--text-secondary)" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6, color: "var(--text-primary)", fontWeight: 600 }}>
                <Activity size={13} color="#36C98F" /> {snapshot.status.toUpperCase()}
              </div>
              <div style={{ marginTop: 4 }}>{snapshot.config.scenario_name}</div>
              <div className="mono" style={{ fontSize: 11, marginTop: 2 }}>
                Step {snapshot.state.step_index}/{snapshot.total_steps}
              </div>
            </div>
          )}

          <button className="btn" style={{ width: "100%", justifyContent: "flex-start" }} onClick={() => setSettingsOpen(true)}>
            <Settings size={15} /> System Specs & Glossary
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ fontWeight: 600, fontSize: 14.5 }}>
            {NAV_ITEMS.find((n) => n.id === page)?.label}
          </div>
          {snapshot && (
            <div style={{ display: "flex", alignItems: "center", gap: 12, fontSize: 12.5, color: "var(--text-secondary)" }}>
              <span>Caterpillar C15 (<span className="mono">400 kW</span>)</span>
              <span>·</span>
              <span>Mode: <b style={{ color: "var(--text-primary)" }}>{snapshot.state.last_mode ?? "Standby"}</b></span>
            </div>
          )}
        </header>

        <main className="content">
          {error ? (
            <div className="panel" style={{ borderColor: "var(--critical)" }}>
              Failed to connect to Python simulation backend: {error}
            </div>
          ) : !snapshot ? (
            <div className="panel">Connecting to Python simulation engine...</div>
          ) : (
            <>
              <div style={{ display: page === "overview" ? "block" : "none" }}>
                <OverviewPage
                  snapshot={snapshot}
                  onNavigate={setPage}
                  onStartSimulation={handleStartFromOverview}
                />
              </div>
              <div style={{ display: page === "live" ? "block" : "none" }}>
                <LiveTwinPage
                  snapshot={snapshot}
                  onControl={handleControl}
                  onIntervene={handleIntervene}
                />
              </div>
              {page === "scenarios" && (
                <ScenariosControlsPage
                  scenarios={scenarios}
                  config={snapshot.config}
                  onApplyAndLaunch={handleApplyAndLaunch}
                />
              )}
              {page === "results" && (
                <ResultsComparisonPage
                  snapshot={snapshot}
                  comparison={comparison}
                  onRunCompare={handleRunCompare}
                />
              )}
            </>
          )}
        </main>
      </div>

      {/* Secondary Settings, Specs & Glossary Drawer */}
      {settingsOpen && snapshot && (
        <div className="drawer-backdrop" onClick={() => setSettingsOpen(false)}>
          <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
              <div style={{ fontWeight: 700, fontSize: 16 }}>System Specs, Settings & Glossary</div>
              <button className="btn" onClick={() => setSettingsOpen(false)}>
                <X size={14} /> Close
              </button>
            </div>
            <ConfigPage
              config={snapshot.config}
              specs={snapshot.specs}
              onApplyConfig={handleConfigure}
            />
          </div>
        </div>
      )}
    </div>
  );
};

export default App;
