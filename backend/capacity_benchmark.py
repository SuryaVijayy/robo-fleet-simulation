"""Matched, audited before/after capacity experiments. No new dependencies."""

import argparse
import csv
import gzip
import importlib.util
import json
import os
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

from capacity_profile import OUT, ROOT, archived

SEEDS = (7, 42, 101, 137, 211, 307, 401, 503, 601, 709)
RATES = (0.5, 1.5, 3, 4, 5, 6, 12)
SIZES = (6, 16, 32, 64, 100)
POLICIES = {
    "baseline": {},
    "guarded": {},
    "scheduled": {"admission": "scheduled"},
    "parking": {"parking": "clear"},
    "combined": {"admission": "scheduled", "parking": "clear"},
    "staged": {
        "admission": "scheduled",
        "parking": "clear",
        "staging": "designated",
        "waiting_positions": [[3, 1], [3, 11], [12, 1], [12, 11]],
    },
}


def warehouse(rate, seed, capacity=1, placement="split", density=None, size=3):
    """Constant exact endpoints across capacity levels, same arrival/service streams."""
    from warehouse.operations.demand import orders
    from warehouse.physical.layout import Job, Layout

    warm, stop, end = 120, 600, 900
    side = 16
    starts = [(2, 3), (2, 6), (2, 9)]
    ys = [3, 9] if placement == "split" else [5, 7]
    pickups = [(4, y) for y in ys]
    deliveries = [(11, y) for y in ys]
    if density:
        warm, stop, end = 0, 75, 75
        side, pitch = (16, 1.15) if density == "dense" else (32, 2.6)
        mid = side / 2
        starts = [
            (mid + (i - 4.5) * pitch, mid + (j - 4.5) * pitch)
            for i in range(10)
            for j in range(10)
        ]
        starts.sort(
            key=lambda p: (
                (round(p[0] * 100) * 1597 + round(p[1] * 100) * 971) % 2179,
                p,
            )
        )
        starts = starts[:size]
        pickups = [(mid - 3, mid - 7), (mid + 3, mid - 7)]
        deliveries = [(mid - 3, mid + 7), (mid + 3, mid + 7)]
    body = {
        "width": side,
        "height": side,
        "seed": seed,
        "ticks": stop,
        "substeps": 2,
        "robots": [
            {
                "id": f"R{i:03d}",
                "cell": xy,
                "profile": {
                    "motion": "differential",
                    "width_m": 0.55,
                    "length_m": 0.75,
                    "speed_m_s": 1.3,
                    "variability": 0.08,
                    "capacity_wh": 1000,
                    "mtbf_s": 0,
                },
            }
            for i, xy in enumerate(starts)
        ],
        "chargers": [{"cells": [[1, 1]]}],
        "services": [
            {"cells": cells, "capacity": capacity} for cells in (pickups, deliveries)
        ],
        "demand": {
            "per_minute": rate,
            "rush_probability": 0,
            "load": [3, 3],
            "unload": [3, 3],
            "pickups": pickups,
            "deliveries": deliveries,
        },
    }
    # Draw once before appending the drain. Pass the same explicit orders to both versions.
    generated = orders(Layout.model_validate(body), locations=(), order_type=Job)
    body.update(
        ticks=end,
        orders=[j.model_dump(mode="json", exclude_defaults=True) for j in generated],
    )
    return body, warm, stop


def cases(group, seeds):
    from physical_benchmark import aisle_setup

    if group == "aisle":
        for w in (0.85, 2.4):
            b = aisle_setup(w, 0.55, 3).model_dump(mode="json", exclude_defaults=True)
            for u in b["robots"]:
                u["profile"]["motion"] = "differential"
            for policy in ("baseline", "guarded", "scheduled", "parking", "combined"):
                yield str(w), policy, (b, 0, 30)
    for seed in seeds:
        if group == "demand":
            for rate in RATES:
                setup = warehouse(rate, seed)
                for policy in ("baseline", "guarded", "combined"):
                    yield str(rate), policy, setup
        if group == "stations":
            for capacity, placement in ((1, "split"), (2, "split"), (1, "central")):
                setup = warehouse(6, seed, capacity, placement)
                for policy in (
                    ("scheduled", "parking", "staged")
                    if (capacity, placement) == (1, "split")
                    else ("combined",)
                ):
                    yield f"{placement}{capacity}", policy, setup
            for slots in (1, 2):
                body, warm, stop = warehouse(6, seed)
                body["chargers"] = [{"cells": [[1, 1], [1, 14]], "capacity": slots}]
                for r in body["robots"]:
                    r["profile"].update(capacity_wh=70, charge_wh_s=1)
                yield f"charging{slots}", "combined", (body, warm, stop)
        if group == "fleet":
            for density in ("sparse", "dense"):
                for n in SIZES:
                    setup = warehouse(18, seed, density=density, size=n)
                    for policy in ("baseline", "combined"):
                        yield density, policy, setup


