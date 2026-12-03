import type { ComparisonItem, SavedRunItem, ScenarioItem, SimSnapshot } from "./types";

const API_BASE = "";

export async function fetchState(): Promise<SimSnapshot> {
  const res = await fetch(`${API_BASE}/api/state`);
  if (!res.ok) throw new Error("Failed to load simulation state");
  return res.json();
}

export async function fetchScenarios(): Promise<ScenarioItem[]> {
  const res = await fetch(`${API_BASE}/api/scenarios`);
  if (!res.ok) throw new Error("Failed to load scenarios");
  const data = await res.json();
  return data.scenarios;
}

export async function postConfigure(payload: Record<string, unknown>): Promise<SimSnapshot> {
  const res = await fetch(`${API_BASE}/api/configure`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to configure simulation");
  return res.json();
}

export async function postControl(
  action: "start" | "pause" | "resume" | "step" | "run_all" | "reset" | "set_speed",
  extra: Record<string, unknown> = {}
): Promise<SimSnapshot> {
  const res = await fetch(`${API_BASE}/api/control`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action, ...extra }),
  });
  if (!res.ok) throw new Error(`Control action '${action}' failed`);
  return res.json();
}

export async function postIntervene(
  kind: string,
  params: Record<string, unknown> = {}
): Promise<SimSnapshot> {
  const res = await fetch(`${API_BASE}/api/intervene`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ kind, ...params }),
  });
  if (!res.ok) throw new Error(`Intervention '${kind}' failed`);
  return res.json();
}

export async function postCompare(): Promise<ComparisonItem[]> {
  const res = await fetch(`${API_BASE}/api/compare`, { method: "POST" });
  if (!res.ok) throw new Error("Controller comparison failed");
  const data = await res.json();
  return data.comparison;
}

export async function fetchSavedRuns(): Promise<SavedRunItem[]> {
  const res = await fetch(`${API_BASE}/api/runs`);
  if (!res.ok) throw new Error("Failed to load saved runs");
  const data = await res.json();
  return data.runs;
}

export async function postSaveRun(name: string): Promise<SavedRunItem> {
  const res = await fetch(`${API_BASE}/api/runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  if (!res.ok) throw new Error("Failed to save run");
  const data = await res.json();
  return data.run;
}

export async function deleteSavedRun(runId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/runs/${encodeURIComponent(runId)}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete run");
}

export function openWsStream(onMessage: (snap: SimSnapshot) => void): WebSocket {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${window.location.host}/ws/sim`);
  ws.onmessage = (ev) => {
    try {
      onMessage(JSON.parse(ev.data));
    } catch {
      // ignore malformed frames
    }
  };
  return ws;
}
