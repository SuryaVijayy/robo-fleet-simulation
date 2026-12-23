"""Each measurement runs in a clean process. No browser or HTTP traffic."""

import json
import resource
import subprocess
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path
from time import perf_counter_ns

from benchmark import WALLS
from warehouse.fleet.engine import Engine
from warehouse.fleet.export import csv_text, report, tables
from warehouse.fleet.routing import Budget
from warehouse.fleet.workload import generate


def collisions(frames):
    vertex = swaps = 0
    previous = {}
    for frame in frames:
        cells = {r["id"]: r["cell"] for r in frame["robots"]}
        vertex += sum(n * (n - 1) // 2 for n in Counter(cells.values()).values())
        if previous:
            edges = Counter(
                (previous[i], p) for i, p in cells.items() if previous[i] != p
            )
            swaps += sum(n * edges[b, a] for (a, b), n in edges.items() if a < b)
        previous = cells
    return vertex, swaps


def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1024**2 if sys.platform == "darwin" else 1024
    )


def measure(size, seed, limit):
    s = generate(obstacles=WALLS, size=size, count=100, seed=seed, ticks=60)
    s = replace(s, orders=tuple(replace(o, release=0) for o in s.orders))
    engine = Engine(s, Budget(per_search=limit) if limit else None)
    start = perf_counter_ns()
    engine.run()
    elapsed = (perf_counter_ns() - start) / 1e6
    memory = peak()
    data = report(engine)
    payload = len(
        json.dumps({**data, "csv": tables(data)}, separators=(",", ":")).encode()
    )
    export_peak = peak()
    vertex, swaps = collisions(engine.frames)
    m = data["metrics"]
    counts = engine.searches
    fails = sum(counts[k] for k in ("disconnected", "blocked", "budget", "work_limit"))
    attempts = sum(counts[k] for k in ("found", "horizon", "partial")) + fails
    return {
        "robots": size,
        "seed": seed,
        "per_search": engine.budget.per_search,
        "stop": engine.stop,
        "ticks": engine.t,
        "ms_per_tick": round(elapsed / engine.t, 4),
        "compute_ms": round(elapsed, 3),
        "peak_rss_mib": round(memory, 3),
        "export_peak_mib": round(export_peak, 3),
        "response_bytes": payload,
        "delivered": m["delivered"],
        "orders_per_tick": m["throughput"],
        "collisions": vertex + swaps,
        "vertex": vertex,
        "swaps": swaps,
        "attempts": attempts,
        "failed_searches": fails,
        "budget_failures": counts["budget"],
        "global_stops": counts["work_limit"],
        "blocked": counts["blocked"],
        "disconnected": counts["disconnected"],
        "partial": counts["partial"],
        "horizon": counts["horizon"],
        "no_progress": counts["no_progress"],
        "expansions": data["expansions"],
        "wait_ticks": m["wait"],
        "deadlocks": m["deadlock"],
        "stalled_groups": m["exhausted"],
        "failed_orders": m["failed"],
    }


def run():
    rows = []
    for limit, seeds in [(0, (7, 42, 101)), (300, (7, 42, 101)), (10000, (42,))]:
        for seed in seeds:
            for size in (16, 32, 64, 100):
                # Add a common-budget 16-robot control and legacy large-fleet controls.
                if (limit == 300 and size != 16) or (limit == 10000 and size == 16):
                    continue
                cmd = [sys.executable, "-S", __file__, str(size), str(seed), str(limit)]
                row = json.loads(subprocess.check_output(cmd))
                row["profile"] = "default" if not limit else "control"
                rows.append(row)
                print(
                    size,
                    seed,
                    row["per_search"],
                    row["ticks"],
                    row["delivered"],
                    row["failed_searches"],
                    row["ms_per_tick"],
                    flush=True,
                )
    target = Path(__file__).resolve().parent.parent / "benchmarks" / "scale.csv"
    target.write_text(csv_text(rows).replace("\r\n", "\n"))


if __name__ == "__main__":
    if len(sys.argv) == 4:
        print(json.dumps(measure(*map(int, sys.argv[1:]))))
    else:
        run()
