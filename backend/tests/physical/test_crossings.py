from warehouse.physical.engine import Engine
from warehouse.physical.layout import Layout
from warehouse.physical.trajectory import leg


def crossing():
    return Layout(
        width=14,
        height=14,
        robots=[
            {
                "id": k,
                "cell": p,
                "profile": {"motion": "omni", "mtbf_s": 0, "variability": 0},
            }
            for k, p in zip("AB", [(2, 7), (7, 2)])
        ],
        chargers=[{"cells": [(1, 1)]}],
        intersections=[{"vertices": [(6, 6), (8, 6), (8, 8), (6, 8)]}],
        orders=[
            {"id": k, "pickup": p, "delivery": q, "load": 0}
            for k, p, q in [("x", (2, 7), (12, 7)), ("y", (7, 2), (7, 12))]
        ],
        ticks=60,
    )


def test_crossing_simultaneous_age_and_release():
    e = Engine(crossing(), True)
    e.step()
    assert e.crossings.denied == {"B"} and e.crossings.owners[0][0] == "A"
    e.t = 2
    assert e.planning_order()[0].id == "B"
    e.t = 1
    e.run()
    assert len(e.delivered) == 2 and not e.crossings.owners
    assert not any(f["collisions"] for f in e.frames)


def test_opposing_blocked_exit():
    s = crossing()
    s.robots[1].cell = (12, 7)
    e = Engine(s, True)
    for k, to in [("A", (7, 7)), ("A", (12, 7)), ("B", (2, 7))]:
        r = e.bots[k]
        assert not e.attempt(r, leg(r.p, r.cell, to, 0, 0), 1)
    assert not e.crossings.owners and not e.table.moves


def test_failure_does_not_unlock_physical_body():
    s = crossing()
    s.robots[0].failure_times_s = [6]
    s.robots[0].profile = s.robots[0].profile.model_copy(
        update={"repair": "fixed", "mttr_s": 15}
    )
    e = Engine(s, True).run()
    assert len(e.delivered) == 2 and not any(f["collisions"] for f in e.frames)
    assert any(
        f["robots"][0]["state"] == "failed"
        and f["robots"][1]["state"] == "intersection_wait"
        for f in e.frames
    )


def test_slow_traversal_lease_expires_without_erasing_sweep():
    s = crossing()
    s.ticks = 170
    s.policy = "fifo"
    s.robots[0].profile = s.robots[0].profile.model_copy(
        update={"speed_m_s": 0.1, "reverse_m_s": 0.1, "capacity_wh": 1000}
    )
    e = Engine(s, True)
    e.step()
    assert e.crossings.owners[0] == ("A", 60)
    while e.t < 61:
        e.step()
    assert not e.crossings.owners
    assert "A" in e.table.moves and "B" in e.crossings.denied
    e.run()
    assert len(e.delivered) == 2 and not any(f["collisions"] for f in e.frames)
