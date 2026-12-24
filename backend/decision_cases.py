"""Deterministic Phase 8 study definitions. Pass a fresh checkpoint directory."""

import sys
from pathlib import Path

from warehouse.decision.problem import Problem
from warehouse.decision.report import run
from warehouse.lab.runner import save

OUT = Path(__file__).resolve().parents[1] / "benchmarks" / "phase8"


def cases():
    common = {
        "fleet": 6,
        "active": 3,
        "lanes": 4,
        "capacity": 2,
        "paired_lanes": True,
        "rate": 3,
        "warm": 40,
        "observe": 180,
        "drain": 140,
        "strategy": {"lane_admission": True},
        "access": {"parking": "stay"},
    }
    settings = {
        "seeds": [7, 42, 101, 137],
        "holdout": [307, 401, 503, 601, 709, 811],
        "workers": 4,
        "shortlist": 2,
    }
    for name, base, variables, objectives, stress in [
        ("sizing", {}, {"fleet": [3, 4, 5, 6]}, {"cost_h": 1}, []),
        (
            "dispatch",
            {"rate": 4.5, "active": 2, "capacity": 1},
            {"active": [2, 3, 4], "capacity": [1, 2, 4]},
            {"p95_s": 1, "cost_h": 0.6, "throughput_h": 1},
            [],
        ),
        (
            "layout",
            {"topology": "aisle", "placement": "corridor"},
            {"placement": ["corridor", "apron"], "topology": ["open", "aisle", "loop"]},
            {"mean_s": 1, "wh_per_order": 1},
            [],
        ),
        (
            "charging",
            {"battery": 44, "chargers": 3, "rate": 2},
            {"chargers": [1, 2, 3], "strategy.predictive": [False, True]},
            {"cost_h": 1, "p95_s": 0.1},
            [],
        ),
        (
            "robust",
            {"rate": 2, "active": 2},
            {"active": [2, 3, 4], "capacity": [1, 2]},
            {"cost_order": 1, "p95_s": 0.5},
            ["demand", "speed", "charging", "fault"],
        ),
    ]:
        yield (
            name,
            Problem(
                **settings,
                base=common | base,
                variables=variables,
                objectives=objectives,
                stress=stress,
                budget=20,
            ),
        )


def main(folder):
    OUT.mkdir(exist_ok=True)
    for name, p in cases():
        for method in (
            ["exhaustive", "random", "adaptive"]
            if name == "dispatch"
            else ["exhaustive"]
        ):
            label = name if method == "exhaustive" else name + "-" + method
            q = (
                p
                if method == "exhaustive"
                else p.model_copy(update={"method": method, "budget": 5})
            )
            result = run(q, folder / label, folder / "cache")
            if not result:
                break
            save(OUT / (label + ".json"), result)
            print(label, result["recommendation"], flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
