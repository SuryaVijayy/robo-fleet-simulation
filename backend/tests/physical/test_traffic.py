from math import isclose

from warehouse.physical.engine import Engine
from warehouse.physical.geometry import Floor
from warehouse.physical.results import run
from warehouse.physical.traffic import Traffic

from .test_layout import layout


def unit(rid, x, y, width=0.6, **settings):
    return {
        "id": rid,
        "cell": [x, y],
        "profile": {
            "footprint": "circle",
            "length_m": width,
            "width_m": width,
            "mtbf_s": 0,
            "mttr_s": 3,
            "repair": "fixed",
            "variability": 0,
            **settings,
        },
    }


def test_crossing_between_samples_and_side_by_side():
    s = layout(robots=[unit("A", 2, 4), unit("B", 5, 1)])
    t = Traffic(Floor(s), s.robots)
    assert t.reserve("A", (8, 4), 0, 10)
    assert not t.reserve("B", (5, 7), 0, 10)
    t.advance("A", 1)
    assert t.reserve("B", (5, 7), 1, 10)
    s = layout(
        robots=[unit("A", 2, 3.45), unit("B", 8, 4.55)],
        aisles=[{"start": [1, 4], "end": [9, 4], "width": 2}],
    )
    t = Traffic(Floor(s), s.robots)
    assert t.reserve("A", (8, 3.45), 0, 1)
    assert t.reserve("B", (2, 4.55), 0, 1)


def test_failure_holds_true_position_and_replay():
    u = unit("A", 1, 1, speed_m_s=0.4, move_wh_s=1)
    u["failures"] = [2]
    s = layout(
        robots=[u],
        chargers=[{"cells": [[1, 1]]}],
        ticks=24,
        orders=[
            {"id": "x", "pickup": [1, 1], "delivery": [5.2, 1], "load": 0, "unload": 0}
        ],
    )
    e = Engine(s, check_clearance=True).run()
    row = e.frames[1]["robots"][0]
    at_failure = e.frames[2]["robots"][0]
    assert isclose(row["distance_m"], 0.4)
    assert row["energy"] == 1
    assert at_failure["cell"] == row["end"] and at_failure["cell"] != (1, 1)
    assert at_failure["state"] == "failed"
    assert not any(f["collisions"] for f in e.frames)
    assert e.delivered
    a, b = run(s), run(s)
    for result in (a, b):
        result.pop("wall_ms")
        result.pop("planning_ms")
    assert a == b


def test_partial_seconds_energy():
    s = layout(
        robots=[unit("A", 1, 1, speed_m_s=2, move_wh_s=2)],
        chargers=[{"cells": [[1, 1]]}],
        ticks=3,
        orders=[
            {"id": "x", "pickup": [1, 1], "delivery": [1.5, 1], "load": 0, "unload": 0}
        ],
    )
    result = run(s)
    assert result["metrics"]["distance_m"] == 0.5
    assert result["frames"][0]["robots"][0]["due"] == 0.25
    assert result["frames"][0]["robots"][0]["energy"] == 0.5


def test_mixed_sizes_through_same_aisle():
    from warehouse.physical.geometry import Shape
    from warehouse.physical.planning import AnyAngle

    s = layout(aisles=[{"start": [2, 4], "end": [8, 4], "width": 0.85}])
    nav = AnyAngle(s)
    small = Shape("circle", 0.55, 0.55, 0.05, "small")
    large = Shape("circle", 1.0, 1.0, 0.05, "large")
    assert nav.plan((1, 4), (7, 4), small).points
    assert not nav.plan((1, 4), (7, 4), large).points


def test_turn_cannot_hit_parked_neighbor():
    u = unit("A", 3, 3)
    u["profile"].update(footprint="rectangle", width_m=0.45, length_m=2.0)
    v = unit("B", 3.85, 3.85, width=0.3)
    s = layout(robots=[u, v])
    t = Traffic(Floor(s), s.robots)
    assert not t.reserve("A", (3, 6), 0, 1)
    assert t.reserve("A", (6, 3), 0, 1)
