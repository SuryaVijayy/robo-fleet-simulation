import json
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[2] / "benchmarks" / "release"


@pytest.mark.parametrize(
    "name,n,arms", [("pilot", 4, 8), ("shift", 5, 4), ("dock_probe", 4, 2)]
)
def test_release_evidence(name, n, arms):
    data = json.loads((DATA / f"{name}.json").read_text())
    assert len(data["groups"]) == arms
    assert len({(r["seed"], r["case"]) for r in data["runs"]}) == n * arms
    for group in data["groups"]:
        assert group["completed"] == n and not group["failed"]
        if group["case"] != "regional":
            assert group["same_orders"]
    for row in data["runs"]:
        m = row["metrics"]
        warm, end, final = row["series"][0], *row["series"][-2:]
        assert end["t"] - warm["t"] == (600 if name == "pilot" else 28800)
        assert end["released"] == final["released"]
        assert end["backlog"] - warm["backlog"] == m["arrivals"] - m["departures"]
        assert m["collisions"] == 0
        assert 0 <= m["on_time"] <= m["completion"] <= 1
        assert m["peak_loaded"] <= row["config"]["active"]


def test_economic_exposure():
    from warehouse.decision.economics import Prices, breakeven
    from warehouse.decision.problem import Problem

    p = Problem(
        variables={"fleet": [3]},
        sources={"base.rate": {"kind": "user", "reference": "local observation"}},
    )
    with pytest.raises(ValueError):
        Problem(
            variables={"fleet": [3]},
            sources={"base.rate": {"kind": "external", "reference": " "}},
        )
    rates = Prices(
        robot=100,
        charger=20,
        service_slot=0,
        lane=0,
        useful_hours=10,
        infrastructure_hours=5,
        downtime_robot_h=10,
        labor_h=20,
    )
    totals, parts = rates.evaluate(
        p.baseline(), {"energy_wh": 0, "ticks": 100, "total_done": 1, "downtime_s": 50}
    )
    assert totals["capex"] == 1640 and totals["capital_h"] == 168
    assert parts["downtime"] == 5 and parts["labor"] == 20
    assert totals["cost_h"] == pytest.approx(totals["opex_h"] + 168)
    a = {"capex": 100, "orders_h": 10, "cost_h": 10, "opex_h": 8}
    b = {"capex": 200, "orders_h": 15, "cost_h": 15, "opex_h": 10}
    assert breakeven(a, b, 2)["payback_hours"] == 12.5
    assert breakeven(a, b, 2)["unit_threshold"] == 1
    assert breakeven(a, a, 2)["unit_threshold"] is None
    assert breakeven(a, b, 0)["payback_hours"] is None


def test_import():
    from warehouse.decision.problem import Import

    obj = Import(
        problem={"variables": {"fleet": [3]}},
        source={"kind": "user", "reference": "test"},
        base={"rate": 5},
        prices={"labor_h": 10},
    )
    p = obj.apply()
    assert (
        p.sources["base.rate"].kind == "user"
        and p.base.rate == 5
        and p.prices.labor_h == 10
    )
    obj.base["unknown"] = 8
    with pytest.raises(ValueError):
        obj.apply()


def test_demo_handoff():
    from fastapi.testclient import TestClient

    from warehouse.api import app

    c = TestClient(app)
    assert c.get("/api/release/other").status_code == 422
    assert len(c.get("/api/release/shift").json()["runs"]) == 20
    layout = c.post("/api/release/design", json={"fleet": 4, "active": 2}).json()
    assert c.post("/api/physical/validate", json=layout).status_code == 200
    assert (
        c.post("/api/release/design", json={"fleet": 1, "active": 2}).status_code == 422
    )


def test_limits():
    from fastapi.testclient import TestClient

    from warehouse.api import app

    c = TestClient(app)
    assert c.post("/api/simulate", content=b"x" * 2100000).status_code == 413
    assert c.post("/api/simulate", content="{}").status_code == 415
    assert (
        c.post("/api/release/design", json={"fleet": 500}).json()["code"]
        == "invalid_input"
    )
    assert (
        c.post(
            "/api/experiments", json={"mode": "full", "seeds": list(range(33))}
        ).status_code
        == 422
    )
    assert (
        c.post(
            "/api/decision", json={"variables": {"fleet": [3]}, "budget": 500}
        ).status_code
        == 422
    )


def test_timeout_checkpoint_and_retry(monkeypatch, tmp_path):
    from warehouse.lab import runner

    batch = runner.Batch(cases={"test": {"warm": 0, "observe": 1, "drain": 0}})
    monkeypatch.setattr(runner, "TRIAL_SECONDS", 0)
    assert runner.execute(batch, tmp_path)[0]["error"] == "Worker timeout"
    monkeypatch.setattr(runner, "TRIAL_SECONDS", 300)
    assert "metrics" in runner.execute(batch, tmp_path, retry=True)[0]
