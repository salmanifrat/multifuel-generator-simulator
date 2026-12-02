import React from "react";
import { Play } from "lucide-react";
import type { ScenarioItem } from "../types";

interface Props {
  scenarios: ScenarioItem[];
  activeScenario: string;
  onLaunchScenario: (scenarioKey: string, recommendedController: string) => void;
}

export const ScenariosPage: React.FC<Props> = ({
  scenarios,
  activeScenario,
  onLaunchScenario,
}) => {
  const categories = Array.from(new Set(scenarios.map((s) => s.category)));

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="panel">
        <div style={{ fontWeight: 700, fontSize: 16 }}>Scenario Library</div>
        <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 4 }}>
          Select any verified backend scenario to configure the Digital Twin and launch it in Live Digital Twin.
        </div>
      </div>

      {categories.map((cat) => (
        <div key={cat} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div style={{ fontSize: 13, fontWeight: 700, color: "var(--text-secondary)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
            {cat}
          </div>
          <div className="grid-3">
            {scenarios
              .filter((s) => s.category === cat)
              .map((s) => {
                const isActive = s.key === activeScenario;
                return (
                  <div
                    key={s.key}
                    className="panel-elevated"
                    style={{
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "space-between",
                      gap: 10,
                      borderColor: isActive ? "var(--electricity)" : "var(--border)",
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 700, fontSize: 13.5 }}>{s.title}</div>
                      <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 6, lineHeight: 1.45 }}>
                        {s.description}
                      </div>
                      <div style={{ fontSize: 11.5, color: "var(--text-secondary)", marginTop: 8 }}>
                        Events: {s.events.length > 0 ? s.events.map((e) => String(e.name)).join(", ") : "Baseline profile"}
                      </div>
                      <div style={{ fontSize: 11.5, color: "var(--gas)", marginTop: 3 }}>
                        Recommended: {s.recommended_controller}
                      </div>
                    </div>
                    <button
                      className="btn btn-primary"
                      onClick={() => onLaunchScenario(s.key, s.recommended_controller)}
                    >
                      <Play size={13} /> Launch Scenario
                    </button>
                  </div>
                );
              })}
          </div>
        </div>
      ))}
    </div>
  );
};
