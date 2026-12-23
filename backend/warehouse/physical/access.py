"""Optional pre-travel admission with exact berth ownership and checked relocation."""

from math import cos, dist, pi, sin

from .budget import mass, terminal


class Access:
    def __init__(self, s):
        self.policy = s.access
        self.limits = {}
        self.resources = {}
        for i, station in enumerate(s.services):
            self.limits[i] = station.capacity
            for point in station.cells:
                self.resources[point] = i
        self.dynamic = self.policy.admission not in ("arrival", "scheduled")
        self.until = {}
        self.since = {}
        self.best = {}
        self.retry = {}
        self.expired = {}
        self.exits = {}
        self.queue = {}
        self.grants = {}
        self.relocations = {}

    def release(self, rid):
        for mapping in (self.until, self.since, self.best, self.retry):
            mapping.pop(rid, None)
        self.queue.pop(rid, None)
        self.grants.pop(rid, None)
        self.relocations.pop(rid, None)

    def tick(self, e):
        # Hold the exact departing berth briefly, never cancel its motion sweep.
        for berth, (owner, end) in list(self.exits.items()):
            if e.t >= end or dist(e.bots[owner].cell, berth) > 0.8:
                del self.exits[berth]
        for rid, point in list(self.grants.items()):
            r = e.bots[rid]
            d = dist(r.cell, point)
            if self.policy.admission == "progress" and d < self.best[rid] - 0.1:
                self.best[rid] = d
                self.until[rid] = e.t + self.policy.lease_s
            if e.t >= self.until[rid] and r.service is None and not e.at_goal(r):
                del self.grants[rid]
                self.retry[rid] = e.t + self.policy.cooldown_s
                self.expired[point] = rid
                self.since.pop(rid, None)
                e.log("grant_expired", r, r.job, str(point))

    def register(self, r):
        if r.id not in self.grants:
            self.queue[r.id] = r.goal()

    def admit(self, e, r):
        """Keep scheduled FIFO or age dynamic requests within each capacity pool."""
        self.register(r)
        requests = list(self.queue.items())
        if self.dynamic:
            for rid, _ in requests:
                self.since.setdefault(rid, e.t)
            requests.sort(
                key=lambda item: (
                    dist(e.bots[item[0]].cell, item[1]) / e.bots[item[0]].p.speed_m_s
                    - self.policy.aging * (e.t - self.since[item[0]]),
                    item[0],
                )
            )
        for rid, point in requests:
            if self.retry.get(rid, 0) > e.t:
                continue
            if rid in e.table.moves or rid in e.coordinator.lease:
                continue
            resource = self.resources.get(point, point)
            if point in self.exits and self.exits[point][0] != rid:
                continue
            if point in self.grants.values():
                continue
            if sum(
                self.resources.get(b, b) == resource for b in self.grants.values()
            ) >= self.limits.get(resource, 1):
                continue
            self.grants[rid] = self.queue.pop(rid)
            unit = e.bots[rid]
            if self.dynamic:
                self.best[rid] = dist(unit.cell, point)
                eta = (
                    e.query(
                        unit.p,
                        unit.cell,
                        point,
                        e.table.headings[rid],
                        mass(unit),
                        terminal(unit.job, unit.loaded),
                    ).cost(unit.p, mass(unit), "time")
                    if self.policy.admission == "eta"
                    else 0
                )
                self.until[rid] = e.t + self.policy.lease_s + min(eta, 120)
                if self.expired.pop(point, rid) != rid:
                    e.log("grant_reassigned", unit, unit.job, str(point))
            e.log("access_granted", unit, unit.job, str(point))
        return r.id in self.grants

    def relocate(self, e, r, points, kind):
        # A candidate is only a destination. The full constrained connector,
        # remaining job, charger reserve and timed sweep must all be accepted.
        for b in points:
            if b == r.cell or b in e.ports:
                continue
            edges = e.lattice.edges(r.p, r.cell, b, e.table.headings[r.id], mass(r))
            for edge in edges:
                if e.attempt(
                    r, edge[0], 1 - r.p.variability, escape=True, relocation=True
                ):
                    self.relocations[r.id] = kind
                    e.pending.pop(r.id, None)
                    e.paths[r.id] = (r.cell, b)
                    e.log(kind, r, r.job, str(b))
                    return True
        return False

    def rank(self, e, r, spots):
        targets = [j.pickup for j in e.queue.values()] or e.s.demand.pickups

        def score(b):
            traffic = sum(
                dist(b, x) < 2
                for x in (*e.table.positions.values(), *self.queue.values())
            )
            return (
                dist(r.cell, b)
                + 4 * traffic
                + min((dist(b, p) for p in targets), default=0)
            )

        return sorted(spots, key=score)

    def park(self, e, r):
        if e.s.strategy.smart_parking and self.policy.parking_positions:
            from shapely.geometry import LineString

            obstructs = any(
                bot.goal()
                and bot.cell != bot.goal()
                and LineString([bot.cell, bot.goal()]).distance(e.table.regions[r.id])
                < 0.6
                for bot in e.bots.values()
                if bot != r
            )
            if r.cell not in self.policy.parking_positions and (
                r.id not in e.active or obstructs or r.cell in e.ports
            ):
                return (
                    "parking"
                    if self.relocate(
                        e, r, self.rank(e, r, self.policy.parking_positions), "parking"
                    )
                    else "park_blocked"
                )
        if self.policy.parking == "stay" or r.cell not in e.ports:
            return None
        choices = self.policy.parking_positions
        if self.policy.parking == "clear":
            h = e.table.headings[r.id]
            choices = [
                (r.cell[0] + d * cos(h + a), r.cell[1] + d * sin(h + a))
                for d in (1.25, 2.0)
                for a in (pi / 2, -pi / 2, 0, pi)
            ]
        else:
            choices = sorted(choices, key=lambda b: dist(b, r.cell))
        return "parking" if self.relocate(e, r, choices, "parking") else "park_blocked"

    def approach(self, e, r):
        if self.policy.admission == "arrival":
            return None
        if self.admit(e, r):
            return None
        if self.policy.staging == "designated":
            spots = self.policy.waiting_positions
            if r.cell in spots:
                return "staged"
            choices = (
                self.rank(e, r, spots)
                if e.s.strategy.smart_parking
                else sorted(spots, key=lambda b: (dist(b, r.goal()), dist(b, r.cell)))
            )
            return (
                "staging"
                if self.relocate(e, r, choices, "staging")
                else "stage_blocked"
            )
        return self.park(e, r) or "access_wait"
