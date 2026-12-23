"""Paired finite-motion study. Run from backend with the project interpreter."""

import csv
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

import capacity_profile as archive
from capacity_benchmark import SEEDS, SIZES, warehouse

OUT = archive.OUT.parent / "intelligence"
BASE = "96cbb6c"


def measure(root, body, warm, stop, deadlines):
    sys.path.insert(0, root)
    from warehouse.operations.results import metrics
    from warehouse.physical import engine
    from warehouse.physical.capacity import analyze
    from warehouse.physical.layout import Layout

    assert Path(engine.__file__).resolve().is_relative_to(root)
    s = Layout.model_validate(body)
    start = perf_counter()
    e = engine.Engine(s, True)
    empty = 0
    execute_interval = e.execute_interval

    def sample(frame):
        nonlocal empty
        if warm <= e.t < stop:
            empty += sum(e.bots[k].cell != v for k, v in e.access.grants.items())
        execute_interval(frame)

    e.execute_interval = sample
    e.run()
    ms = (perf_counter() - start) * 1000 / s.ticks
    a = analyze(e, warm, stop)
    m = a["summary"]
    events = Counter(x["kind"] for x in e.events)
    stats = metrics(e)
    cohort = [j for j in e.orders if warm <= j.release < stop]
    m.update(
        warm=warm,
        stop=stop,
        ticks=s.ticks,
        robots=len(s.robots),
        empty_s=empty,
        access_delay_s=sum(x["access_delay_s"] for x in a["stations"]),
        recovery_rate=events["recovery_success"] / events["recovery_attempt"]
        if events["recovery_attempt"]
        else None,
        service_s=sum(x["service_s"] for x in a["stations"]),
        cleared=int(m["clear_s"] is not None),
        on_time=sum(
            e.delivered.get(j.id, float("inf")) <= deadlines[j.id] for j in cohort
        )
        / len(cohort)
        if cohort
        else None,
        ms_tick=ms,
        solver_ms=getattr(e, "solver_ms", 0),
        replans=e.replans,
        min_gap=e.clearance,
        fleet_busy=stats["utilization"],
        charging_busy_s=stats["charging_s"],
        **{k: stats[k] for k in ["wh_per_order", "collisions", "failures"]},
        **{
            k: events[k]
            for k in [
                "recovery_attempt",
                "recovery_success",
                "starvation",
                "deadlock",
                "grant_expired",
                "grant_reassigned",
                "assignment_fallback",
            ]
        },
    )
    return m


def cases(seeds=SEEDS):
    for seed in seeds:
        for case, rate in [
            ("low", 1),
            ("medium", 4),
            ("overload", 12),
            ("mixed", 4),
            ("idle", 4),
        ]:
            body, w, stop = warehouse(
                rate, seed, placement="central" if case == "mixed" else "split"
            )
            if case == "mixed":
                for i, u in enumerate(body["robots"]):
                    u["profile"].update(
                        capacity_wh=55, motion="omni" if i == 1 else "differential"
                    )
                body["robots"][0]["failures"] = [240]
                for i in range(10):
                    body["orders"].append(
                        dict(
                            body["orders"][0],
                            release=220 + i * 3,
                            id=f"urgent{i}",
                            priority=4,
                        )
                    )
            if case == "idle":
                for i, y in enumerate([3, 6, 9]):
                    body["robots"].append(
                        dict(body["robots"][0], id=f"P{i}", cell=[7, y])
                    )
            variants = {
                "medium": [
                    "replica",
                    "fixed",
                    "eta",
                    "progress",
                    "optimize",
                    "traffic",
                    "reservation",
                    "rotate",
                    "urgent",
                ],
                "idle": ["parking", "dynamic"],
                "mixed": ["predictive", "optimize"],
            }.get(case, [])
            yield case, body, w, stop, ["baseline", *variants, "bundle"]
        for density in ["dense", "sparse"]:
            for n in SIZES:
                yield (
                    f"{density}{n}",
                    *warehouse(12, seed, density=density, size=n),
                    ["baseline", "bundle"],
                )


def inputs(case, body, variant):
    data = json.loads(json.dumps(body))
    deadlines = {
        j["id"]: j.get("release", 0) + (45 if j.get("priority") else 120)
        for j in data["orders"]
    }
    access = data["access"] = {"admission": "scheduled", "parking": "clear"}
    if case == "idle":
        access.update(parking_positions=[[x, y] for x in (2, 7, 13) for y in (1, 12)])
    if variant != "baseline":
        for j in data["orders"]:
            j["deadline"] = deadlines[j["id"]]
        cfg = data["strategy"] = {}
        if variant in ("fixed", "eta", "progress"):
            access["admission"] = variant
        if variant in ("traffic", "reservation"):
            cfg["routing"] = variant
        if variant in ("rotate", "urgent"):
            cfg["coordination"] = variant
        if variant in ("bundle", "optimize"):
            cfg.update(optimize=True, batch_limit=8)
        if variant in ("bundle", "predictive"):
            cfg["predictive"] = True
        if variant in ("bundle", "parking"):
            cfg["smart_parking"] = case == "idle"
        if variant in ("bundle", "dynamic"):
            cfg.update(dynamic=True, minimum=2, maximum=3 if case == "idle" else 4)
        if variant == "bundle":
            access["admission"] = "progress"
            cfg.update(routing="traffic", coordination="urgent")
    return data, deadlines


def execute(args):
    case, body, w, stop, v, root = args
    data, d = inputs(case, body, v)
    result = subprocess.check_output(
        [sys.executable, __file__, "worker", str(root)],
        input=json.dumps([data, w, stop, d]),
        text=True,
    )
    print(case, v, body["seed"], flush=True)
    return dict(case=case, variant=v, seed=body["seed"], **json.loads(result))


def write(name, rows):
    with (OUT / name).open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows):
    from warehouse.operations.results import estimate

    base = {(r["case"], r["seed"]): r for r in rows if r["variant"] == "baseline"}
    result = []
    for case, v in sorted({(r["case"], r["variant"]) for r in rows}):
        if v == "baseline":
            continue
        group = [
            (base[case, r["seed"]], r)
            for r in rows
            if (r["case"], r["variant"]) == (case, v)
        ]
        for key in list(rows[0])[3:]:
            pairs = [(b[key], r[key]) for b, r in group if None not in (b[key], r[key])]
            result.append(
                dict(
                    case=case,
                    variant=v,
                    metric=key,
                    control=estimate([x for x, y in pairs])["mean"],
                    policy=estimate([y for x, y in pairs])["mean"],
                    **estimate([y - x for x, y in pairs]),
                )
            )
    return result


if __name__ == "__main__":
    if sys.argv[1:2] == ["worker"]:
        print(json.dumps(measure(sys.argv[2], *json.load(sys.stdin)), allow_nan=False))
    else:
        OUT.mkdir(parents=True, exist_ok=True)
        archive.BASE = BASE
        with archive.archived() as old, ThreadPoolExecutor(6) as pool:
            jobs = [
                (c, b, w, s, v, old if v == "baseline" else archive.ROOT)
                for c, b, w, s, vs in cases()
                for v in vs
            ]
            rows = list(pool.map(execute, jobs))
        controls = {
            r["seed"]: r
            for r in rows
            if r["case"] == "medium" and r["variant"] == "baseline"
        }
        for row in rows:
            if row["variant"] == "replica":
                for k, value in row.items():
                    if k not in ("variant", "ms_tick"):
                        assert controls[row["seed"]][k] == value, (row["seed"], k)
        write("runs.csv", rows)
        write("paired.csv", summarize(rows))
