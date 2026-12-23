import json
from collections import Counter
from math import ceil, sqrt
from pathlib import Path
from statistics import mean, median, stdev
from time import perf_counter

from pydantic import Field, StrictInt

from ..fleet.export import csv_text
from .engine import Engine
from .model import Scenario, Spec


def metrics(engine):
    for frame in metric_frames(engine, engine.frames):
        last = frame["metrics"]
    return last


def metric_frames(engine, frames):
    cursor = 0
    released = {o.id: o.release for o in engine.orders}
    durations = []
    stats = Counter()
    n = len(engine.bots)
    s = engine.s
    for f in frames:
        t = f["tick"]
        elapsed = t + 1
        for event in engine.events[cursor : f["event_count"]]:
            stats[event["kind"]] += 1
            if event["kind"] == "delivered":
                durations.append(event["tick"] - released[event["task"]])
        cursor = f["event_count"]
        occupied = Counter()
        for row in f["robots"]:
            stats[row["state"]] += 1
            stats["energy"] += row["energy"]
            stats["busy"] += int(row["task"] is not None and row["state"] != "failed")
            stats["travel"] += row.get(
                "distance_m", int(row["cell"] != row["end"]) * s.cell_m
            )
            stats["operating"] += int(
                (row["task"] is not None or row["move"] is not None)
                and row["state"] != "failed"
            )
            for cell in {row["cell"], row["move"]} - {None}:
                occupied[cell] += 1
        stats["conflicts"] += f.get(
            "collisions", sum(v * (v - 1) // 2 for v in occupied.values())
        )
        total = n * elapsed
        count = len(durations)
        stats["qsum"] += f["charging_queue"]
        stats["qmax"] = max(stats["qmax"], f["charging_queue"])
        f["metrics"] = {
            "seconds": elapsed,
            "generated": stats["released"],
            "completed": count,
            "outstanding": stats["released"] - count,
            "queued": f["queued"],
            "orders_per_hour": count * 3600 / elapsed,
            "mean_s": mean(durations) if count else None,
            "median_s": median(durations) if count else None,
            "p95_s": sorted(durations)[ceil(0.95 * count) - 1] if count else None,
            "utilization": stats["busy"] / total,
            "distance_m": stats["travel"],
            "energy_wh": stats["energy"],
            "wh_per_order": stats["energy"] / count if count else None,
            "charge_queue": f["charging_queue"],
            "mean_charge_queue": stats["qsum"] / elapsed,
            "peak_charge_queue": stats["qmax"],
            "charge_wait_s": stats["charge_queue"],
            "charging_s": stats["charging"],
            "service_wait_s": stats["service_queue"],
            "failures": stats["failure"],
            "failures_per_operating_hour": stats["failure"] * 3600 / stats["operating"]
            if stats["operating"]
            else None,
            "downtime_s": stats["failed"],
            "availability": 1 - stats["failed"] / total,
            "congestion_s": stats["blocked"]
            + stats["blocked_charger"]
            + stats["yield_hold"],
            "collisions": stats["conflicts"],
            "deadlocks": stats["deadlock"],
            "stalls": stats["stall"],
        }
        yield f


def run(s):
    start = perf_counter()
    engine = Engine(s).run()
    result = metrics(engine)
    return {
        "version": "3.0",
        "inputs": s.model_dump(mode="json"),
        "orders": [o.model_dump() for o in engine.orders],
        "frames": engine.frames,
        "events": engine.events,
        "metrics": result,
        "wall_ms": (perf_counter() - start) * 1000,
    }


class Batch(Spec):
    scenarios: dict[str, Scenario] = Field(min_length=1, max_length=12)
    seeds: list[StrictInt] = Field(min_length=1, max_length=100)


# Two-sided 95% Student t critical values by degrees of freedom.
T95 = (
    0,
    12.706,
    4.303,
    3.182,
    2.776,
    2.571,
    2.447,
    2.365,
    2.306,
    2.262,
    2.228,
    2.201,
    2.179,
    2.160,
    2.145,
    2.131,
    2.120,
    2.110,
    2.101,
    2.093,
    2.086,
    2.080,
    2.074,
    2.069,
    2.064,
    2.060,
    2.056,
    2.052,
    2.048,
    2.045,
    2.042,
)


def estimate(values):
    sample = [x for x in values if x is not None]
    n = len(sample)
    m = mean(sample) if n else None
    sd = stdev(sample) if n > 1 else None
    half = T95[min(n - 1, 30)] * sd / sqrt(n) if sd is not None else None
    return {
        "n": n,
        "mean": m,
        "sd": sd,
        "low95": m - half if half is not None else None,
        "high95": m + half if half is not None else None,
    }


def batch(b, runner=run):
    if len(set(b.seeds)) != len(b.seeds):
        raise ValueError("Seeds must be distinct")
    rows = []
    aggregates = []
    for name, s in b.scenarios.items():
        group = []
        for seed in b.seeds:
            data = runner(s.model_copy(update={"seed": seed}))
            group.append(
                dict(
                    scenario=name,
                    seed=seed,
                    policy=s.policy,
                    robots=len(s.robots),
                    wall_ms=data["wall_ms"],
                    **data["metrics"],
                )
            )
            keys = list(data["metrics"]) + ["wall_ms"]
            del data
        rows.extend(group)
        aggregates.extend(
            dict(scenario=name, metric=k, **estimate([r[k] for r in group]))
            for k in keys
        )
    return {
        "version": "3.0",
        "inputs": b.model_dump(mode="json"),
        "runs": rows,
        "summary": aggregates,
    }


def exports(data):
    if "runs" in data:
        return {k: csv_text(data[k]) for k in ("runs", "summary")}
    return {
        **{
            k: csv_text(data["capacity"][k])
            for k in ("series", "stations")
            if data.get("capacity", {}).get(k)
        },
        "metrics": csv_text([dict(**data["metrics"], wall_ms=data["wall_ms"])]),
        "ticks": csv_text([f["metrics"] for f in data["frames"]]),
        "events": csv_text(data["events"])
        if data["events"]
        else "tick,kind,robot,task,detail\n",
    }


def save(data, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "results.json").write_text(json.dumps(data), encoding="utf8")
    for name, text in exports(data).items():
        (folder / f"{name}.csv").write_bytes(text.encode())
