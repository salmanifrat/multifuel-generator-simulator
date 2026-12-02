import type { ComparisonItem, ScenarioItem, SimSnapshot } from "./types";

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
