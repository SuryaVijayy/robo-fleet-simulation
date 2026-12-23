from warehouse.physical.capacity import analyze
from warehouse.physical.engine import Engine
from warehouse.physical.results import run

from .test_layout import layout


def one(**changes):
    return layout(
        **(
            {
                "ticks": 20,
                "robots": [
                    {
                        "id": "A",
                        "cell": [2, 2],
                        "profile": {"motion": "omni", "mtbf_s": 0, "variability": 0},
                    }
                ],
                "services": [{"cells": [[2, 2]]}],
                "orders": [
                    {
                        "id": "X",
                        "pickup": [2, 2],
                        "delivery": [2, 2],
                        "load": 2,
                        "unload": 3,
                        "release": 2,
                    }
                ],
            }
            | changes
        )
    )


def test_observation_drain_and_conservation():
    e = Engine(one()).run()
    report = analyze(e, 1, 5)
    m = report["summary"]
    assert (
        m["backlog_start"] == 0 and m["backlog_stop"] == 1 and m["backlog_final"] == 0
    )
    assert m["clear_s"] == 2 and m["completion"] == 1 and m["mean_s"] == 5
    assert report["stations"][0]["service_s"] == 3
    assert report["stations"][0]["utilization"] == 0.75
    assert all(r["released"] - r["done"] == r["backlog"] for r in report["series"])
    assert analyze(e, 7, 12)["summary"]["completion"] is None


def test_censored_and_zero_duration():
    e = Engine(one(ticks=4)).run()
    m = analyze(e, 0, 3)["summary"]
    assert m["clear_s"] is None and m["p95_s"] is None and m["completion"] == 0
    r = run(
        one(
            orders=[
                {
                    "id": "X",
                    "pickup": [2, 2],
                    "delivery": [2, 2],
                    "load": 0,
                    "unload": 0,
                }
            ]
        )
    )
    station = r["capacity"]["stations"][0]
    assert station["arrivals"] == station["visits"] == 2 and station["service_s"] == 0


def pair(**kwargs):
    return one(
        **(
            {
                "ticks": 45,
                "robots": [
                    {
                        "id": k,
                        "cell": [2, y],
                        "profile": {
                            "motion": "differential",
                            "mtbf_s": 0,
                            "variability": 0,
                        },
                    }
                    for k, y in zip("AB", (2, 6))
                ],
                "access": {"admission": "scheduled"},
                "services": [{"cells": [[2, 2], [2, 6]], "capacity": 1}],
                "orders": [
                    {
                        "id": k,
                        "pickup": [2, y],
                        "delivery": [8, y],
                        "load": 10,
                        "unload": 1,
                    }
                    for k, y in zip("AB", (2, 6))
                ],
            }
            | kwargs
        )
    )


def test_schedule_respects_resource_capacity_and_waits():
    for capacity in (1, 2):
        s = pair()
        s.services[0].capacity = capacity
        r = run(s, check_clearance=True)
        station = r["capacity"]["stations"][0]
        assert r["metrics"]["completed"] == 2 and r["metrics"]["collisions"] == 0
        assert station["service_s"] == 20
        assert station["peak_queue"] == 2 - capacity
        assert not r["metrics"]["recovery_attempt"] and not r["metrics"]["starvation"]
        assert r["frames"][1]["robots"][1]["state"] == (
            "access_wait" if capacity == 1 else "loading"
        )


def test_designated_stage_and_parking_keep_motion_constraints():
    from math import sin

    s = pair(
        access={
            "admission": "scheduled",
            "staging": "designated",
            "waiting_positions": [[4, 6]],
            "parking": "designated",
            "parking_positions": [[8, 3.3], [8, 4.7]],
        }
    )
    e = Engine(s, check_clearance=True).run()
    assert len(e.delivered) == 2
    assert any(
        r["state"] == "staged" and r["cell"] == (4, 6)
        for f in e.frames
        for r in f["robots"]
    )
    assert {r.cell for r in e.bots.values()} == set(s.access.parking_positions)
    for f in e.frames:
        assert f["collisions"] == 0
        for r in f["robots"]:
            for point in r["samples"]:
                assert abs(point["v"] * sin(point["direction"] - point["yaw"])) < 1e-8


