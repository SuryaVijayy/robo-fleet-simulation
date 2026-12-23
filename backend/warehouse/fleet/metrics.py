"""Cumulative statistics at logical ticks, independent of playback speed."""

from collections import Counter, defaultdict
from dataclasses import asdict
from math import ceil


def summarize(engine):
    scenario = engine.scenario
    tasks = {
        o.id: {
            **asdict(o),
            "stage": "unreleased",
            "robot": None,
            "assigned": None,
            "picked": None,
            "delivered": None,
            "queue_delay": None,
            "completion": None,
            "reason": None,
        }
        for o in scenario.orders
    }
    robots = {
        r.id: {
            "id": r.id,
            "loaded": 0,
            "empty": 0,
            "recovery": 0,
            "wait": 0,
            "distance": 0,
            "busy": 0,
        }
        for r in scenario.robots
    }
    events = defaultdict(list)
    for e in engine.events:
        events[e.tick].append(e)
    durations = []
    counts = Counter()
    frames = []
    for frame in engine.frames:
        t = frame["tick"]
        for e in events[t]:
            counts[e.kind] += 1
            if not e.task:
                continue
            task = tasks[e.task]
            task["stage"] = "queued" if e.kind == "released" else e.kind
            if e.kind == "failed":
                task["reason"] = e.detail
            if e.kind in ("assigned", "picked", "delivered"):
                task[e.kind] = t
            if e.kind == "assigned":
                task["robot"] = e.robot
                task["queue_delay"] = t - task["release"]
            if e.kind == "delivered":
                task["completion"] = t - task["release"]
                durations.append(task["completion"])
        for r in frame["robots"]:
            stats = robots[r["id"]]
            action = r["action"]
            if action != "idle":
                stats[action] += 1
                stats["busy"] += int(action != "recovery")
                stats["distance"] += int(action != "wait")
            stats["utilization"] = stats["busy"] / t if t else None
        stages = Counter(o["stage"] for o in tasks.values())
        n = len(durations)
        metrics = {
            "delivered": n,
            "failed": stages["failed"],
            "queued": stages["queued"],
            "active": stages["assigned"] + stages["picked"],
            "unreleased": stages["unreleased"],
            "throughput": n / t if t else None,
            "mean": sum(durations) / n if n else None,
            "p95": sorted(durations)[ceil(0.95 * n) - 1] if n else None,
            "utilization": sum(r["busy"] for r in robots.values()) / (t * len(robots))
            if t
            else None,
            **{
                key: sum(r[key] for r in robots.values())
                for key in ("distance", "empty", "loaded", "recovery", "wait")
            },
            **{
                key: counts[key]
                for key in (
                    "deadlock",
                    "stall",
                    "retry",
                    "resolved",
                    "exhausted",
                    "search_limit",
                )
            },
        }
        frames.append({**frame, "metrics": metrics})
    for task in tasks.values():
        if task["stage"] not in ("delivered", "failed"):
            task["reason"] = engine.stop
    return frames, list(robots.values()), list(tasks.values())
