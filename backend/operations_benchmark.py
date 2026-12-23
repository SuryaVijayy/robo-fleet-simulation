"""Matched operational stress runs. Launch every measurement in a clean process."""

import json
import subprocess
import sys
from pathlib import Path
from random import Random

from benchmark import WALLS
from scale_benchmark import peak
from warehouse.fleet.export import csv_text
from warehouse.operations.model import Profile, Scenario, Unit
from warehouse.operations.results import estimate, run


def scenario(size, seed):
    starts = [(x, y) for x in range(20) for y in range(20) if (x, y) not in WALLS]
    Random(600).shuffle(starts)
    robots = [
        Unit(
            id=f"R{i + 1:03}",
            cell=p,
            initial_soc=0.22 if i % 10 == 0 else 0.8,
            profile=Profile(
                model="Fast" if i % 2 else "Load",
                speed_m_s=1.35 if i % 2 else 1,
                mtbf_s=150,
                mttr_s=8,
            ),
        )
        for i, p in enumerate(starts[:size])
    ]
    return Scenario(
        robots=robots,
        obstacles=WALLS,
        seed=seed,
        ticks=120,
        chargers=[
            {"cells": [(0, 0), (0, 1)], "capacity": 2},
            {"cells": [(19, 18), (19, 19)], "capacity": 2},
        ],
        demand={
            "per_minute": 60,
            "spikes": [{"start": 30, "end": 60, "multiplier": 2}],
        },
        closures=[{"cell": (8, 6), "start": 20, "end": 55}],
    )


def verify(data):
    previous = {}
    for frame in data["frames"]:
        occupied = set()
        for r in frame["robots"]:
            a, b = r["cell"], r["end"]
            assert previous.get(r["id"], a) == a
            previous[r["id"]] = b
            assert abs(a[0] - b[0]) + abs(a[1] - b[1]) <= 1
            cells = {a, b, r["move"]} - {None}
            assert not cells & occupied
            assert all(c not in WALLS for c in cells)
            occupied.update(cells)
            assert r["after_wh"] >= 0
    assert data["metrics"]["collisions"] == 0


def trial(size, seed):
    s = scenario(size, seed)
    first = run(s)
    rss = peak()
    verify(first)
    ms = first.pop("wall_ms")
    again = run(s)
    again.pop("wall_ms")
    assert first == again
    return {
        "size": size,
        "seed": seed,
        "ms_tick": round(ms / s.ticks, 4),
        "rss_mib": round(rss, 2),
        **first["metrics"],
    }


def main():
    rows = []
    for seed in [7, 42, 101]:
        for n in (16, 32, 64, 100):
            d = json.loads(
                subprocess.check_output([sys.executable, __file__, str(n), str(seed)])
            )
            rows.append(d)
            print(
                n,
                seed,
                d["generated"],
                d["completed"],
                d["deadlocks"],
                d["ms_tick"],
                flush=True,
            )
    summaries = []
    for size in (16, 32, 64, 100):
        for key in rows[0]:
            if key not in ("size", "seed"):
                summaries.append(
                    {
                        "size": size,
                        "metric": key,
                        **estimate([r[key] for r in rows if r["size"] == size]),
                    }
                )
    folder = Path(__file__).resolve().parent.parent / "benchmarks"
    for name, data in [("operations", rows), ("operations_summary", summaries)]:
        (folder / f"{name}.csv").write_text(csv_text(data).replace("\r\n", "\n"))
    (folder / "operations_example.json").write_text(
        scenario(16, 42).model_dump_json(indent=2) + "\n"
    )


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(json.dumps(trial(*map(int, sys.argv[1:]))))
    else:
        main()
