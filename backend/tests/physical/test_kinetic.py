import json
from math import pi, sin

import pytest

from warehouse.operations.results import batch
from warehouse.physical.layout import Layout
from warehouse.physical.results import PhysicalBatch, run

from .test_coordination import FIXTURE
from .test_layout import layout


def single(mode="brake", substeps=4, **kwargs):
    return layout(
        ticks=30,
        substeps=substeps,
        robots=[
            {
                "id": "A",
                "cell": [1, 3],
                "profile": {
                    "motion": "differential",
                    "failure_mode": mode,
                    "mtbf_s": 0,
                    "repair": "fixed",
                    "mttr_s": 2,
                    "variability": 0.1,
                },
                **kwargs,
            }
        ],
        orders=[
            {
                "id": "X",
                "pickup": [1, 3],
                "delivery": [8, 3],
                "load": 0,
                "unload": 0,
                "delivery_heading": pi / 2,
            }
        ],
    )


def test_fractional_failure_and_lock():
    results = []
    for mode in ("brake", "lock"):
        r = run(single(mode, failure_times_s=[2.123]), diagnostics=True)
        assert r["metrics"]["completed"] == 1
        assert r["metrics"]["invalidations"] == 1
        assert any(x["tick"] == 2.123 and x["kind"] == "failure" for x in r["events"])
        assert any(
            e["event"] == "invalidated" and e["end"] == 2.123 for e in r["diagnostics"]
        )
        results.append(r["frames"][4]["robots"][0]["cell"][0])
        assert r["frames"][-1]["robots"][0]["heading"] == pytest.approx(pi / 2)
    assert results[0] > results[1]


def test_unexpected_delay_and_resolution_invariance():
    def simulate(n):
        return run(single(substeps=n, delay_times_s=[2.18]), diagnostics=True)

    a = simulate(2)
    assert a["metrics"]["invalidations"] == 1 and a["metrics"]["completed"] == 1
    assert any(
        d["event"] == "retimed" and d["due"] > d["nominal_due"]
        for d in a["diagnostics"]
    )
    b = simulate(25)
    assert a["events"] == b["events"]
    for key in ("motion_s", "distance_m", "energy_wh"):
        assert a["metrics"][key] == pytest.approx(b["metrics"][key])
    assert a["frames"] == simulate(2)["frames"]


@pytest.mark.parametrize("model", ["omni", "differential"])
def test_cluster_recovery_and_no_sideways(model):
    body = json.loads(FIXTURE.read_text())
    for r in body["robots"]:
        r["profile"]["motion"] = model
    data = run(Layout.model_validate(body), check_clearance=True)
    m = data["metrics"]
    assert m["completed"] == 3 and m["recovery_success"] and not m["collisions"]
    if model == "differential":
        for frame in data["frames"]:
            for row in frame["robots"]:
                for s in row["samples"]:
                    assert abs(s["v"] * sin(s["yaw"] - s["direction"])) < 1e-8


def test_charging_and_replications():
    s = single(initial_soc=0.2)
    result = batch(PhysicalBatch(scenarios={"line": s}, seeds=[1, 2]), runner=run)
    assert all(x["charging_s"] > 0 for x in result["runs"])
    assert result["runs"][0]["motion_s"] != result["runs"][1]["motion_s"]


def test_energy_and_assignment_are_motion_aware():
    s = layout(
        ticks=16,
        robots=[
            {
                "id": k,
                "cell": [x, 3],
                "profile": {"motion": "omni", "accel_m_s2": a, "variability": 0},
            }
            for k, x, a in [("slow", 2, 0.01), ("fast", 7, 1)]
        ],
        orders=[{"id": "x", "pickup": [3.5, 3], "delivery": [6, 3]}],
    )
    r = run(s)
    assert next(e for e in r["events"] if e["kind"] == "assigned")["robot"] == "fast"
    assert r["metrics"]["completed"] == 1


@pytest.mark.parametrize("at", [0.35, 1.95, 4.25, 9.4])
def test_disruption_restarts_from_actual_pose(at):
    data = run(single(heading=pi / 2, failure_times_s=[at]))
    assert data["metrics"]["completed"] == 1
    assert data["metrics"]["invalidations"] == 1
    samples = [s for f in data["frames"] for s in f["robots"][0]["samples"]]
    interrupted = next(s for s in samples if s["t"] == at and s["down"])
    stopped = next(s for s in samples if s["t"] > at and s["down"] and not s["braking"])
    assert stopped["xy"] == pytest.approx(interrupted["stop"])
    assert stopped["yaw"] == pytest.approx(interrupted["stop_yaw"])


def test_all_ideal_still_uses_original_engine():
    s = Layout.model_validate_json(FIXTURE.read_text())
    r = run(s)
    assert r["version"] == "4.0" and r["metrics"]["completed"] == 3
    assert r["metrics"]["replans"] == 4


def test_external_blocker_cannot_be_recruited_twice():
    from types import SimpleNamespace

    from warehouse.physical.coordination import Coordinator

    c = Coordinator(exclusive=True)
    bots = {
        rid: SimpleNamespace(
            id=rid,
            cell=(1, 2),
            goal=lambda: (5, 6),
            wait=1,
            down=0,
            job=None,
            loaded=False,
            service=None,
            pool=None,
        )
        for rid in "ABCDE"
    }
    engine = SimpleNamespace(
        bots=bots,
        t=0,
        table=SimpleNamespace(moves={}),
        log=lambda *a: None,
        retreat=lambda *a: True,
    )
    c.recover(engine, [("A", "B"), ("C", "D")], {"A": {"E"}, "C": {"E"}})
    assert c.lease["E"].leader == "A"
    assert "E" in c.participants()
    engine.t = 6
    c.recover(engine, [("C", "D")], {"C": {"E"}})
    assert c.lease["E"].leader == "A"
