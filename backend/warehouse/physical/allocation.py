from math import dist, isfinite
from time import perf_counter

from ..fleet.matching import match


def allocate(e, idle, jobs):
    cfg = e.s.strategy
    jobs = jobs[: cfg.batch_limit]
    weights = cfg.weights.normalized()
    matrix = []
    for r in idle:
        row = []
        for j in jobs:
            need = e.need(r, r.cell, j)
            if j.kg > r.p.payload_kg or need > r.wh or not isfinite(need):
                e.trace(
                    r,
                    "rejected",
                    order=j.id,
                    reason="payload" if j.kg > r.p.payload_kg else "route or battery",
                )
                row.append(None)
                continue
            eta = e.energy.estimate(
                r.p, r.cell, e.table.headings[r.id], j, objective="time"
            )
            pickup = e.query(
                r.p, r.cell, j.pickup, e.table.headings[r.id], 0, j.pickup_heading
            ).cost(r.p, 0, "time")
            pressure = sum(
                sum(1 for q in e.access.queue.values() if q == p)
                / getattr(getattr(e.services.get(p), "spec", None), "capacity", 1)
                for p in (j.pickup, j.delivery)
            )
            pressure += sum(v for p, v in e.heat.items() if dist(p, j.pickup) < 2)
            age = e.t - j.release
            late = max(0, e.t + eta - j.deadline) if j.deadline is not None else 0
            factors = {
                "throughput": eta / 30,
                "latency": pickup / 15 + 30 / (30 + age),
                "tail": 60 / (60 + age) + eta**2 / 3600,
                "deadline": late / 30 + 1 / (1 + max(0, j.priority)),
                "energy": need / 10,
                "congestion": pressure / 3,
                "availability": need / max(0.001, r.wh),
                "fairness": e.work[r.id] / 10,
            }
            cost = sum(weights[k] * v for k, v in factors.items())
            row.append(round(cost * 1000))
            e.trace(
                r,
                "candidate",
                order=j.id,
                cost=cost,
                factors=factors,
                seconds=eta,
                required_wh=need,
                pressure=pressure,
                late_s=late,
                work=e.work[r.id],
            )
        matrix.append(row)
    start = perf_counter()
    try:
        pairs = match(matrix, start + cfg.solver_ms / 1000)
        e.log("assignment_exact", detail="minimum cost at maximum cardinality")
    except TimeoutError:
        pairs = []
        free = set(range(len(idle)))
        for j in range(len(jobs)):
            i = min(
                (i for i in free if matrix[i][j] is not None),
                key=lambda i: (matrix[i][j], i),
                default=None,
            )
            if i is not None:
                pairs.append((i, j))
                free.remove(i)
        e.log("assignment_fallback", detail="timeout, gap unknown")
    e.solver_ms += (perf_counter() - start) * 1000
    return [(idle[i], jobs[j]) for i, j in pairs]