def measure():
    root, body, warm, stop = json.load(sys.stdin)
    sys.path.insert(0, root)
    from pathlib import Path

    from scale_benchmark import peak
    from warehouse.physical import engine
    from warehouse.physical.layout import Layout

    assert Path(engine.__file__).resolve().is_relative_to(root)
    spec = importlib.util.spec_from_file_location(
        "observer", ROOT / "warehouse/physical/capacity.py"
    )
    observer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(observer)
    s = Layout.model_validate(body)
    t = perf_counter()
    e = engine.Engine(s, check_clearance=True)
    while e.t < s.ticks:
        f = e.step()
        if "blockers" not in f["robots"][0]:
            observer.capture(e, f)
    elapsed = perf_counter() - t
    data = observer.analyze(e, warm, stop)
    counts = Counter(x["kind"] for x in e.events)
    m = data["summary"]
    m.update(
        ticks=s.ticks,
        warm=warm,
        stop=stop,
        robots=len(s.robots),
        rate=s.demand.per_minute if s.orders is None or s.ticks != 30 else None,
        cleared=int(m["clear_s"] is not None),
        replans=e.replans,
        deadlocks=counts["deadlock"],
        recoveries=counts["recovery_attempt"],
        collisions=sum(f["collisions"] for f in e.frames),
        min_gap=e.clearance,
        tick_ms=elapsed * 1000 / s.ticks,
        peak_mib=peak(),
    )
    m["flag_ticks"] = sum(bool(f["collisions"]) for f in e.frames)
    m["body_flags"] = 0
    if m["collisions"]:
        # Replay flagged controls with physical bodies only for the independent
        # audit. The admission table and padded safety checks remain unchanged.
        from dataclasses import replace

        from warehouse.physical.timed import envelope
        from warehouse.physical.traffic import audit

        check = engine.Engine(s)
        shapes = {k: replace(v, clearance=0) for k, v in check.table.shapes.items()}

        def inspect(lo, hi):
            regions = [
                envelope(shape, check.table.moves[k], lo, hi)
                if k in check.table.moves
                else shape.footprint(check.table.positions[k], check.table.headings[k])
                for k, shape in shapes.items()
            ]
            hits, _ = audit(regions)
            if hits and hi - lo > 0.001:
                mid = (lo + hi) / 2
                inspect(lo, mid)
                inspect(mid, hi)
            else:
                m["body_flags"] += hits

        check.check_clearance = True
        check.inspect = inspect
        check.run()
        assert check.events == e.events and check.delivered == e.delivered
    assert m["arrivals"] - m["departures"] == m["backlog_stop"] - m["backlog_start"]
    assert all(0 <= r["utilization"] <= 1 for r in data["stations"])
    assert all(r["backlog"] >= 0 for r in data["series"])
    print(json.dumps(data))


def experiment(group, base, seeds, workers, folder):
    tasks = list(cases(group, seeds))

    def trial(args):
        label, policy, (body, warm, stop) = args
        root = base if policy == "baseline" else ROOT
        if policy != "baseline":
            body = {**body, "access": POLICIES[policy]}
        result = json.loads(
            subprocess.check_output(
                [sys.executable, __file__, "--measure"],
                input=json.dumps([str(root), body, warm, stop]).encode(),
            )
        )
        return {"case": label, "policy": policy, "seed": body.get("seed", 42)}, result

    with (
        ThreadPoolExecutor(workers) as pool,
        gzip.open(folder / f"{group}_series.csv.gz", "wt", newline="") as ts,
        (folder / f"{group}.csv").open("w", newline="") as runs,
        (folder / f"{group}_resources.csv").open("w", newline="") as resources,
    ):
        for i, (key, result) in enumerate(pool.map(trial, tasks)):
            m = result["summary"]
            key["robots"] = m.pop("robots")
            if i == 0:

                def writer(f, row, keys=tuple(key)):
                    w = csv.DictWriter(
                        f, fieldnames=list(keys) + list(row), lineterminator="\n"
                    )
                    w.writeheader()
                    return w

                summary = writer(runs, m)
                times = writer(ts, result["series"][0])
                stations = writer(resources, result["stations"][0])
            summary.writerow(key | m)
            stations.writerows(key | row for row in result["stations"])
            times.writerows(key | row for row in result["series"])
            print(
                group,
                i + 1,
                len(tasks),
                key,
                m["departures"],
                m["backlog_final"],
                m["collisions"],
                round(m["tick_ms"], 2),
                flush=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measure", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument(
        "--groups",
        nargs="+",
        default=["aisle", "demand", "stations", "fleet"],
        choices=["aisle", "demand", "stations", "fleet"],
    )
    args = parser.parse_args()
    if args.measure:
        measure()
    else:
        folder = OUT / "pilot" if args.pilot else OUT
        folder.mkdir(exist_ok=True, parents=True)
        with archived() as base:
            for group in args.groups:
                experiment(
                    group,
                    base,
                    SEEDS[:1] if args.pilot else SEEDS,
                    args.workers,
                    folder,
                )
