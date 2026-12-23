"""Motion-constrained connectors over the sampled Phase 4 navigation graph."""

from dataclasses import dataclass
from functools import lru_cache
from heapq import heappop, heappush
from itertools import count, pairwise
from math import dist, inf

from .geometry import Shape, angle, changed
from .motion import DRIVES
from .traffic import turn_envelope
from .trajectory import coalesce, leg


@dataclass(frozen=True)
class Route:
    legs: tuple = ()
    status: str = "found"

    def cost(self, p, kg, objective):
        if self.status != "found":
            return inf
        return sum(
            m.duration if objective == "time" else m.energy(p, kg) for m in self.legs
        )


def fits(floor, shape, m):
    if not floor.segment(shape, m.start, m.end, m.heading, m.initial.yaw):
        return False
    if m.parallel and m.turn.length and shape.kind == "rectangle":
        disk = (
            turn_envelope(shape, m.start).union(turn_envelope(shape, m.end)).convex_hull
        )
        return floor.free(disk, shape.model) and all(
            z.direction is None
            or not disk.intersects(area)
            or sum((b - a) * v for a, b, v in zip(m.start, m.end, z.direction)) >= -1e-9
            for z, area in floor.zones
        )
    return True


class Lattice:
    def __init__(self, geometry, objective="time", limit=120):
        self.geometry = geometry
        self.objective = objective
        self.limit = limit
        self.plan = lru_cache(4096)(self.plan)
        self.edges = lru_cache(16384)(self.edges)

    def edges(self, p, a, b, yaw, kg, terminal=None):
        shape = Shape.from_profile(p)
        floor = self.geometry.floor
        options = []
        if a == b:
            if terminal is None or not changed(yaw, terminal):
                return ((),)
            turn = leg(p, a, b, yaw, terminal, kg)
            return ((turn,),) if fits(floor, shape, turn) else ()
        headings = DRIVES[p.motion].headings(yaw, angle(a, b))
        if p.motion == "omni" and terminal is not None:
            headings = tuple(dict.fromkeys((*headings, terminal)))
        for h in headings:
            m = leg(p, a, b, yaw, h, kg)
            if not fits(floor, shape, m):
                continue
            if terminal is not None and changed(h, terminal):
                finish = leg(p, b, b, h, terminal, kg)
                if fits(floor, shape, finish):
                    options.append((m, finish))
            else:
                options.append((m,))
                if p.motion == "omni" and changed(yaw, h):
                    simultaneous = leg(p, a, b, yaw, h, kg, parallel=True)
                    if fits(floor, shape, simultaneous):
                        options.append((simultaneous,))
        return tuple(
            sorted(options, key=lambda seq: Route(seq).cost(p, kg, self.objective))
        )

    def follow(self, points, p, yaw, kg, terminal):
        # Dynamic programming over alternative body headings on the same polyline.
        states = {yaw: Route()}
        for i, (a, b) in enumerate(pairwise(points)):
            best = {}
            for prior, prefix in states.items():
                for edge in self.edges(
                    p, a, b, prior, kg, terminal if i == len(points) - 2 else None
                ):
                    candidate = Route(prefix.legs + edge)
                    h = edge[-1].heading
                    if h not in best or candidate.cost(p, kg, self.objective) < best[
                        h
                    ].cost(p, kg, self.objective):
                        best[h] = candidate
            states = best
        return min(
            states.values(), key=lambda r: r.cost(p, kg, self.objective), default=None
        )

    def plan(self, p, start, goal, yaw, kg=0, terminal=None):
        direct = self.edges(p, start, goal, yaw, kg, terminal)
        if direct:
            return Route(direct[0])
        geometry = self.geometry.plan(start, goal, Shape.from_profile(p), yaw)
        if len(geometry.points) > 2:
            path = self.follow(coalesce(geometry.points), p, yaw, kg, terminal)
            if path:
                return path
        serial = count()
        first = (start, yaw)
        queue = [(0, next(serial), 0, first, ())]
        costs = {first: 0}
        expanded = 0
        while queue:
            _, _, g, node, path = heappop(queue)
            if costs[node] != g:
                continue
            a, prior = node
            finish = self.edges(p, a, goal, prior, kg, terminal)
            if finish:
                return Route(path + finish[0])
            if expanded >= self.limit:
                return Route(status="budget")
            expanded += 1
            for b in self.geometry.neighbors(a):
                for edge in self.edges(p, a, b, prior, kg):
                    key = b, edge[-1].heading
                    cost = g + Route(edge).cost(p, kg, self.objective)
                    if cost >= costs.get(key, inf):
                        continue
                    costs[key] = cost
                    h = (
                        dist(b, goal) / (max(p.speed_m_s, p.reverse_m_s))
                        if self.objective == "time"
                        else 0
                    )
                    heappush(queue, (cost + h, next(serial), cost, key, path + edge))
        return Route(status="budget" if geometry.status == "budget" else "unreachable")
