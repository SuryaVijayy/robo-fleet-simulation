"""Run matched simulations from two archived revisions and this checkout."""

import csv
import itertools
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "benchmarks" / "kinematics"
CONTROLS = {"physical": "24478ce", "coordination": "10c7019"}


def measure(root):
    sys.path.insert(0, str(root))
    import warehouse.physical.engine as module
    from coordination_benchmark import repeated_episodes
    from scale_benchmark import peak
    from warehouse.operations.results import metrics
    from warehouse.physical.engine import Engine
    from warehouse.physical.layout import Layout

    assert Path(module.__file__).resolve().is_relative_to(root)
    s = Layout.model_validate_json(sys.stdin.read())
    start = perf_counter()
    e = Engine(s, check_clearance=True)
    calls = 0
    if not hasattr(e, "replans"):
        original = e.move

        def counted(*args):
            nonlocal calls
            calls += 1
            return original(*args)

        e.move = counted
    e.run()
    m = metrics(e)
    wall = (perf_counter() - start) * 1000
    counts = Counter(x["kind"] for x in e.events)
    attempts = counts["recovery_attempt"] if hasattr(e, "coordinator") else None
    if hasattr(e, "execution_s"):
        assert attempts == counts["recovery_success"] + counts[
            "recovery_timeout"
        ] + counts["recovery_no_escape"] + len(e.coordinator.lease)
    replans = getattr(e, "replans", calls)
    motion = sum(
        row.get("motion_s", min(1, row["due"] - f["tick"]))
        for f in e.frames
        for row in f["robots"]
        if row["due"] is not None
    )
    print(
        json.dumps(
            {
                "seed": s.seed,
                "robots": len(s.robots),
                "seconds": s.ticks,
                **{
                    key: m[key]
                    for key in (
                        "distance_m",
                        "mean_s",
                        "p95_s",
                        "completed",
                        "outstanding",
                        "orders_per_hour",
                        "energy_wh",
                        "wh_per_order",
                        "failures",
                        "congestion_s",
                        "deadlocks",
                        "collisions",
                    )
                },
                "motion_robot_s": motion,
                "replans": replans,
                "replans_per_tick": replans / s.ticks,
                "recurrences": repeated_episodes(
                    e.frames, [j.model_dump() for j in e.orders]
                ),
                "livelock": counts["livelock"] if attempts is not None else None,
                "attempts": attempts,
                "successes": counts["recovery_success"]
                if attempts is not None
                else None,
                "timeouts": counts["recovery_timeout"]
                if attempts is not None
                else None,
                "no_escape": counts["recovery_no_escape"]
                if attempts is not None
                else None,
                "pending": len(e.coordinator.lease) if attempts is not None else None,
                "recovery_rate": counts["recovery_success"] / attempts
                if attempts
                else None,
                "min_clearance_m": e.clearance,
                "ms_per_tick": wall / s.ticks,
                "queries": sum(e.plans.values()),
                "ms_per_query": e.planning_ms / sum(e.plans.values()),
                "peak_rss_mib": peak(),
            }
        )
    )


def scenarios():
    from physical_benchmark import aisle_setup, setups

    def line(points, failures=(), variation=0):
        return {
            "ticks": 65,
            "seed": 42,
            "width": 20,
            "height": 12,
            "policy": "fifo",
            "robots": [
                {
                    "id": "A",
                    "cell": points[0],
                    "failures": failures,
                    "profile": {
                        "variability": variation,
                        "mtbf_s": 0,
                        "mttr_s": 4,
                        "repair": "fixed",
                    },
                }
            ],
            "orders": [
                {"id": str(i), "pickup": a, "delivery": b, "load": 0, "unload": 0}
                for i, (a, b) in enumerate(itertools.pairwise(points))
            ],
            "chargers": [{"cells": [points[0]]}],
        }

    yield "short", line([(2, 2), (2.6, 2)]), {}
    straight = line([(2, 2), (14, 2)])
    yield "long", straight, {}
    yield "low_accel", straight, {"accel_m_s2": 0.2}
    yield "low_brake", straight, {"brake_m_s2": 0.25}
    yield "straight_stops", line([(2, 2), (5, 2), (8, 2), (11, 2), (14, 2)]), {}
    yield "turns", line([(2, 2), (5, 2), (5, 5), (2, 5), (2, 2)]), {}
    yield "speed_noise", line([(2, 2), (14, 2)], variation=0.4), {}
    yield "failure", line([(2, 2), (14, 2)], failures=[5]), {}
    for width in (0.85, 2.4):
        yield (
            f"aisle_{width}",
            aisle_setup(width, 0.55, 3).model_dump(mode="json", exclude_defaults=True),
            {},
        )
    yield (
        "cluster",
        json.loads((OUT.parent / "coordination" / "open_cluster.json").read_text()),
        {},
    )
    yield (
        "fleet16",
        setups(16, 0.75)[1].model_dump(mode="json", exclude_defaults=True),
        {},
    )
    for seed in (7, 42, 101):
        base = setups(6, 0.75)[1].model_dump(mode="json", exclude_defaults=True)
        yield f"long_{seed}", {**base, "ticks": 240, "seed": seed}, {}


def main():
    OUT.mkdir(exist_ok=True)
    rows = []
    with TemporaryDirectory() as directory:
        roots = {}
        for name, ref in CONTROLS.items():
            path = Path(directory) / name
            path.mkdir()
            archive = subprocess.check_output(
                ["git", "archive", ref, "backend"], cwd=HERE.parent
            )
            subprocess.run(["tar", "-xf", "-", "-C", path], input=archive, check=True)
            roots[name] = (path / "backend").resolve()
        for case, base, settings in scenarios():
            for name in [*roots, "omni", "differential", "mixed"]:
                if case in ("low_accel", "low_brake") and name in roots:
                    continue
                if name == "mixed" and len(base["robots"]) == 1:
                    continue
                data = json.loads(json.dumps(base))
                if name not in roots:
                    for i, unit in enumerate(data["robots"]):
                        drive = (
                            name if name != "mixed" else ("differential", "omni")[i % 2]
                        )
                        unit["profile"].update(settings, motion=drive)
                result = json.loads(
                    subprocess.check_output(
                        [
                            sys.executable,
                            str(Path(__file__).resolve()),
                            str(roots.get(name, HERE)),
                        ],
                        input=json.dumps(data).encode(),
                    )
                )
                rows.append({"case": case, "engine": name, **result})
                print(
                    case,
                    name,
                    result["completed"],
                    result["collisions"],
                    round(result["ms_per_tick"], 2),
                    flush=True,
                )
    with (OUT / "results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        measure(Path(sys.argv[1]))
    else:
        main()
