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
