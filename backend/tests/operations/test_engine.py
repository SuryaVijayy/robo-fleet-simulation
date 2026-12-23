import pytest

from warehouse.operations.engine import Engine
from warehouse.operations.model import Scenario


def run(robots, orders, **kw):
    s = Scenario.model_validate(
        {
            "width": 6,
            "height": 3,
            "ticks": 20,
            "robots": robots,
            "orders": orders,
            "chargers": [{"cells": [(0, 0)]}],
        }
        | kw
    )
    e = Engine(s).run()
    for f in e.frames:
        used = set()
        for row in f["robots"]:
            cells = {row["cell"], row["end"]}
            if row["move"]:
                cells.add(row["move"])
            assert not used & cells
            used.update(cells)
            assert row["after_wh"] >= 0
    return e


def bot(i, p, **kw):
    return {
        "id": i,
        "cell": p,
        "profile": dict(mtbf_s=0, mttr_s=3, repair="fixed", variability=0, **kw),
    }


def job(i, a, b):
    return {"id": i, "pickup": a, "delivery": b, "load": 1, "unload": 1}


def test_failure_reassign_and_obstacle():
    a = bot("A", (0, 0), speed_m_s=0.4)
    a["failures"] = [1]
    e = run([a, bot("B", (5, 0))], [job("X", (1, 0), (4, 0))])
    assert [x["robot"] for x in e.events if x["kind"] == "assigned"] == ["A", "B"]
    assert "reservation_cancelled" in [x["kind"] for x in e.events]
    assert all(
        f["robots"][0]["state"] == "failed" and f["robots"][0]["cell"] == (0, 0)
        for f in e.frames[1:4]
    )
    assert "X" in e.delivered


def test_loaded_repair():
    a = bot("A", (0, 0))
    a["failures"] = [2]
    e = run([a, bot("B", (5, 1))], [job("X", (0, 0), (4, 0))])
    assert [x["robot"] for x in e.events if x["kind"] == "assigned"] == ["A"]
    assert "cargo_retained" in [x["kind"] for x in e.events] and "X" in e.delivered


def test_energy_and_queues():
    a = bot("A", (0, 0), capacity_wh=5, move_wh_s=2)
    e = run([a], [job("far", (0, 0), (4, 0))])
    assert "far" in e.queue and not e.delivered
    a = bot("A", (0, 0), capacity_wh=10, charge_wh_s=2)
    b = bot("B", (1, 0), capacity_wh=10, charge_wh_s=2)
    a["initial_soc"] = b["initial_soc"] = 0.2
    e = run([a, b], [], chargers=[{"cells": [(0, 0), (1, 0)], "capacity": 1}])
    assert (
        e.frames[0]["charging_queue"] == 1 and e.frames[0]["robots"][0]["after_wh"] == 4
    )
    assert all(
        sum(r["state"] == "charging" for r in f["robots"]) <= 1 for f in e.frames
    )
    assert len([x for x in e.events if x["kind"] == "charged"]) == 2


def test_cross_and_service():
    a = bot("A", (0, 1), speed_m_s=0.5)
    b = bot("B", (2, 0))
    e = run(
        [a, b],
        [job("X", (0, 1), (5, 1)), job("Y", (2, 0), (2, 2))],
        services=[{"cells": [(0, 1), (2, 0)]}],
    )
    assert e.frames[0]["robots"][1]["state"] == "service_queue"
    assert len(e.delivered) == 2
    assert e.frames == Engine(e.s).run().frames


def test_priority_and_closure():
    e = run(
        [bot("A", (0, 0))],
        [job("L", (0, 0), (1, 0)), dict(job("H", (0, 0), (2, 0)), priority=1)],
        closures=[{"cell": (1, 0), "start": 0, "end": 4}],
    )
    assert e.frames[0]["robots"][0]["task"] == "H"
    assert all(f["robots"][0]["end"] != (1, 0) for f in e.frames[:4])


def test_policies_and_cargo():
    a = bot("A", (0, 0), payload_kg=2)
    a["initial_soc"] = 0.5
    j = job("large", (0, 0), (1, 0))
    e = run([a], [j], ticks=2, charging="opportunity")
    assert e.frames[0]["robots"][0]["state"] == "charging" and "large" in e.queue
    assert run([a], [j], ticks=2).frames[0]["robots"][0]["state"] == "idle"
    for policy in ["fifo", "nearest", "batch"]:
        e = run([a, bot("B", (2, 0))], [j], policy=policy)
        assert e.delivered and e.frames[0]["robots"][1]["task"] == "large"


def test_variable_duration_and_failed_occupancy():
    a = bot("slow", (0, 0), speed_m_s=0.25)
    b = bot("fast", (1, 0))
    b["failures"] = [0]
    e = run([a, b], [job("a", (0, 0), (2, 0))], height=1, width=3, ticks=3)
    assert all(f["robots"][1]["state"] == "failed" for f in e.frames)
    assert all(
        f["robots"][0]["cell"] == (0, 0) and not f["robots"][0]["move"]
        for f in e.frames
    )
    slow = run([a], [job("a", (0, 0), (1, 0))], ticks=6)
    assert slow.delivered["a"] == 6
    assert slow.frames[4]["robots"][0]["energy"] == pytest.approx(1.8)


def test_job_reserve_and_directed_return():
    a = bot("A", (0, 0), capacity_wh=4, move_wh_s=1)
    route = job("a", (0, 0), (2, 0))
    # Four moves plus service exceed this pack.
    assert not run([a], [route]).delivered
    a["profile"]["capacity_wh"] = 10
    e = run([a], [route], height=1, one_way=[((0, 0), (1, 0))])
    assert not e.delivered
