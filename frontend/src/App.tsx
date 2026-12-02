import React, { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  BookOpen,
  Cpu,
  Home,
  Scale,
  Settings,
} from "lucide-react";
import {
  fetchScenarios,
  fetchState,
  openWsStream,
  postCompare,
  postConfigure,
  postControl,
  postIntervene,
} from "./api";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { ComparisonPage } from "./pages/ComparisonPage";
import { ConfigPage } from "./pages/ConfigPage";
import { LiveTwinPage } from "./pages/LiveTwinPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ScenariosPage } from "./pages/ScenariosPage";
import type { ComparisonItem, PageId, ScenarioItem, SimSnapshot } from "./types";

const NAV_ITEMS: Array<{ id: PageId; label: string; icon: React.ReactNode }> = [
  { id: "overview", label: "Overview", icon: <Home size={16} /> },
  { id: "twin", label: "Live Digital Twin", icon: <Cpu size={16} /> },
  { id: "scenarios", label: "Scenario Library", icon: <BookOpen size={16} /> },
  { id: "comparison", label: "Controller Comparison", icon: <Scale size={16} /> },
  { id: "analytics", label: "Analytics & Reports", icon: <BarChart3 size={16} /> },
  { id: "config", label: "System Configuration", icon: <Settings size={16} /> },
];

export const App: React.FC = () => {
  const [page, setPage] = useState<PageId>("overview");
  const [snapshot, setSnapshot] = useState<SimSnapshot | null>(null);
  const [scenarios, setScenarios] = useState<ScenarioItem[]>([]);
  const [comparison, setComparison] = useState<ComparisonItem[] | null>(null);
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

  const handleLaunchScenario = async (scenarioKey: string, recommendedController: string) => {
    await handleConfigure({
      scenario_name: scenarioKey,
      controller_mode: recommendedController,
      apply_scenario: true,
    });
    setPage("twin");
  };

  const handleRunCompare = async () => {
    const res = await postCompare();
    setComparison(res);
  };

  const handleStartAndOpenTwin = async () => {
    setPage("twin");
    await handleControl("start");
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-box">
          <div className="brand-title">INDUSTRIAL DIGITAL TWIN</div>
          <div className="brand-sub">Gas-to-Electricity Simulator</div>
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
        {snapshot && (
          <div className="panel-elevated" style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 6, color: "var(--text-primary)", fontWeight: 600 }}>
              <Activity size={13} color="#39C98A" /> {snapshot.status.toUpperCase()}
            </div>
            <div style={{ marginTop: 4 }}>Scenario: {snapshot.config.scenario_name}</div>
            <div>Controller: {snapshot.config.controller_mode}</div>
          </div>
        )}
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ fontWeight: 600, fontSize: 14 }}>
            {NAV_ITEMS.find((n) => n.id === page)?.label}
          </div>
          {snapshot && (
            <div style={{ display: "flex", gap: 10, fontSize: 12, color: "var(--text-secondary)" }}>
              <span>Plant: <b>Caterpillar C15 (400 kW)</b></span>
              <span>·</span>
              <span>Mode: <b>{snapshot.state.last_mode ?? "Standby"}</b></span>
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
              <div style={{ display: page === "twin" ? "block" : "none" }}>
                <LiveTwinPage
                  snapshot={snapshot}
                  onControl={handleControl}
                  onIntervene={handleIntervene}
                />
              </div>
              {page === "overview" && (
                <OverviewPage
                  snapshot={snapshot}
                  onNavigate={setPage}
                  onStartAndOpenTwin={handleStartAndOpenTwin}
                />
              )}
              {page === "scenarios" && (
                <ScenariosPage
                  scenarios={scenarios}
                  activeScenario={snapshot.config.scenario_name}
                  onLaunchScenario={handleLaunchScenario}
                />
              )}
              {page === "comparison" && (
                <ComparisonPage
                  config={snapshot.config}
                  comparison={comparison}
                  onRunCompare={handleRunCompare}
                />
              )}
              {page === "analytics" && <AnalyticsPage snapshot={snapshot} />}
              {page === "config" && (
                <ConfigPage
                  config={snapshot.config}
                  specs={snapshot.specs}
                  onApplyConfig={handleConfigure}
                />
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
};

export default App;