def test_fault_releases_grant_and_retains_stopped_body():
    s = pair()
    s.robots[0].failures = [1]
    e = Engine(s, check_clearance=True)
    e.step()
    assert e.access.grants == {"A": (2, 2)}
    e.step()
    assert e.access.grants == {"B": (2, 6)}
    assert e.table.positions["A"] == (2, 2)


def test_shared_zero_service_endpoint_and_idle_clear():
    from physical_benchmark import aisle_setup
    from warehouse.physical.layout import AccessPolicy

    s = aisle_setup(2.4, 0.55, 3)
    for u in s.robots:
        u.profile = u.profile.model_copy(update={"motion": "differential"})
    old = run(s, check_clearance=True)
    s.access = AccessPolicy(admission="scheduled", parking="clear")
    new = run(s, check_clearance=True)
    assert old["metrics"]["completed"] == 1
    assert new["metrics"]["completed"] >= 2
    assert new["metrics"]["recovery_attempt"] < old["metrics"]["recovery_attempt"]
    assert new["metrics"]["collisions"] == 0


def test_invalid_waiting_locations():
    import pytest

    for p in [[2, 2], [1, 1], [-2, 0]]:
        with pytest.raises(ValueError):
            pair(
                access={
                    "admission": "scheduled",
                    "staging": "designated",
                    "waiting_positions": [p],
                }
            )


def test_static_budget_cache_distinguishes_heading_payload_and_service():
    s = one()
    e = Engine(s)
    job = s.orders[0]
    p = s.robots[0].profile

    def cost(j, yaw=0):
        return e.energy.estimate(p, (4, 2), yaw, j, objective="time")

    base = cost(job)
    hits = e.energy.cached.cache_info().hits
    assert cost(job.model_copy(update={"id": "Y"})) == base
    assert e.energy.cached.cache_info().hits == hits + 1
    assert cost(job.model_copy(update={"load": 8})) == base + 6
    assert cost(job.model_copy(update={"delivery": (5, 2), "kg": 100})) > base
    assert (
        cost(job.model_copy(update={"delivery_heading": 1.2, "pickup_heading": 0}), 1.3)
        != base
    )


def test_diagonal_recovery_rejects_numerical_contact():
    from warehouse.physical.geometry import angle
    from warehouse.physical.trajectory import leg

    # Reproduced at t=111, seed 7. Perpendicular padded half-extents sum to .75 m.
    start = (4.0, 9.0)
    target = (11.0, 3.0)
    resting = (11.488093530091977, 3.5694424517739725)
    p = {"motion": "differential", "width_m": 0.55, "length_m": 0.75}
    s = one(
        width=16,
        height=16,
        robots=[
            {"id": "A", "cell": start, "profile": p},
            {"id": "B", "cell": resting, "heading": 0.8621700546672261, "profile": p},
        ],
    )
    e = Engine(s)
    m = leg(s.robots[0].profile, start, target, 0, angle(start, target))
    assert not e.table.commit("A", m)
    assert e.table.last_conflicts[0]["robot"] == "B"


def test_station_and_time_series_export():
    from warehouse.operations.results import exports

    data = run(pair())
    files = exports(data)
    assert "access_delay_s" in files["stations"]
    assert len(files["series"].splitlines()) == 46
    assert "backlog" in files["series"]


def test_trial_stream_reused_and_stops_before_drain():
    from capacity_benchmark import warehouse

    a, warm, stop = warehouse(6, 42)
    b, _, _ = warehouse(6, 42, capacity=2)
    assert a["orders"] == b["orders"]
    assert a["orders"] != warehouse(6, 101)[0]["orders"]
    assert (
        warm > 0
        and 0 < max(j.get("release", 0) for j in a["orders"]) < stop < a["ticks"]
    )


def test_paired_report_uses_same_seed_and_excludes_undefined():
    from capacity_report import METRICS, summarize

    fixture = {
        ("demand", "6", policy): {k: dict.fromkeys(METRICS, n) for k, n in values}
        for policy, values in [
            ("guarded", [("a", 2), ("b", 4), ("c", None)]),
            ("combined", [("b", 9), ("a", 5), ("c", 10)]),
        ]
    }
    result = next(row for row in summarize(fixture) if row["minus"] == "6 guarded")
    assert (
        result["mean"] == 4
        and result["n"] == 2
        and result["low95"] < 4 < result["high95"]
    )
