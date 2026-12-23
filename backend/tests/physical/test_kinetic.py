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
