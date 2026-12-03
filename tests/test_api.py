"""Automated tests for the Starlette REST API endpoints (zero extra test dependencies)."""

from __future__ import annotations

import asyncio
import json

from starlette.requests import Request

from src.api.server import (
    compare,
    configure,
    control,
    delete_saved_run,
    export_csv,
    get_scenarios,
    get_state,
    health,
    intervene,
    list_saved_runs,
    save_run,
)


def _make_request(payload: dict) -> Request:
    body = json.dumps(payload).encode("utf-8")

    async def receive() -> dict:
        return {"type": "http.request", "body": body, "more_body": False}

    scope = {"type": "http", "method": "POST", "path": "/", "headers": []}
    return Request(scope, receive)


def test_api_health_and_scenarios() -> None:
    res = asyncio.run(health(_make_request({})))
    assert res.status_code == 200
    assert json.loads(res.body)["status"] == "ok"

    scens = asyncio.run(get_scenarios(_make_request({})))
    assert scens.status_code == 200
    assert len(json.loads(scens.body)["scenarios"]) == 9


def test_api_configure_step_intervene_and_compare() -> None:
    cfg_res = asyncio.run(
        configure(
            _make_request(
                {"scenario_name": "normal", "duration_hours": 12, "dt_minutes": 60, "controller_mode": "optimizer"}
            )
        )
    )
    assert cfg_res.status_code == 200
    assert json.loads(cfg_res.body)["total_steps"] == 12

    step_res = asyncio.run(control(_make_request({"action": "step"})))
    assert step_res.status_code == 200
    assert json.loads(step_res.body)["state"]["step_index"] == 1

    int_res = asyncio.run(intervene(_make_request({"kind": "gas_ratio", "ratio": 0.0, "duration_hours": 2.0})))
    assert int_res.status_code == 200
    assert len(json.loads(int_res.body)["event_log"]) >= 1

    step2 = asyncio.run(control(_make_request({"action": "step"})))
    assert step2.status_code == 200
    assert json.loads(step2.body)["latest_record"]["mode"] == "Dual-Fuel (Diesel + LPG)"

    state_res = asyncio.run(get_state(_make_request({})))
    assert state_res.status_code == 200

    cmp_res = asyncio.run(compare(_make_request({})))
    assert cmp_res.status_code == 200
    assert len(json.loads(cmp_res.body)["comparison"]) == 4

    csv_res = asyncio.run(export_csv(_make_request({})))
    assert csv_res.status_code == 200
    assert "demand_kw" in csv_res.body.decode("utf-8")


def test_api_saved_runs_persistence() -> None:
    asyncio.run(configure(_make_request({"scenario_name": "normal", "duration_hours": 4, "dt_minutes": 60})))
    asyncio.run(control(_make_request({"action": "run_all"})))

    save_res = asyncio.run(save_run(_make_request({"name": "Test Persistence Run"})))
    assert save_res.status_code == 201
    run_id = json.loads(save_res.body)["run"]["run_id"]

    list_res = asyncio.run(list_saved_runs(_make_request({})))
    assert list_res.status_code == 200
    ids = [r["run_id"] for r in json.loads(list_res.body)["runs"]]
    assert run_id in ids

    # Clean up test run file
    del_req = Request({"type": "http", "method": "DELETE", "path": f"/api/runs/{run_id}", "path_params": {"run_id": run_id}, "headers": []})
    del_res = asyncio.run(delete_saved_run(del_req))
    assert del_res.status_code == 200
