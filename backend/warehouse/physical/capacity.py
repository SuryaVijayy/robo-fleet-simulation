"""Read-only accounting shared by the live engine and historical experiments."""

from collections import Counter
from math import ceil
from statistics import mean

DELAYS = ("routing", "workstation", "charging", "staging", "recovery")


def capture(engine, frame):
    for row in frame["robots"]:
        if hasattr(engine, "access") and engine.access.policy.admission != "arrival":
            row["access_queued"] = row["id"] in engine.access.queue
        row["blockers"] = [c["robot"] for c in engine.intents.get(row["id"], ())]


def analyze(engine, warm=0, stop=None, *, stream=None):
    """Observe intervals [warm, stop), then follow that release cohort through drain."""
    frames = engine.frames if stream is None else stream
    length = len(engine.frames) if stream is None else engine.s.ticks
    stop = length if stop is None else stop
    if not 0 <= warm < stop <= length:
        raise ValueError("Invalid observation window")
    jobs = {o.id: o for o in engine.orders}
    stations = {}
    limits = {}
    for i, station in enumerate(engine.s.services):
        name = f"S{i + 1}"
        limits[name] = station.capacity
        for p in station.cells:
            stations[p] = name
    for job in jobs.values():
        for p in (job.pickup, job.delivery):
            if p not in stations:
                stations[p] = f"@{p[0]:g},{p[1]:g}"
                limits[stations[p]] = 1
    totals = {k: Counter() for k in limits}
    arrivals = set()
    delays = Counter()
    series = []
    cursor = released = done = 0
    for frame in frames:
        tick = frame["tick"]
        observed = warm <= tick < stop
        counts = Counter()
        active = Counter()
        waits = Counter()
        present = set()
        rows = {r["id"]: r for r in frame["robots"]}
        for row in rows.values():
            state = row["state"]
            job = jobs.get(row["task"])
            key = (row["task"], row["loaded"])
            target = (job.delivery if row["loaded"] else job.pickup) if job else None
            station = stations.get(target)
            if state in ("loading", "unloading", "service_queue") and station:
                present.add(key)
                if state != "service_queue":
                    active[station] += 1
            cause = None
            if state in ("blocked_charger", "charge_queue"):
                cause = "charging"
            elif state in ("stage_blocked", "park_blocked"):
                cause = "staging"
            elif state in ("yield_hold", "yielding"):
                cause = "recovery"
            elif state in ("service_queue", "access_wait", "staged", "staging"):
                cause = "workstation"
            elif state == "blocked":
                blockers = [rows[b] for b in row.get("blockers", ())]
                if any(
                    b["state"] in ("parking", "staged", "staging") for b in blockers
                ):
                    cause = "staging"
                elif any(b["state"] in ("charging", "to_charger") for b in blockers):
                    cause = "charging"
                elif any(target in (b["cell"], b["move"]) for b in blockers):
                    cause = "workstation"
                else:
                    cause = "routing"
            if cause:
                counts[cause] += 1
            if (cause == "workstation" or row.get("access_queued")) and station:
                waits[station] += 1
        for event in engine.events[cursor : frame["event_count"]]:
            kind = event["kind"]
            released += kind == "released"
            done += kind == "delivered"
            if kind in ("picked", "delivered"):
                key = (event["task"], kind == "delivered")
                present.add(key)
                if observed:
                    job = jobs[key[0]]
                    station = stations[job.delivery if key[1] else job.pickup]
                    totals[station]["visits"] += 1
        cursor = frame["event_count"]
        for key in present - arrivals:
            job = jobs[key[0]]
            if observed:
                totals[stations[job.delivery if key[1] else job.pickup]][
                    "arrivals"
                ] += 1
        arrivals.update(present)
        if observed:
            delays.update(counts)
            for name, n in active.items():
                totals[name]["busy"] += n
            for name, n in waits.items():
                totals[name]["wait"] += n
                totals[name]["peak"] = max(totals[name]["peak"], n)
        series.append(
            {
                "second": tick + 1,
                "backlog": released - done,
                "unassigned": frame["queued"],
                "released": released,
                "done": done,
                "station_queue": sum(waits.values()),
                "in_service": sum(active.values()),
                "charge_queue": frame["charging_queue"],
                **{key: counts[key] for key in DELAYS},
            }
        )
    initial = series[warm - 1] if warm else Counter()
    end = series[stop - 1]
    cohort = [j for j in jobs.values() if warm <= j.release < stop]
    durations = sorted(
        engine.delivered[j.id] - j.release for j in cohort if j.id in engine.delivered
    )
    span = stop - warm
    drain = next(
        (r["second"] - stop for r in series[stop - 1 :] if r["backlog"] == 0), None
    )
    summary = {
        "arrivals": len(cohort),
        "departures": end["done"] - initial["done"],
        "throughput_h": (end["done"] - initial["done"]) * 3600 / span,
        "backlog_start": initial["backlog"],
        "backlog_stop": end["backlog"],
        "growth_h": (end["backlog"] - initial["backlog"]) * 3600 / span,
        "backlog_final": series[-1]["backlog"],
        "clear_s": drain,
        "completed": len(durations),
        "completion": len(durations) / len(cohort) if cohort else None,
        "mean_s": mean(durations) if durations else None,
        "p95_s": durations[ceil(0.95 * len(durations)) - 1] if durations else None,
        "utilization": sum(t["busy"] for t in totals.values())
        / (span * sum(limits.values()))
        if limits
        else None,
        "mean_queue": sum(t["wait"] for t in totals.values()) / span,
        **{key + "_s": delays[key] for key in DELAYS},
    }
    resources = [
        {
            "station": name,
            "capacity": limits[name],
            "arrivals": t["arrivals"],
            "visits": t["visits"],
            "service_s": t["busy"],
            "access_delay_s": t["wait"],
            "mean_queue": t["wait"] / span,
            "peak_queue": t["peak"],
            "utilization": t["busy"] / (span * limits[name]),
        }
        for name, t in totals.items()
    ]
    return {"summary": summary, "stations": resources, "series": series}
