from collections import deque
from math import ceil, inf

from .demand import stream


class Pool:
    """FCFS servers. A charging grant includes exclusive use of a berth."""

    def __init__(self, spec):
        self.spec = spec
        self.queue = []
        self.grants = {}

    def request(self, rid):
        if rid not in self.queue and rid not in self.grants:
            self.queue.append(rid)

    def release(self, rid):
        if rid in self.queue:
            self.queue.remove(rid)
        self.grants.pop(rid, None)

    def admit(self, choose):
        while self.queue and len(self.grants) < self.spec.capacity:
            rid = self.queue[0]
            p = choose(
                rid, [c for c in self.spec.cells if c not in self.grants.values()]
            )
            if p is None:
                break
            self.grants[self.queue.pop(0)] = p


class Energy:
    def __init__(self, roads):
        self.roads = roads
        self.docks = [p for s in roads.s.chargers for p in s.cells]
        # Multi-source reverse BFS respects directed edges.
        self.home = {p: inf for p in roads.edges}
        q = deque(self.docks)
        for p in self.docks:
            self.home[p] = 0
        while q:
            p = q.popleft()
            for a in roads.reverse.get(p, []):
                if self.home[a] == inf:
                    self.home[a] = self.home[p] + 1
                    q.append(a)

    def step(self, p):
        return (
            ceil(self.roads.s.cell_m / (p.speed_m_s * (1 - p.variability)))
            * p.move_wh_s
        )

    def need(self, p, cell, job=None, loaded=False, service=None):
        legs = 0
        seconds = 0
        if job:
            if not loaded:
                legs += self.roads.distance(job.pickup).get(cell, inf)
                cell = job.pickup
                seconds += job.load if service is None else service
            legs += self.roads.distance(job.delivery).get(cell, inf)
            cell = job.delivery
            seconds += job.unload if not loaded or service is None else service
        legs += self.home[cell]
        if legs == inf:
            return inf
        return legs * self.step(p) + seconds * p.idle_wh_s


def charge(p, wh):
    return min(p.capacity_wh, wh + p.charge_wh_s)


def drain(p, wh, moving, reserve):
    cost = p.move_wh_s if moving else p.idle_wh_s
    # Quiescent power-saving mode protects the remaining route energy.
    return max(reserve, wh - cost) if wh >= reserve else wh


class Reliability:
    def __init__(self, seed, unit):
        self.p = unit.profile
        self.failures = stream(seed, "failure", unit.id)
        self.repairs = stream(seed, "repair", unit.id)
        self.remaining = self.interval()

    def interval(self):
        return (
            ceil(self.failures.expovariate(1 / self.p.mtbf_s)) if self.p.mtbf_s else inf
        )

    def repair(self):
        self.remaining = self.interval()
        m = self.p.mttr_s
        if self.p.repair == "exponential":
            m = self.repairs.expovariate(1 / m)
        elif self.p.repair == "uniform":
            m = self.repairs.uniform(0.5 * m, 1.5 * m)
        return max(1, ceil(m))
