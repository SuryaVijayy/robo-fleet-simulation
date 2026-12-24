"""One tick at a time through the same accounting and independent auditor."""

import gzip
import json
import resource
import sys
from collections import Counter
from contextlib import nullcontext
from time import perf_counter

from ..operations.results import metric_frames
from ..physical.capacity import analyze
from ..physical.engine import Engine
from .design import Design, build


def measure(job, path):
    start = perf_counter()
    d = Design(**job["config"], seed=job["seed"])
    s = build(d)
    mode = job["mode"]
    e = Engine(s, True, diagnostics=mode == "full")
    trace = path.with_suffix(".jsonl.gz")
    tmp = path.with_suffix(".partial")
    counters = Counter()
    stop = d.warm + d.observe

    def frames():
        while e.t < s.ticks:
            e.record_frame = mode == "full" or (
                mode == "sampled" and (e.t % job["every"] == 0 or e.t == s.ticks - 1)
            )
            f = e.step()
            e.frames.pop()
            yield f

    with (
        gzip.open(tmp, "wt", compresslevel=2)
        if mode != "metrics"
        else nullcontext() as out
    ):

        def emit(obj):
            print(json.dumps(obj, separators=(",", ":"), allow_nan=False), file=out)

        if out:
            emit({"job": job, "layout": s.model_dump(mode="json")})

        def observed():
            cursor = 0
            for f in metric_frames(e, frames()):
                counters.update(
                    {
                        "empty_s": sum(g["empty"] for g in f["grants"]),
                        "active_s": len(f["active"]),
                    }
                )
                if out:
                    if e.record_frame:
                        emit({"frame": f})
                    if f["event_count"] > cursor:
                        emit({"events": e.events[cursor : f["event_count"]]})
                    cursor = f["event_count"]
                    if e.diagnostics:
                        emit({"diagnostics": e.diagnostics})
                        e.diagnostics.clear()
                if d.warm <= f["tick"] < stop:
                    moving = sum(
                        r["loaded"]
                        and r["id"] in e.table.moves
                        and e.table.moves[r["id"]].sample(e.now).speed > 0
                        for r in f["robots"]
                    )
                    counters["peak_loaded"] = max(counters["peak_loaded"], moving)
                    counters["parallel_s"] += int(moving > 2)
                    counters["idle_edges"] += sum(
                        e.bots[b].job is None and b not in e.table.moves
                        for r in f["robots"]
                        for b in r.get("blockers", ())
                    )
                counters["last"] = f["metrics"]
                yield f

        report = analyze(e, d.warm, stop, stream=observed())
    if out:
        tmp.replace(trace)
    stats = counters.pop("last")
    elapsed = perf_counter() - start
    events = Counter(x["kind"] for x in e.events)
    jobs = [o for o in e.orders if d.warm <= o.release < stop]
    m = report["summary"]
    m.update(
        peak_loaded=counters["peak_loaded"],
        parallel_s=counters["parallel_s"],
        idle_edges=counters["idle_edges"],
        downtime_s=stats["downtime_s"],
        energy_wh=stats["energy_wh"],
        ticks=s.ticks,
        total_done=stats["completed"],
        fleet_busy=stats["utilization"],
        charger_busy=stats["charging_s"]
        / (s.ticks * sum(p.capacity for p in s.chargers)),
        collisions=stats["collisions"],
        min_gap=e.clearance,
        wh_per_order=stats["wh_per_order"],
        on_time=sum(e.delivered.get(o.id, float("inf")) <= o.deadline for o in jobs)
        / len(jobs)
        if jobs
        else None,
        active_mean=counters["active_s"] / s.ticks,
        empty_s=counters["empty_s"],
        replans=e.replans,
        **{
            k: events[k]
            for k in [
                "recovery_attempt",
                "recovery_success",
                "recovery_timeout",
                "deadlock",
                "starvation",
                "failure",
                "grant_expired",
            ]
        },
        ms_tick=elapsed * 1000 / s.ticks,
        planning_ms_tick=e.planning_ms / s.ticks,
        speed=s.ticks / elapsed,
        peak_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        / (1024**2 if sys.platform == "darwin" else 1024),
        trace_bytes=trace.stat().st_size if out else 0,
    )
    return {"metrics": m}
