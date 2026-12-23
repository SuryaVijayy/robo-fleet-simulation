"""Chain feasible arrival headings, payloads and a charger return in dispatch estimates."""

from functools import lru_cache
from math import inf
from typing import NamedTuple


class Work(NamedTuple):
    pickup: tuple
    delivery: tuple
    pickup_heading: float | None
    delivery_heading: float | None
    kg: float
    load: int
    unload: int


def mass(r):
    return r.job.kg if r.loaded and r.job else 0


def terminal(job, loaded):
    return job.delivery_heading if loaded else job.pickup_heading


def allowance(m, p, kg):
    # Upper bound on base power at slow realization and motion work at full speed.
    if p.motion == "ideal":
        return m.energy(p, kg) / (1 - p.variability)
    return m.energy(p, kg) + p.idle_wh_s * m.duration * p.variability / (
        1 - p.variability
    )


class Budget:
    def __init__(self, engine, s):
        self.engine = engine
        self.berths = [b for station in s.chargers for b in station.cells]

        self.cached = lru_cache(maxsize=8192)(self._estimate)

    def estimate(
        self,
        p,
        cell,
        yaw,
        job=None,
        loaded=False,
        service=None,
        *,
        objective=None,
        dock=None,
    ):
        # Job identity, release time and priority do not enter this static estimate.
        key = (
            Work(
                job.pickup,
                job.delivery,
                job.pickup_heading,
                job.delivery_heading,
                job.kg,
                job.load,
                job.unload,
            )
            if job
            else None
        )
        return self.cached(
            p, cell, yaw, key, loaded, service, objective=objective, dock=dock
        )

    def _estimate(
        self,
        p,
        cell,
        yaw,
        job=None,
        loaded=False,
        service=None,
        *,
        objective=None,
        dock=None,
    ):
        total = 0
        if job:
            for cargo in [True] if loaded else [False, True]:
                kg = job.kg if cargo else 0
                target = job.delivery if cargo else job.pickup
                route = self.engine.query(
                    p, cell, target, yaw, kg, terminal(job, cargo)
                )
                if route.status != "found":
                    return inf
                duration = (
                    service
                    if service is not None and loaded == cargo
                    else job.unload
                    if cargo
                    else job.load
                )
                if objective:
                    total += route.cost(p, kg, objective) + duration * (
                        1 if objective == "time" else p.idle_wh_s
                    )
                else:
                    total += (
                        sum(allowance(m, p, kg) for m in route.legs)
                        + duration * p.idle_wh_s
                    )
                cell = target
                if route.legs:
                    yaw = route.legs[-1].heading
        if objective:
            return total
        costs = []
        for b in [dock] if dock else self.berths:
            route = self.engine.query(p, cell, b, yaw, 0, None)
            if route.status == "found":
                costs.append(sum(allowance(m, p, 0) for m in route.legs))
        return total + min(costs, default=inf)
