"""
Starlette REST & WebSocket API for the Industrial Gas-to-Electricity Digital Twin.

Preserves `SimulationEngine` and `src/optimizer.py` as the sole source of truth.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket, WebSocketDisconnect

from src.optimizer import load_specs
from src.simulator.engine import (
    BaselineController,
    DieselBaselineController,
    OptimizerController,
    SimulationEngine,
)
from src.simulator.milp_controller import MILPOptimizerController
from src.simulator.scenario_manager import get_predefined_scenario, list_predefined_scenarios
from src.simulator.simulation_config import SimulationConfig
from src.simulator.state import SimulationStatus

SCENARIO_CATEGORIES: dict[str, dict[str, str]] = {
    "normal": {"category": "Normal Operation", "recommended_controller": "optimizer"},
    "high_demand": {"category": "Demand Spike", "recommended_controller": "milp"},
    "gas_shortage": {"category": "Gas Shortage", "recommended_controller": "optimizer"},
    "sudden_gas_disruption": {"category": "Sudden Gas Outage", "recommended_controller": "optimizer"},
    "prolonged_gas_disruption": {"category": "Fuel Constraints", "recommended_controller": "milp"},
    "partial_gas_recovery": {"category": "Recovery", "recommended_controller": "optimizer"},
    "simultaneous_disruptions": {"category": "Stress Testing", "recommended_controller": "milp"},
    "low_demand": {"category": "Normal Operation", "recommended_controller": "optimizer"},
    "unpredictable_gas": {"category": "Gas Shortage", "recommended_controller": "optimizer"},
}


class SimulationSessionManager:
    """Holds the active SimulationEngine, tick speed, and connected WebSocket clients."""

    def __init__(self) -> None:
        self.base_specs = load_specs()
        cfg = get_predefined_scenario("normal").apply_to_config(SimulationConfig())
        self.engine = SimulationEngine(config=cfg, specs=self.base_specs)
        self.speed_sec: float = 0.5
        self.clients: set[WebSocket] = set()
        self._ticker_task: asyncio.Task[Any] | None = None
        self.started_at: str | None = None
        self.completed_at: str | None = None
        self.runs_dir = Path(__file__).resolve().parent.parent.parent / "runs"

    def _update_timestamps(self) -> None:
        if self.engine.state.step_index > 0 and self.started_at is None:
            self.started_at = datetime.now(timezone.utc).isoformat()
        if self.engine.status == SimulationStatus.COMPLETED and self.completed_at is None:
            self.completed_at = datetime.now(timezone.utc).isoformat()

    def snapshot(self) -> dict[str, Any]:
        self._update_timestamps()
        latest = self.engine.history[-1].to_dict() if self.engine.history else None
        return {
            "status": self.engine.status,
            "speed_sec": self.speed_sec,
            "total_steps": self.engine.config.total_steps,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "state": self.engine.state.to_dict(),
            "latest_record": latest,
            "metrics": self.engine.get_metrics(),
            "config": self.engine.config.to_dict(),
            "specs": self.engine.effective_specs,
            "event_log": list(reversed(self.engine.event_log[-100:])),
            "history": [r.to_dict() for r in self.engine.history],
        }

    async def broadcast(self) -> None:
        if not self.clients:
            return
        payload = json.dumps(self.snapshot())
        dead: list[WebSocket] = []
        for ws in list(self.clients):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    def ensure_ticker(self) -> None:
        if self._ticker_task is None or self._ticker_task.done():
            self._ticker_task = asyncio.create_task(self._run_loop())

    async def _run_loop(self) -> None:
        while self.engine.status == SimulationStatus.RUNNING:
            self.engine.step()
            await self.broadcast()
            if self.engine.status != SimulationStatus.RUNNING:
                break
            await asyncio.sleep(max(0.1, self.speed_sec))


manager = SimulationSessionManager()


async def health(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


async def get_state(_request: Request) -> JSONResponse:
    return JSONResponse(manager.snapshot())


async def get_scenarios(_request: Request) -> JSONResponse:
    items = []
    for s in list_predefined_scenarios():
        meta = SCENARIO_CATEGORIES.get(s.key, {"category": "Custom", "recommended_controller": "optimizer"})
        items.append(
            {
                "key": s.key,
                "title": s.title,
                "description": s.description,
                "category": meta["category"],
                "recommended_controller": meta["recommended_controller"],
                "config_overrides": s.config_overrides,
                "events": [ev.to_dict() for ev in s.events],
            }
        )
    return JSONResponse({"scenarios": items})


async def configure(request: Request) -> JSONResponse:
    body = await request.json()
    scenario_key = body.get("scenario_name", manager.engine.config.scenario_name)
    base_dict = manager.engine.config.to_dict()
    for k, v in body.items():
        if k in base_dict:
            base_dict[k] = v

    # Preserve scenario overrides if scenario_name changed or requested
    if body.get("apply_scenario", True) and scenario_key in SCENARIO_CATEGORIES:
        scen = get_predefined_scenario(scenario_key)
        cfg = scen.apply_to_config(SimulationConfig.from_dict(base_dict))
        # Re-apply explicit user overrides on top of scenario defaults
        for k in (
            "duration_hours",
            "dt_minutes",
            "seed",
            "controller_mode",
            "gas_hysteresis_enabled",
            "gas_cutoff_m3_hr",
            "gas_resume_m3_hr",
            "diesel_initial_inventory_l",
            "lpg_initial_inventory_kg",
            "switching_cost_bdt",
            "min_mode_hold_steps",
            "lookahead_horizon_steps",
            "diesel_price_bdt",
            "ng_price_bdt",
            "lpg_price_bdt",
            "max_gas_ratio_override",
        ):
            if k in body:
                setattr(cfg, k, body[k])
        cfg.validate()
    else:
        cfg = SimulationConfig.from_dict(base_dict)

    manager.engine = SimulationEngine(config=cfg, specs=manager.base_specs)
    manager.started_at = None
    manager.completed_at = None
    await manager.broadcast()
    return JSONResponse(manager.snapshot())


async def control(request: Request) -> JSONResponse:
    body = await request.json()
    action = body.get("action")
    if action == "start":
        if manager.started_at is None:
            manager.started_at = datetime.now(timezone.utc).isoformat()
        manager.engine.start()
        manager.ensure_ticker()
    elif action == "pause":
        manager.engine.pause()
    elif action == "resume":
        manager.engine.resume()
        manager.ensure_ticker()
    elif action == "step":
        if manager.started_at is None:
            manager.started_at = datetime.now(timezone.utc).isoformat()
        if manager.engine.status == SimulationStatus.PAUSED:
            manager.engine.resume()
        manager.engine.step()
        if manager.engine.status == SimulationStatus.RUNNING:
            manager.engine.pause()
    elif action == "run_all":
        if manager.started_at is None:
            manager.started_at = datetime.now(timezone.utc).isoformat()
        manager.engine.run()
        manager.completed_at = datetime.now(timezone.utc).isoformat()
    elif action == "reset":
        manager.engine.reset()
        manager.started_at = None
        manager.completed_at = None
    elif action == "set_speed":
        manager.speed_sec = float(body.get("speed_sec", 0.5))
    else:
        return JSONResponse({"error": f"Unknown action: {action}"}, status_code=400)

    await manager.broadcast()
    return JSONResponse(manager.snapshot())


async def intervene(request: Request) -> JSONResponse:
    body = await request.json()
    kind = body.get("kind")
    eng = manager.engine

    try:
        if kind == "demand_delta":
            eng.intervene_demand_delta(float(body["delta_kw"]))
        elif kind == "demand_set":
            eng.intervene_demand_set(float(body["demand_kw"]))
        elif kind == "demand_spike":
            eng.intervene_demand_spike(float(body.get("spike_kw", 440.0)), float(body.get("duration_hours", 2.0)))
        elif kind == "shutdown":
            eng.intervene_shutdown(float(body.get("duration_hours", 2.0)))
        elif kind == "clear_demand":
            eng.intervene_clear_demand()
        elif kind == "gas_ratio":
            dur = body.get("duration_hours")
            eng.intervene_gas_ratio(float(body["ratio"]), None if dur is None else float(dur))
        elif kind == "gas_restore":
            eng.intervene_gas_restore()
        elif kind == "diesel_available":
            eng.intervene_diesel_available(bool(body["available"]))
        elif kind == "lpg_available":
            eng.intervene_lpg_available(bool(body["available"]))
        else:
            return JSONResponse({"error": f"Unknown intervention: {kind}"}, status_code=400)
    except (KeyError, ValueError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    await manager.broadcast()
    return JSONResponse(manager.snapshot())


async def compare(_request: Request) -> JSONResponse:
    cfg = manager.engine.config
    specs = manager.base_specs
    results = []
    for key, label, desc, ctrl in [
        ("A", "Diesel Baseline (Mode A)", "Runs 100% Diesel regardless of gas or LPG availability.", DieselBaselineController()),
        ("B", "Gas + Diesel Baseline (Mode B)", "Uses Dual-Fuel NG when gas is usable; otherwise falls back to 100% Diesel.", BaselineController()),
        ("C", "Greedy Smart Optimizer (Mode C)", "Selects lowest-cost feasible & inventory-sustainable mode at each step.", OptimizerController()),
        ("MILP", "MILP Multi-Period Optimizer", "Optimizes across a lookahead horizon subject to tank, capacity, and switching constraints.", MILPOptimizerController(horizon_steps=cfg.lookahead_horizon_steps)),
    ]:
        m_cfg = SimulationConfig.from_dict(cfg.to_dict())
        m_cfg.controller_mode = {"A": "diesel_only", "B": "baseline", "C": "optimizer", "MILP": "milp"}[key]
        eng = SimulationEngine(config=m_cfg, specs=specs, controller=ctrl)
        df = eng.run()
        switches = sum(1 for e in eng.event_log if e.get("action") == "Mode Switched")
        m = eng.get_metrics()
        m["mode_switches"] = switches
        results.append(
            {
                "key": key,
                "label": label,
                "description": desc,
                "metrics": m,
                "history": df.to_dict(orient="records") if not df.empty else [],
            }
        )
    return JSONResponse({"comparison": results})


async def export_csv(_request: Request) -> PlainTextResponse:
    df = manager.engine.to_dataframe()
    csv_text = df.to_csv(index=False) if not df.empty else ""
    return PlainTextResponse(
        csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="sim_{manager.engine.config.scenario_name}.csv"'},
    )


async def ws_sim(websocket: WebSocket) -> None:
    await websocket.accept()
    manager.clients.add(websocket)
    try:
        await websocket.send_text(json.dumps(manager.snapshot()))
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.clients.discard(websocket)
    except Exception:
        manager.clients.discard(websocket)


async def list_saved_runs(_request: Request) -> JSONResponse:
    manager.runs_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for path in sorted(manager.runs_dir.glob("*.json"), reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            items.append(
                {
                    "run_id": data["run_id"],
                    "name": data["name"],
                    "scenario_name": data["config"]["scenario_name"],
                    "controller_mode": data["config"]["controller_mode"],
                    "started_at": data.get("started_at"),
                    "completed_at": data.get("completed_at"),
                    "saved_at": data.get("saved_at"),
                    "metrics": data["metrics"],
                    "config": data["config"],
                    "history": data.get("history", []),
                }
            )
        except Exception:
            continue
    return JSONResponse({"runs": items})


async def save_run(request: Request) -> JSONResponse:
    body = await request.json()
    raw_name = str(body.get("name", "")).strip() or f"{manager.engine.config.scenario_name}_{manager.engine.config.controller_mode}"
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", raw_name).strip("_") or "run"
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{ts}_{safe_slug}"

    manager.runs_dir.mkdir(parents=True, exist_ok=True)
    snap = manager.snapshot()
    payload = {
        "run_id": run_id,
        "name": raw_name,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "started_at": snap["started_at"],
        "completed_at": snap["completed_at"],
        "config": snap["config"],
        "metrics": snap["metrics"],
        "history": snap["history"],
        "event_log": snap["event_log"],
    }
    target = manager.runs_dir / f"{run_id}.json"
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return JSONResponse({"run": payload}, status_code=201)


async def delete_saved_run(request: Request) -> JSONResponse:
    run_id = request.path_params["run_id"]
    target = manager.runs_dir / f"{run_id}.json"
    if target.exists():
        target.unlink()
    return JSONResponse({"deleted": run_id})


routes: list[Any] = [
    Route("/api/health", health, methods=["GET"]),
    Route("/api/state", get_state, methods=["GET"]),
    Route("/api/scenarios", get_scenarios, methods=["GET"]),
    Route("/api/configure", configure, methods=["POST"]),
    Route("/api/control", control, methods=["POST"]),
    Route("/api/intervene", intervene, methods=["POST"]),
    Route("/api/compare", compare, methods=["POST"]),
    Route("/api/runs", list_saved_runs, methods=["GET"]),
    Route("/api/runs", save_run, methods=["POST"]),
    Route("/api/runs/{run_id}", delete_saved_run, methods=["DELETE"]),
    Route("/api/export/csv", export_csv, methods=["GET"]),
    WebSocketRoute("/ws/sim", ws_sim),
]

FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    routes.append(Mount("/", app=StaticFiles(directory=str(FRONTEND_DIST), html=True), name="static"))

app = Starlette(
    routes=routes,
    middleware=[
        Middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_methods=["*"],
            allow_headers=["*"],
        )
    ],
)
