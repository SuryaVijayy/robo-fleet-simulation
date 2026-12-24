"""Exclusive operational admission on top of continuous physical protection."""

from .timed import envelope


class Crossings:
    def __init__(self, layout):
        self.areas = [z.polygon() for z in layout.intersections]
        self.owners = {}
        self.since = {}
        self.denied = set()
        self.wait_s = 0

    def begin(self, e):
        self.since = {
            k: t
            for k, t in self.since.items()
            if k in self.denied and not e.bots[k].down
        }
        self.denied.clear()
        for i, (k, end) in list(self.owners.items()):
            if e.t >= end or not self.areas[i].intersects(e.table.regions[k]):
                del self.owners[i]
                e.log("crossing_released", e.bots[k], detail=str(i))

    def order(self, robots):
        # Stable sort preserves recovery and policy order for equal wait ages.
        return sorted(robots, key=lambda r: self.since.get(r.id, float("inf")))

    def request(self, e, r, m, escape):
        shape = e.table.shapes[r.id]
        sweep = envelope(shape, m, m.began, m.due, True)
        end = shape.footprint(m.end, m.heading)
        indices = []
        for i, z in enumerate(self.areas):
            if not z.intersects(sweep):
                continue
            inside = z.intersects(shape.footprint(r.cell, e.table.headings[r.id]))
            # A vehicle disabled inside may pivot and exit. An approaching
            # leg must already include the entire crossing and a stopped exit.
            if inside:
                continue
            if z.intersects(end):
                reason = "no clear exit"
            elif (i in self.owners and self.owners[i][0] != r.id) or any(
                k != r.id and z.intersects(e.table.regions[k])
                for k in e.table.index.query(z.bounds)
            ):
                reason = "occupied"
            else:
                indices.append(i)
                continue
            if not escape:
                self.since.setdefault(r.id, e.t)
                self.denied.add(r.id)
                self.wait_s += 1
                e.trace(r, "crossing_wait", zone=i, reason=reason)
            return None
        return indices

    def grant(self, e, r, m, indices):
        for i in indices:
            until = min(m.due, e.t + 60)
            self.owners[i] = (r.id, until)
            e.log("crossing_granted", r, r.job, f"{i} until {until:g}")
