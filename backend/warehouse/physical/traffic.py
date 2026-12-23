"""Reserve a spatial sweep for the life of a traversal. After arrival hold its footprint."""

from dataclasses import dataclass
from functools import lru_cache
from math import dist, pi

from shapely import STRtree
from shapely.ops import unary_union

from .geometry import Shape, angle, changed
from .spatial import Spatial


@dataclass(frozen=True)
class Trajectory:
    start: tuple
    end: tuple
    began: float
    due: float
    heading: float

    def at(self, t):
        if t >= self.due:
            return self.end
        u = max(0, (t - self.began) / (self.due - self.began))
        return tuple(a + (b - a) * u for a, b in zip(self.start, self.end))


@lru_cache(maxsize=1024)
def turn_envelope(shape, at):
    radius = (
        (shape.width / 2 + shape.clearance) ** 2
        + (shape.length / 2 + shape.clearance) ** 2
    ) ** 0.5
    return Shape("circle", 0, 2 * radius, 0, shape.model).rotation(at)


class Traffic:
    def __init__(self, floor, units):
        self.floor = floor
        self.shapes = {u.id: Shape.from_profile(u.profile) for u in units}
        self.headings = {u.id: u.heading for u in units}
        self.moves = {}
        self.positions = {u.id: u.cell for u in units}
        self.regions = {
            u.id: self.shapes[u.id].footprint(u.cell, u.heading) for u in units
        }
        self.blockers = {}
        self.last_conflicts = ()
        self.last_reason = None
        self.journal = None
        self.bounds = {rid: area.bounds for rid, area in self.regions.items()}
        self.index = Spatial()
        for rid, bounds in self.bounds.items():
            self.index.update(rid, bounds)
        for rid, area in self.regions.items():
            if not floor.free(area, self.shapes[rid].model):
                raise ValueError(f"{rid} spawn footprint violates floor clearance")
            if any(self.conflicts(rid, area)):
                raise ValueError(f"{rid} overlaps another robot at spawn")

    def conflicts(self, rid, region):
        bounds = region.bounds
        a, b, c, d = bounds
        for other in self.index.query(bounds):
            occupied = self.regions[other]
            if other == rid:
                continue
            x, y, u, v = self.bounds[other]
            if c >= x and u >= a and d >= y and v >= b and region.intersects(occupied):
                yield other

    def travel_heading(self, rid, destination):
        forward = angle(self.positions[rid], destination)
        prior = self.headings[rid]
        if self.shapes[rid].kind == "circle":
            return forward
        return min(
            (forward, forward + pi), key=lambda h: abs((h - prior + pi) % (2 * pi) - pi)
        )

    def reserve(self, rid, destination, t, speed, *, heading=None):
        self.last_conflicts = ()
        self.last_reason = None
        a = self.positions[rid]
        if a == destination or rid in self.moves:
            return False
        shape = self.shapes[rid]
        heading = self.travel_heading(rid, destination) if heading is None else heading
        prior = self.headings[rid]
        trajectory = Trajectory(
            a, destination, t, t + dist(a, destination) / speed, heading
        )
        if not self.floor.segment(shape, a, destination, heading, prior):
            self.last_reason = "static_geometry"
            return False
        region = shape.sweep(a, destination, heading)
        if shape.kind == "rectangle" and changed(prior, heading):
            region = unary_union([region, turn_envelope(shape, a)])
        if self.floor.closed(region, t, trajectory.due):
            self.last_reason = "closure"
            return False
        blockers = set(self.conflicts(rid, region))
        if blockers:
            self.blockers.setdefault(rid, set()).update(blockers)
            self.last_reason = "reservation"
            self.last_conflicts = tuple(
                self.conflict_record(other, region, t, trajectory.due)
                for other in sorted(blockers)
            )
            return False
        self.moves[rid] = trajectory
        self.headings[rid] = heading
        self.regions[rid] = region
        self.bounds[rid] = region.bounds
        self.index.update(rid, self.bounds[rid])
        if self.journal is not None:
            self.journal.append(
                {
                    "event": "created",
                    "robot": rid,
                    "start": t,
                    "end": trajectory.due,
                    "origin": a,
                    "destination": destination,
                    "heading": heading,
                }
            )
        return True

    def conflict_record(self, other, region, start, end):
        move = self.moves.get(other)
        if move:
            destination = self.shapes[other].footprint(move.end, move.heading)
            clears = not region.intersects(destination)
            return {
                "robot": other,
                "start": max(start, move.began),
                "end": min(end, move.due),
                "expires": move.due if clears else None,
                "reservation_start": move.began,
                "reservation_end": move.due,
                "destination_held": not clears,
            }
        return {"robot": other, "start": start, "end": end, "expires": None}

    def cancel(self, rid, when=None, *, expired=False):
        move = self.moves.pop(rid, None)
        if move and self.journal is not None:
            self.journal.append(
                {
                    "event": "expired" if expired else "invalidated",
                    "robot": rid,
                    "start": move.began,
                    "end": move.due if when is None else when,
                    "scheduled_end": move.due,
                }
            )
        self.regions[rid] = self.shapes[rid].footprint(
            self.positions[rid], self.headings[rid]
        )
        self.bounds[rid] = self.regions[rid].bounds
        self.index.update(rid, self.bounds[rid])

    def advance(self, rid, t):
        trajectory = self.moves[rid]
        p = trajectory.at(t)
        self.positions[rid] = p
        if t >= trajectory.due:
            self.cancel(rid, t, expired=True)
        else:
            self.regions[rid] = self.shapes[rid].sweep(
                p, trajectory.end, trajectory.heading
            )
            self.bounds[rid] = self.regions[rid].bounds
            self.index.update(rid, self.bounds[rid])
        return p


def audit(regions):
    """Independent pair check and minimum distance of safety envelopes."""
    if len(regions) < 2:
        return 0, None
    tree = STRtree(regions)
    conflicts = sum(
        int(i < j) for i, j in tree.query(regions, predicate="intersects").T
    )
    # For each robot, exclude itself from its search. Audit is optional at runtime.
    _, distances = tree.query_nearest(regions, exclusive=True, return_distance=True)
    clearance = 0.0 if conflicts else float(min(distances))
    return conflicts, clearance
