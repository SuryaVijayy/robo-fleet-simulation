"""Matched scenarios and aisle-width controls in fresh Python processes."""

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter

from scale_benchmark import peak
from warehouse.fleet.export import csv_text
from warehouse.operations.engine import Engine as GridEngine
from warehouse.operations.model import Scenario
from warehouse.operations.results import metrics
from warehouse.physical.geometry import Shape
from warehouse.physical.layout import Layout
from warehouse.physical.planning import AnyAngle, GridPlanner
from warehouse.physical.results import run


def setups(n, resolution):
    slots = [(x, y) for x in range(1, 19) for y in range(1, 13)]
    # Spread the same prefix of starts across the floor at every scale.
    walls = [(9, y) for y in range(6, 11)]
    slots = [p for p in slots if p not in walls]
    slots.sort(key=lambda p: ((p[0] * 1597 + p[1] * 971) % 2179, p))
    common = {
        "width": 20,
        "height": 14,
        "ticks": 45,
        "seed": 42,
        "policy": "nearest",
        "demand": {
            "per_minute": 36,
            "pickups": [[3, 4], [8, 6], [14, 8]],
            "deliveries": [[16, 9], [11, 4], [5, 8]],
        },
        "robots": [
            {
                "id": f"R{i:03}",
                "cell": p,
                "profile": {
                    "width_m": 0.55 if i % 2 else 0.7,
                    "length_m": 0.75 if i % 2 else 0.85,
                    "mtbf_s": 150,
                    "speed_m_s": 1.25 if i % 2 else 1.0,
                    "variability": 0.1,
                },
            }
            for i, p in enumerate(slots[:n])
        ],
        "chargers": [{"cells": [[1, 1], [18, 12]], "capacity": 2}],
    }
    grid = Scenario.model_validate({**common, "obstacles": walls})
    physical = Layout.model_validate(
        {
            **common,
            "resolution": resolution,
            "obstacles": [
                {"id": "wall", "kind": "wall", "rectangle": [8.5, 5.5, 1, 5]}
            ],
        }
    )
    return grid, physical


class TimedGrid(GridEngine):
    def setup_navigation(self, scenario):
        super().setup_navigation(scenario)
        self.planning_ms = 0.0
        self.failed_plans = 0
        distance = self.roads.distance
        options = self.table.options

        def timed_distance(goal):
            start = perf_counter()
            result = distance(goal)
            self.planning_ms += (perf_counter() - start) * 1000
            return result

        def timed_options(*args):
            start = perf_counter()
            # Count reverse-distance queries once within an option search.
            self.roads.distance = distance
            try:
                result = options(*args)
            finally:
                self.roads.distance = timed_distance
            self.planning_ms += (perf_counter() - start) * 1000
            self.failed_plans += int(not result)
            return result

        self.roads.distance = timed_distance
        self.table.options = timed_options


def trial(mode, n, resolution):
    grid, physical = setups(n, resolution)
    if mode == "continuous":
        data = run(physical, check_clearance=True)
    else:
        start = perf_counter()
        baseline = TimedGrid(grid).run()
        final = metrics(baseline)
        data = {
            "frames": baseline.frames,
            "metrics": {**final, "failed_plans": baseline.failed_plans},
            "wall_ms": (perf_counter() - start) * 1000,
            "planning_ms": baseline.planning_ms,
        }
    m = data["metrics"]
    plans = None
    # A static paired query separates route-test computation from operational timing.
    cases = [((3, 4), (16, 9)), ((8, 6), (11, 4)), ((14, 8), (5, 8))]
    planner = (
        GridPlanner(grid.width, grid.height, grid.obstacles)
        if mode == "grid"
        else AnyAngle(physical)
    )
    start = perf_counter()
    paths = [
        planner.plan(a, b, Shape("circle", 0.55, 0.55, 0.05, "Standard"))
        for a, b in cases
    ]
    plans = (perf_counter() - start) * 1000
    conflicts = 0
    if mode == "grid":
        for frame in data["frames"]:
            cells = Counter(row["cell"] for row in frame["robots"])
            conflicts += sum(x * (x - 1) // 2 for x in cells.values())
    assert m["collisions"] == 0 and conflicts == 0
    return {
        "mode": mode,
        "robots": n,
        "resolution": resolution if mode == "continuous" else 1,
        "ticks": grid.ticks,
        "distance_m": m["distance_m"],
        "mean_s": m["mean_s"],
        "p95_s": m["p95_s"],
        "completed": m["completed"],
        "outstanding": m["outstanding"],
        "orders_per_hour": m["orders_per_hour"],
        "planning_ms": data.get("planning_ms"),
        "static_plan_ms": plans,
        "static_distance_m": sum(p.distance for p in paths)
        if all(p.points for p in paths)
        else None,
        "ms_per_tick": data["wall_ms"] / grid.ticks,
        "rss_mib": peak(),
        "min_envelope_clearance_m": m.get("min_envelope_clearance_m"),
        "collisions": m["collisions"],
        "deadlocks": m["deadlocks"],
        "failed_plans": m.get("failed_plans"),
        "blocked_steps": m.get("blocked_steps"),
    }


def aisle_setup(width, body, count):
    return Layout.model_validate(
        {
            "width": 12,
            "height": 8,
            "ticks": 30,
            "resolution": 0.75,
            "aisles": [{"start": [2, 4], "end": [10, 4], "width": width}],
            "robots": [
                {
                    "id": f"R{i}",
                    "cell": [1, 2 + i * 1.4],
                    "profile": {
                        "footprint": "circle",
                        "width_m": body,
                        "length_m": body,
                        "clearance": 0.05,
                        "variability": 0,
                        "mtbf_s": 0,
                    },
                }
                for i in range(count)
            ],
            "chargers": [{"cells": [[1, 1]], "capacity": 1}],
            "orders": [
                {
                    "id": str(i),
                    "pickup": [3, 4],
                    "delivery": [9, 4],
                    "load": 0,
                    "unload": 0,
                }
                for i in range(count * 2)
            ],
        }
    )


def aisle(width, body, count):
    data = run(aisle_setup(width, body, count), check_clearance=True)
    return {
        "aisle_width_m": width,
        "diameter_m": body,
        "robots": count,
        **data["metrics"],
    }


def main():
    folder = Path(__file__).resolve().parent.parent / "benchmarks"
    cases = [(m, n, 0.75) for n in (16, 32, 64, 100) for m in ("grid", "continuous")]
    cases.extend(("continuous", 16, h) for h in (0.5, 1.25))
    rows = []
    for mode, n, r in cases:
        row = json.loads(
            subprocess.check_output([sys.executable, __file__, mode, str(n), str(r)])
        )
        rows.append(row)
        print(mode, n, r, row["completed"], round(row["ms_per_tick"], 2), flush=True)
    controls = [
        aisle(w, d, n) for w in (0.85, 1.6, 2.4) for d in (0.55, 1.0) for n in (1, 3)
    ]
    for name, data in (("physical", rows), ("physical_aisles", controls)):
        (folder / f"{name}.csv").write_text(csv_text(data).replace("\r\n", "\n"))
    (folder / "physical_example.json").write_text(
        setups(16, 0.75)[1].model_dump_json(indent=2) + "\n"
    )


if __name__ == "__main__":
    if len(sys.argv) == 4:
        print(json.dumps(trial(sys.argv[1], int(sys.argv[2]), float(sys.argv[3]))))
    else:
        main()
