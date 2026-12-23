"""Optional pre-travel admission with exact berth ownership and checked relocation."""

from math import cos, dist, pi, sin

from .budget import mass


class Access:
    def __init__(self, s):
        self.policy = s.access
        self.limits = {}
        self.resources = {}
        for i, station in enumerate(s.services):
            self.limits[i] = station.capacity
            for point in station.cells:
                self.resources[point] = i
        self.queue = {}
        self.grants = {}
        self.relocations = {}

    def release(self, rid):
        self.queue.pop(rid, None)
        self.grants.pop(rid, None)
        self.relocations.pop(rid, None)

    def register(self, r):
        if r.id not in self.grants:
            self.queue[r.id] = r.goal()

    def admit(self, e, r):
        """Oldest compatible request first. Bypass only a busy exact berth."""
        self.register(r)
        for rid, point in list(self.queue.items()):
            if rid in e.table.moves or rid in e.coordinator.lease:
                continue
            resource = self.resources.get(point, point)
            if point in self.grants.values():
                continue
            if sum(
                self.resources.get(b, b) == resource for b in self.grants.values()
            ) >= self.limits.get(resource, 1):
                continue
            self.grants[rid] = self.queue.pop(rid)
            unit = e.bots[rid]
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

    def park(self, e, r):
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
            choices = sorted(spots, key=lambda b: (dist(b, r.goal()), dist(b, r.cell)))
            return (
                "staging"
                if self.relocate(e, r, choices, "staging")
                else "stage_blocked"
            )
        return self.park(e, r) or "access_wait"
