import json
from pathlib import Path

from warehouse.physical.coordination import Progress, cycles
from warehouse.physical.engine import Engine
from warehouse.physical.geometry import Floor
from warehouse.physical.layout import Layout
from warehouse.physical.results import run
from warehouse.physical.traffic import Traffic

from .test_layout import layout
from .test_traffic import unit

FIXTURE = (
    Path(__file__).resolve().parents[3]
    / "benchmarks"
    / "coordination"
    / "open_cluster.json"
)


def test_cluster_recovers_and_replays():
    s = Layout.model_validate_json(FIXTURE.read_text())
    result = run(s, check_clearance=True, diagnostics=True)
    metrics = result["metrics"]
    assert metrics["completed"] == 3
    assert metrics["recovery_attempt"] == metrics["recovery_success"] == 2
    assert metrics["replans"] < 10
    assert not metrics["collisions"]
    assert all(f["minimum_clearance_m"] > 0 for f in result["frames"])
    assert any(e["event"] == "created" for e in result["diagnostics"])
    assert any(
        e["event"] == "coordination" and e["dependencies"] == ["C"]
        for e in result["diagnostics"]
    )
    assert any(e["event"] == "expired" for e in result["diagnostics"])
    again = run(s, check_clearance=True, diagnostics=True)
    for r in (result, again):
        r.pop("wall_ms")
        r.pop("planning_ms")
    assert json.dumps(result) == json.dumps(again)


def test_cycles_use_all_edges_and_progress_exposes_oscillation():
    from collections import deque

    graph = {"A": {"B", "C"}, "B": {"A"}, "C": {"D"}, "D": {"C"}, "P": {"D"}}
    assert cycles(graph) == [("A", "B"), ("C", "D")]
    p = Progress((10, 1), 5, 0, deque(maxlen=8))
    for i in range(9):
        p.visit((5, 1 + i % 2), i)
    assert p.repeated and p.since == 0
    p.visit((6, 1), 10)
    assert not p.repeated and p.since == 10


def test_wait_for_expiration_during_long_crossing():
    s = layout(
        ticks=14,
        width=10,
        height=10,
        robots=[
            unit("A", 5, 2, width=0.55, speed_m_s=0.3),
            unit("B", 4, 3, width=0.55, speed_m_s=1),
        ],
        orders=[
            {"id": "A", "pickup": [5, 2], "delivery": [5, 6], "load": 0, "unload": 0},
            {"id": "B", "pickup": [4, 3], "delivery": [8, 3], "load": 0, "unload": 0},
        ],
    )
    r = run(s, diagnostics=True, check_clearance=True)
    assert any(
        x["event"] == "intent" and any(c["expires"] is not None for c in x["conflicts"])
        for x in r["diagnostics"]
    )
    assert r["metrics"]["deadlocks"] == 0
    assert r["metrics"]["recovery_attempt"] == 0
    assert any(e["kind"] == "delivered" and e["task"] == "B" for e in r["events"])


def test_impossible_opposing_corridor_stays_safe_and_bounded():
    s = layout(
        width=9,
        height=1.0,
        ticks=70,
        robots=[unit("A", 2, 0.5, width=0.6), unit("B", 6, 0.5, width=0.6)],
        chargers=[{"cells": [[1, 0.5]]}],
        orders=[
            {
                "id": "A",
                "pickup": [2, 0.5],
                "delivery": [7, 0.5],
                "load": 0,
                "unload": 0,
            },
            {
                "id": "B",
                "pickup": [6, 0.5],
                "delivery": [2, 0.5],
                "load": 0,
                "unload": 0,
            },
        ],
    )
    result = run(s, check_clearance=True)
    assert not result["metrics"]["collisions"]
    assert result["metrics"]["deadlocks"] >= 1
    assert result["metrics"]["recovery_attempt"] <= 6
    assert any(e["kind"] == "recovery_no_escape" for e in result["events"])


def test_idle_robot_blocks_middle_of_corridor():
    s = layout(
        ticks=30,
        robots=[unit("A", 1.25, 3), unit("B", 4, 3)],
        orders=[
            {"id": "X", "pickup": [1.25, 3], "delivery": [8, 3], "load": 0, "unload": 0}
        ],
    )
    e = Engine(s, check_clearance=True).run()
    assert e.delivered == {"X": e.delivered["X"]}
    assert any(
        evt["kind"] == "recovery_committed" and evt["robot"] == "B" for evt in e.events
    )
    assert all(f["collisions"] == 0 for f in e.frames)


def test_failure_releases_trajectory_but_keeps_real_stopped_body():
    s = layout(robots=[unit("A", 2, 4), unit("B", 5, 2)])
    t = Traffic(Floor(s), s.robots)
    t.journal = []
    assert t.reserve("A", (7, 4), 0, 1)
    assert not t.reserve("B", (5, 6), 0, 1)
    assert t.last_conflicts[0]["expires"] == 5
    t.advance("A", 1)
    t.cancel("A", 1)
    assert t.positions["A"] == (3, 4)
    assert t.reserve("B", (5, 6), 1, 1)
    assert not t.reserve("A", (5, 4), 1, 1)
    t.advance("B", 5)
    assert t.reserve("A", (5, 4), 5, 1)
    assert [e["event"] for e in t.journal].count("invalidated") == 1
    assert [e["event"] for e in t.journal].count("expired") == 1


def test_broad_phase_never_drops_intersections_after_updates():
    from random import Random

    from shapely.geometry import box

    from warehouse.physical.spatial import Spatial

    rng = Random(7)
    index = Spatial(pitch=1.3)
    regions = {}
    for tick in range(110):
        rid = str(tick % 25)
        x, y = rng.uniform(-4, 6), rng.uniform(-4, 6)
        region = box(x, y, x + rng.uniform(0.01, 15), y + rng.uniform(0.01, 15))
        regions[rid] = region
        index.update(rid, region.bounds)
        for a, query in regions.items():
            exhaustive = {i for i, p in regions.items() if query.intersects(p)}
            assert exhaustive.issubset(index.query(query.bounds)), a


def test_reservation_hands_off_when_move_completes_inside_tick():
    s = layout(robots=[unit("A", 2, 4), unit("B", 5, 2)])
    t = Traffic(Floor(s), s.robots)
    assert t.reserve("A", (7, 4), 0, 10)
    assert not t.reserve("B", (5, 6), 0, 8)
    t.advance("A", 0.5)
    assert t.reserve("B", (5, 6), 0.5, 8)
    assert not t.reserve("A", (5, 4), 0.5, 10)
