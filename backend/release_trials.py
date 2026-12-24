"""Matched Phase 8 and release trials. Launch from backend with a clean checkout."""

import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median
from time import perf_counter

import capacity_profile as archive

OUT = archive.OUT.parent / "release"
BASE = "7fb0a42"
PILOT = [8101, 8102, 8103, 8104]
SHIFT = [9211, 9221, 9231, 9241, 9251]
BASE_CONFIG = {
    "fleet": 6,
    "active": 3,
    "capacity": 2,
    "lanes": 3,
    "rate": 1.1,
    "chargers": 1,
    "battery": 180,
    "mixed": True,
    "access": {"parking": "stay"},
    "strategy": {"lane_admission": True},
}
ZONES = [
    {"vertices": [(13, y - 0.8), (15, y - 0.8), (15, y + 0.8), (13, y + 0.8)]}
    for y in (4, 6, 8)
]


def trial(root, config, seed, shift, gate, inspect_at=0):
    sys.path.insert(0, root)
    from warehouse.decision.economics import Prices
    from warehouse.lab.design import Design, build
    from warehouse.lab.runner import digest
    from warehouse.operations.demand import orders, stream
    from warehouse.operations.model import Spike
    from warehouse.physical import engine
    from warehouse.physical.layout import Job, Layout

    assert Path(engine.__file__).resolve().is_relative_to(root)
    warm, observe, drain = (900, 28800, 900) if shift else (60, 600, 180)
    d = Design(**config, seed=seed)
    initial = build(d).model_dump(mode="json", exclude_defaults=True)
    if gate:
        initial["intersections"] = ZONES
    for r in initial["robots"]:
        r["profile"].update(mtbf_s=3600 if shift else 260, mttr_s=45)
    layout = Layout.model_validate(initial)
    stop = warm + observe
    demand = layout.demand.model_copy(
        update={
            "spikes": [
                Spike(
                    start=warm + observe * a // 8,
                    end=warm + observe * b // 8,
                    multiplier=m,
                )
                for a, b, m in [(1, 2, 2), (3, 4, 0), (6, 7, 1.5)]
            ]
        }
    )
    # Only this offline driver expands the horizon. Keep public replay limits.
    schedule = layout.model_copy(
        update={"ticks": stop, "orders": None, "demand": demand}
    )
    jobs = orders(schedule, locations=(), order_type=Job)
    kg = stream(seed, "cargo")
    for j in jobs:
        j.kg = kg.choice([5, 15, 35])
        j.deadline = j.release + 120
        if d.paired_lanes:
            j.delivery = (j.delivery[0], j.pickup[1])
    s = schedule.model_copy(update={"orders": jobs, "ticks": stop + drain})
    t0 = perf_counter()
    e = engine.Engine(s, True)
    stats = Counter()
    log = []
    cursor = 0
    done = 0
    energy = 0
    for tick in range(s.ticks):
        if inspect_at and tick == inspect_at - 1:
            e.diagnostics = []
        f = e.step()
        if tick + 1 == inspect_at:
            return {
                "time": inspect_at,
                "delivered": len(e.delivered),
                "robots": [
                    {
                        k: r.get(k)
                        for k in (
                            "id",
                            "state",
                            "cell",
                            "end",
                            "task",
                            "after_wh",
                            "blockers",
                            "heading",
                        )
                    }
                    for r in f["robots"]
                ],
                "diagnostics": e.diagnostics,
            }
        e.frames.pop()
        obs = warm <= tick < stop
        stats["collisions"] += f["collisions"]
        for x in e.events[cursor:]:
            done += x["kind"] == "delivered"
            if obs:
                stats["event_" + x["kind"]] += 1
        cursor = len(e.events)
        if obs:
            stats["active"] += len(f["active"])
            moving = sum(
                e.bots[k].loaded and m.sample(e.now).speed > 0
                for k, m in e.table.moves.items()
            )
            stats["peak"] = max(stats["peak"], moving)
            stats["parallel"] += moving > 2
            for r in f["robots"]:
                stats[r["state"]] += 1
                energy += r["energy"]
                stats["busy"] += r["task"] is not None and r["state"] != "failed"
        if (
            tick + 1 in [warm, stop, s.ticks]
            or (tick + 1 - warm) % (observe // 8) == 0
            and obs
        ):
            rel = sum(j.release <= tick for j in jobs)
            log.append(
                {
                    "t": tick + 1,
                    "done": done,
                    "backlog": rel - done,
                    "released": rel,
                    "energy_wh": energy,
                }
            )
    cohort = [j for j in jobs if warm <= j.release < stop]
    durations = sorted(
        e.delivered[j.id] - j.release for j in cohort if j.id in e.delivered
    )
    n = len(durations)
    q = len(cohort)
    count = log[-2]["done"] - log[0]["done"]
    denom = d.fleet * observe
    cost, _ = Prices().evaluate(
        d.model_dump(), {"energy_wh": energy, "ticks": observe, "total_done": count}
    )
    m = {
        "arrivals": q,
        "departures": count,
        "throughput_h": count * 3600 / observe,
        "completion": n / q if q else None,
        "on_time": sum(x <= 120 for x in durations) / q if q else None,
        "mean_s": sum(durations) / n if n else None,
        "median_s": median(durations) if n else None,
        "p95_s": durations[(95 * n - 1) // 100] if n else None,
        "backlog_end": log[-2]["backlog"],
        "backlog_final": log[-1]["backlog"],
        "growth_h": (q - count) * 3600 / observe,
        "fleet": d.fleet,
        "active_mean": stats["active"] / observe,
        "peak_loaded": stats["peak"],
        "parallel_s": stats["parallel"],
        "availability": 1 - stats["failed"] / denom,
        "utilization": stats["busy"] / denom,
        "charge_s": stats["charging"],
        "charge_queue_s": stats["charge_queue"],
        "intersection_s": stats["intersection_wait"],
        "routing_s": stats["blocked"],
        "station_s": stats["service_queue"] + stats["access_wait"],
        "failures": stats["event_failure"],
        "deadlocks": stats["event_deadlock"],
        "starvation": stats["event_starvation"],
        "recoveries": stats["event_recovery_success"],
        "energy_wh": energy,
        "cost_order": cost["cost_order"],
        "cost_h": cost["cost_h"],
        "collisions": stats["collisions"],
        "min_gap": e.clearance,
        "wall_s": perf_counter() - t0,
    }
    return {
        "metrics": m,
        "series": log,
        "states": stats,
        "orders_hash": digest([j.model_dump() for j in jobs]),
    }


def invoke(args):
    root, name, config, seed, shift, gate = args
    meta = {
        "case": name,
        "config": config,
        "seed": seed,
        "shift": shift,
        "gate": gate,
        "engine": BASE if root != archive.ROOT else "release",
    }
    try:
        r = subprocess.run(
            [sys.executable, __file__, "worker", str(root)],
            input=json.dumps([config, seed, shift, gate]),
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        result = (
            json.loads(r.stdout) if not r.returncode else {"error": r.stderr[-750:]}
        )
    except subprocess.TimeoutExpired:
        result = {"error": "300 s limit"}
    print(
        name,
        seed,
        result.get("error", result.get("metrics", {}).get("departures")),
        flush=True,
    )
    return meta | result


def main(shift, docks=False):
    from warehouse.lab.runner import digest, save, summary
    from warehouse.operations.results import estimate

    archive.BASE = BASE
    OUT.mkdir(exist_ok=True)
    name = "shift" if shift else "pilot"
    with archive.archived() as old, ThreadPoolExecutor(4) as pool:
        cases = {
            "archive": (old, {}, False),
            "gate": (archive.ROOT, {}, True),
            "two": (archive.ROOT, {"fleet": 4, "active": 2}, True),
            "regional": (archive.ROOT, {"paired_lanes": True}, True),
        }
        if not shift:
            cases.update(
                road=(archive.ROOT, {"placement": "corridor"}, True),
                one=(archive.ROOT, {"capacity": 1}, True),
                eight=(archive.ROOT, {"fleet": 8, "active": 4}, True),
                docks=(archive.ROOT, {"chargers": 2}, True),
            )
        if docks:
            name = "dock_probe"
            cases = {"docks": (archive.ROOT, {"chargers": 2}, True)}
        tasks = [
            (root, k, BASE_CONFIG | patch, s, shift, g)
            for s in (SHIFT[:4] if docks else SHIFT if shift else PILOT)
            for k, (root, patch, g) in cases.items()
        ]
        results = list(pool.map(invoke, tasks))
    if docks:
        results += [
            x
            for x in json.loads((OUT / "shift.json").read_text())["runs"]
            if x["case"] == "gate" and x["seed"] in SHIFT[:4]
        ]
    for x in results:
        x["config_hash"] = digest(x["config"])
    groups = summary(results)
    base = {
        x["seed"]: x
        for x in results
        if x["case"] == ("gate" if docks else "archive") and "metrics" in x
    }
    for group in groups:
        pairs = [
            (base[x["seed"]], x)
            for x in results
            if x["case"] == group["case"] and x["seed"] in base and "metrics" in x
        ]
        if pairs:
            group["same_orders"] = all(
                b["orders_hash"] == x["orders_hash"] for b, x in pairs
            )
            group["delta"] = {
                k: estimate(
                    [
                        x["metrics"][k] - b["metrics"][k]
                        for b, x in pairs
                        if None not in (x["metrics"][k], b["metrics"][k])
                    ]
                )
                for k in pairs[0][0]["metrics"]
            }
    save(OUT / (name + ".json"), {"groups": groups, "runs": results})


if __name__ == "__main__":
    if sys.argv[1] == "inspect":
        from warehouse.lab.runner import save

        samples = {}
        for case, seed, full, tick in [
            ("gate", 9231, True, 6000),
            ("road", 8101, False, 500),
        ]:
            cfg = BASE_CONFIG | ({"placement": "corridor"} if case == "road" else {})
            samples[case] = {
                "seed": seed,
                "config": cfg,
                **trial(str(archive.ROOT), cfg, seed, full, True, tick),
            }
        save(OUT / "snapshots.json", samples)
    elif sys.argv[1] == "worker":
        print(json.dumps(trial(sys.argv[2], *json.load(sys.stdin)), allow_nan=False))
    else:
        main(sys.argv[1] in ("shift", "docks"), sys.argv[1] == "docks")
