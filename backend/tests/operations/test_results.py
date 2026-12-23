import asyncio
import httpx
import json
import pytest
from warehouse.api import app
from warehouse.operations.results import run, estimate, Batch, batch, save
from .test_inputs import base


def test_metrics():
    s = base(
        robots=[
            dict(
                id="r",
                cell=[0, 0],
                profile=dict(variability=0, mtbf_s=0, move_wh_s=1, idle_wh_s=0.5),
            )
        ],
        ticks=4,
        orders=[dict(id="a", pickup=[0, 0], delivery=[2, 0], load=1, unload=1)],
    )
    data = run(s)
    m = data["metrics"]
    assert m["utilization"] == 1 and m["availability"] == 1
    assert m["mean_s"] == m["median_s"] == m["p95_s"] == 4
    assert m["wh_per_order"] == 3 and m["distance_m"] == 2
    assert m["orders_per_hour"] == 900 and m["outstanding"] == 0
    assert data["frames"][0]["metrics"]["completed"] == 0


def test_stats_and_replay(tmp_path):
    s = base(ticks=10)
    assert estimate([1, 2, 3])["sd"] == 1
    assert estimate([1, 2, 3])["high95"] == pytest.approx(4.4843, abs=0.001)
    assert estimate([None, 4])["low95"] is None
    b = Batch(
        scenarios={"a": s, "b": s.model_copy(update={"policy": "batch"})}, seeds=[1, 2]
    )
    data = batch(b)
    assert (
        len(data["runs"]) == 4
        and data["runs"][0]["generated"] == data["runs"][2]["generated"]
    )
    save(data, tmp_path)
    assert json.loads((tmp_path / "results.json").read_text())["version"] == "3.0"
    assert (tmp_path / "runs.csv").exists()
    with pytest.raises(ValueError):
        batch(Batch(scenarios={"a": s}, seeds=[1, 1]))


def test_http():
    async def send():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            body = base(ticks=4).model_dump(mode="json")
            response = await client.post("/api/operations/simulate", json=body)
            assert response.json()["metrics"] == run(base(ticks=4))["metrics"]
            response = await client.post(
                "/api/operations/batch", json=dict(scenarios={"a": body}, seeds=[7, 8])
            )
            assert len(response.json()["runs"]) == 2

    asyncio.run(send())


def test_instant_service_and_downtime():
    s = base(
        ticks=5,
        robots=[
            dict(
                id="A",
                cell=(0, 0),
                failures=[2],
                profile=dict(mttr_s=2, repair="fixed"),
            )
        ],
        orders=[
            dict(id="x", pickup=[0, 0], delivery=[0, 0], release=1, load=0, unload=0)
        ],
    )
    data = run(s)
    assert data["frames"][0]["metrics"]["completed"] == 0
    assert data["frames"][1]["metrics"]["completed"] == 1
    assert data["metrics"]["downtime_s"] == 2 and data["metrics"]["availability"] == 0.6
