"""Queue estimates use current deficits. Travel and future arrivals are uncertain."""

from math import inf


def choose(e, r):
    alternatives = []
    for i, pool in enumerate(e.chargers):
        seconds = (
            sum(
                (e.bots[k].p.capacity_wh - e.bots[k].wh) / e.bots[k].p.charge_wh_s
                for k in [*pool.queue, *pool.grants]
            )
            / pool.spec.capacity
        )
        travel = min(
            (
                e.query(r.p, r.cell, p, e.table.headings[r.id], 0, None).cost(
                    r.p, 0, "time"
                )
                for p in pool.spec.cells
                if e.charger_cost(r, p) <= r.wh + 1e-8
            ),
            default=inf,
        )
        if travel < inf:
            alternatives.append((travel + seconds, i, seconds))
    if alternatives:
        total, i, delay = min(alternatives)
        r.pool = e.chargers[i]
        r.pool.request(r.id)
        e.trace(r, "charge_forecast", wait_s=delay, total_s=total)
        e.log("charge_requested", r)
    else:
        e.log("stranded", r)


def review(e):
    for r in e.bots.values():
        if (
            r.job
            and not r.loaded
            and not r.down
            and r.id not in e.table.moves
            and r.service is None
            and e.reserve(r, r.cell) > r.wh + 1e-8
        ):
            e.release(r)
            e.queue[r.job.id] = r.job
            e.log("energy_requeued", r, r.job)
            r.job = None
            e.pending.pop(r.id, None)


def stagger(e):
    for r in sorted(e.bots.values(), key=lambda r: (r.wh / r.p.capacity_wh, r.id)):
        if (
            r.pool
            or r.job
            or r.down
            or r.id in e.table.moves
            or r.id in e.coordinator.lease
        ):
            continue
        if r.wh >= e.s.opportunity * r.p.capacity_wh:
            continue
        potential = min(
            (
                e.need(r, r.cell, j)
                for j in list(e.queue.values())[:10]
                if j.kg <= r.p.payload_kg
            ),
            default=0,
        )
        if not e.queue or potential > r.wh:
            e.request_charge(r)
