import asyncio
import json

import httpx

from warehouse.api import app
from warehouse.fleet.engine import Engine
from warehouse.fleet.export import replay, report, save
from warehouse.fleet.model import Order, Start
from warehouse.fleet.workload import generate


def post(data):
    async def request():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            return await client.post("/api/fleet/simulate", json=data)

    return asyncio.run(request())


def test_hand_checked_metrics_and_save(tmp_path):
    s = generate(
        7,
        2,
        robots=[Start("A", (0, 0)), Start("B", (0, 1))],
        orders=[Order("a", (1, 0), (2, 0)), Order("b", (0, 1), (6, 1))],
    )
    data = report(Engine(s).run())
    m = data["metrics"]
    assert m["throughput"] == 2 / 6 and m["mean"] == 4 and m["p95"] == 6
    assert m["distance"] == 8 and m["empty"] == 1 and m["loaded"] == 7
    assert m["wait"] == 0 and m["utilization"] == 8 / 12
    assert data["frames"][0]["metrics"]["throughput"] is None
    assert data["frames"][1]["metrics"]["mean"] is None
    save(data, tmp_path)
    doc = json.loads((tmp_path / "experiment.json").read_text())
    assert replay(doc) == data
    response = post(doc["inputs"]).json()
    assert response.pop("csv")["run"] == (tmp_path / "run.csv").read_bytes().decode()
    assert response == doc


def test_invalid_and_truncated():
    for bad in [
        {"size": 0},
        {"ticks": 1001},
        {"policy": "other"},
        {"robots": [{"id": "a", "cell": [0, 0]}] * 2},
        {"width": -1},
    ]:
        assert post(bad).status_code == 422
    response = post(
        {
            "ticks": 1,
            "orders": [{"id": "X", "pickup": [1, 1], "delivery": [3, 3], "release": 2}],
        }
    ).json()
    assert response["stop"] == "tick_limit" and response["metrics"]["unreleased"] == 1
    assert response["tasks"][0]["reason"] == "tick_limit"


def test_partial_failure_and_wait():
    s = generate(
        4,
        1,
        [(2, 0)],
        robots=[Start("a", (0, 0)), Start("b", (1, 0))],
        orders=[Order("x", (0, 0), (3, 0)), Order("y", (0, 0), (1, 0))],
    )
    data = report(Engine(s).run())
    assert data["stop"] == "stalled"
    assert data["metrics"]["failed"] == 1
    assert data["metrics"]["wait"] == data["elapsed"]
    assert data["metrics"]["p95"] is None


def test_large_roster_over_http():
    body = {"size": 100, "count": 2, "ticks": 2}
    response = post(body)
    assert response.status_code == 200
    data = response.json()
    assert len(data["frames"][0]["robots"]) == 100
    assert post(data["inputs"]).json() == data
    assert post({"size": 101}).status_code == 422
    assert post({"robots": data["inputs"]["robots"] * 2}).status_code == 422
    assert post({"size": 17, "width": 4, "height": 4}).status_code == 422
