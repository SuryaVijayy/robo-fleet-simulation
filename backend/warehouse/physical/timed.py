"""Continuous interval bounds and dependency-local emergency stops."""

from shapely.ops import unary_union

from .geometry import changed
from .lattice import fits
from .traffic import Traffic, turn_envelope

# Poses reconstructed via heading +/- 2π can differ by a few ulps.
# Keep numerical contact out of both spatial and temporal admission.
GAP = 1e-8


def envelope(shape, m, lo, hi, braking=False):
    """All occupied poses in [lo,hi], optionally through any immediate stop.

    Progress plus v²/(2b) is nondecreasing on a ramp with acceleration >= -b.
    A disk encloses the entire mitered rectangle through arbitrary yaw.
    """
    a, b = m.sample(lo), m.sample(hi)
    end = b.stop(m.limits).xy if braking and b.speed else b.xy
    if shape.kind == "rectangle" and m.turn.length and lo < m.began + m.turn.duration:
        disk = turn_envelope(shape, a.xy)
        if m.parallel:
            return disk.union(turn_envelope(shape, end)).convex_hull
        return disk.union(shape.sweep(a.xy, end, m.heading))
    return shape.sweep(a.xy, end, m.heading)


def separated(shape, a, other, b, start, end, depth=10):
    """Refuse ambiguous overlaps at the resolution cap. Hold earlier arrivals."""
    left = envelope(shape, a, start, end, True)
    right = envelope(other, b, start, end, True)
    if left.distance(right) > GAP:
        return True
    if depth <= 0 or end - start <= 0.025:
        return False
    mid = (start + end) / 2
    return separated(shape, a, other, b, start, mid, depth - 1) and separated(
        shape, a, other, b, mid, end, depth - 1
    )


class TimedTraffic(Traffic):
    def __init__(self, floor, layout):
        super().__init__(floor, layout.robots)
        self.timed = layout.reservation == "timed"
        self.profiles = {u.id: u.profile for u in layout.robots}

    def conflicts(self, rid, region):
        x, y, u, v = region.bounds
        for other in self.index.query((x - GAP, y - GAP, u + GAP, v + GAP)):
            if other != rid and region.distance(self.regions[other]) <= GAP:
                yield other

    def update_region(self, rid, region):
        self.regions[rid] = region
        self.bounds[rid] = region.bounds
        self.index.update(rid, self.bounds[rid])

    def commit(self, rid, m):
        shape = self.shapes[rid]
        self.last_conflicts = ()
        self.last_reason = None
        if (
            rid in self.moves
            or m.start != self.positions[rid]
            or (
                self.profiles[rid].motion != "ideal"
                and changed(m.initial.yaw, self.headings[rid])
            )
            or not fits(self.floor, shape, m)
        ):
            self.last_reason = "static_geometry"
            return False
        region = envelope(shape, m, m.began, m.due)
        if (
            self.profiles[rid].motion == "ideal"
            and shape.kind == "rectangle"
            and changed(self.headings[rid], m.heading)
        ):
            region = unary_union([region, turn_envelope(shape, m.start)])
            if not self.floor.free(region, shape.model):
                self.last_reason = "static_geometry"
                return False
        if self.floor.closed(region, m.began, m.due):
            self.last_reason = "closure"
            return False
        blocked = []
        for other in sorted(self.conflicts(rid, region)):
            existing = self.moves.get(other)
            if (
                self.timed
                and existing
                and not existing.emergency
                and all(self.profiles[k].motion != "ideal" for k in (rid, other))
                and separated(
                    shape,
                    m,
                    self.shapes[other],
                    existing,
                    m.began,
                    max(m.due, existing.due),
                )
            ):
                continue
            blocked.append(other)
        if blocked:
            self.blockers.setdefault(rid, set()).update(blocked)
            self.last_reason = "reservation"
            self.last_conflicts = tuple(
                self.conflict_record(k, region, m.began, m.due) for k in blocked
            )
            return False
        self.moves[rid] = m
        self.update_region(rid, region)
        if self.journal is not None:
            self.journal.append(
                {
                    "event": "created",
                    "robot": rid,
                    "start": m.began,
                    "end": m.due,
                    "origin": m.start,
                    "destination": m.end,
                    "heading": m.heading,
                }
            )
        return True

    def advance(self, rid, t):
        m = self.moves[rid]
        pose = m.sample(t)
        self.positions[rid], self.headings[rid] = pose.xy, pose.yaw
        if t >= m.due:
            self.cancel(rid, m.due, expired=True)
        else:
            self.update_region(rid, envelope(self.shapes[rid], m, t, m.due))
        return pose.xy

    def interrupt(self, rid, t, lock=False):
        """Fleet has already advanced synchronously to t. Stop the dependency closure.

        Current braking tubes were pairwise certified at admission. Remove future
        motion through any newly occupied tube before resuming the common clock.
        """
        pending = [rid]
        affected = set()
        while pending:
            key = pending.pop()
            if key in affected or key not in self.moves:
                continue
            affected.add(key)
            m = self.moves[key]
            p = self.profiles[key]
            self.cancel(key, t)
            if not (key == rid and lock) and p.motion != "ideal":
                halt = m.stop(t, p.emergency_factor if not m.emergency else 1)
                if halt.duration:
                    self.moves[key] = halt
                    self.update_region(
                        key, envelope(self.shapes[key], halt, t, halt.due)
                    )
                    if self.journal is not None:
                        self.journal.append(
                            {
                                "event": "braking",
                                "robot": key,
                                "start": t,
                                "end": halt.due,
                                "destination": halt.end,
                            }
                        )
            pending.extend(
                sorted(
                    other
                    for other in self.conflicts(key, self.regions[key])
                    if other in self.moves and not self.moves[other].emergency
                )
            )
        return sorted(affected)
