"""Compare two physical engine revisions on identical configurations."""

import json
import subprocess
import sys
from collections import deque
from math import dist
from pathlib import Path

from physical_benchmark import setups
from scale_benchmark import peak
from warehouse.fleet.export import csv_text
from warehouse.physical.layout import Layout
from warehouse.physical.results import run


def repeated_episodes(frames, orders):
    """Same offline, movement-based recurrence rule for both revisions."""
    jobs = {o["id"]: o for o in orders}
    tracked = {}
    events = 0
    for frame in frames:
        t = frame["tick"]
        for r in frame["robots"]:
            rid = r["id"]
            if r["task"] not in jobs or r["state"] == "failed":
                tracked.pop(rid, None)
                continue
            job = jobs[r["task"]]
            goal = job["delivery" if r["loaded"] else "pickup"]
            key = (r["task"], r["loaded"])
            d = dist(goal, r["end"])
            best, since, visited, counted = tracked.get(
                rid, (None, 0, deque(maxlen=20), False)
            )[0:4]
            if best is None or best[0] != key or d < best[1] - 0.12:
                best, since, visited, counted = (key, d), t, deque(maxlen=20), False
            p = tuple(round(c / 0.18) for c in r["end"])
            if not visited or p != visited[-1]:
                if not counted and t - since >= 6 and p in visited:
                    events += 1
                    counted = True
                visited.append(p)
            tracked[rid] = best, since, visited, counted
    return events


def measure(path):
    s = Layout.model_validate_json(Path(path).read_text())
    data = run(s, check_clearance=True)
    m = data["metrics"]
    assert m["collisions"] == 0
    return {
        "robots": len(s.robots),
        "seed": s.seed,
        "seconds": s.ticks,
        "delivered": m["completed"],
        "throughput_per_hour": m["orders_per_hour"],
        "p95_s": m["p95_s"],
        "deadlocks": m["deadlocks"],
        "livelock_episodes": repeated_episodes(data["frames"], data["orders"]),
        "recovery_attempts": m.get("recovery_attempt"),
        "recovery_successes": m.get("recovery_success"),
        "recovery_pending": m.get("recovery_pending"),
        "recovery_rate": m.get("recovery_success", 0) / m.get("recovery_attempt", 1)
        if m.get("recovery_attempt")
        else None,
        "replans": m["replans"],
        "replans_per_tick": m["replans"] / s.ticks,
        "congestion_robot_s": m["congestion_s"],
        "collisions": m["collisions"],
        "min_clearance_m": m["min_envelope_clearance_m"],
        "ms_per_tick": data["wall_ms"] / s.ticks,
        "peak_rss_mib": peak(),
    }


def main(baseline, scratch, *, aisles=False):
    scratch.mkdir(parents=True, exist_ok=True)
    here = Path(__file__).resolve()
    folder = here.parent.parent / "benchmarks" / "coordination"
    cases = [
        (
            "open_cluster",
            Layout.model_validate_json((folder / "open_cluster.json").read_text()),
        )
    ]
    cases.extend(
        (f"phase4_{n}_{spacing}", setups(n, spacing)[1])
        for n, spacing in [
            (16, 0.75),
            (32, 0.75),
            (64, 0.75),
            (100, 0.75),
            (16, 0.5),
            (16, 1.25),
        ]
    )
    cases.extend(
        (
            f"long_{n}_{seed}",
            setups(n, 0.75)[1].model_copy(update={"ticks": 180, "seed": seed}),
        )
        for n in (16, 32)
        for seed in (7, 42, 101)
    )
    if aisles:
        from physical_benchmark import aisle_setup

        cases = [
            (f"aisle_{w}_{d}_{n}", aisle_setup(w, d, n))
            for w in (0.85, 1.6, 2.4)
            for d in (0.55, 1.0)
            for n in (1, 3)
        ]
    rows = []
    for name, s in cases:
        spec = scratch / f"{name}.json"
        spec.write_text(s.model_dump_json())
        for label, cwd in (("before", baseline), ("after", here.parent)):
            # -c resolves modules from the working revision before reading this driver.
            code = "import sys; exec(compile(open(sys.argv.pop(1)).read(),'benchmark','exec'))"
            measured = json.loads(
                subprocess.check_output(
                    [sys.executable, "-c", code, str(here), "measure", str(spec)],
                    cwd=cwd,
                )
            )
            rows.append({"scenario": name, "revision": label, **measured})
            print(
                name,
                label,
                measured["delivered"],
                measured["deadlocks"],
                measured["replans"],
                round(measured["ms_per_tick"], 2),
                flush=True,
            )
    (folder / ("aisles_comparison.csv" if aisles else "comparison.csv")).write_text(
        csv_text(rows).replace("\r\n", "\n")
    )


if __name__ == "__main__":
    if sys.argv[1] == "measure":
        print(json.dumps(measure(sys.argv[2])))
    else:
        main(*(Path(p).resolve() for p in sys.argv[1:3]), aisles="--aisles" in sys.argv)
