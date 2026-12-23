"""Bounded any-angle search over sampled centers, including the exact endpoints."""

from dataclasses import dataclass
from functools import lru_cache
from heapq import heappop, heappush
from itertools import count
from math import ceil, dist, hypot
from typing import Protocol

from ..model import Scenario as GridScenario
from ..pathfinding import search
from .geometry import Floor, Shape, angle
from .layout import Point


@dataclass(frozen=True)
class Plan:
    points: tuple[Point, ...] = ()
    status: str = "unreachable"
    expanded: int = 0

    @property
    def distance(self):
        return (
            sum(dist(a, b) for a, b in zip(self.points, self.points[1:]))
            if self.points
            else float("inf")
        )


class Planner(Protocol):
    def plan(self, start, goal, shape, heading=None) -> Plan: ...


class GridPlanner:
    def __init__(self, width, height, obstacles):
        self.width, self.height, self.obstacles = width, height, frozenset(obstacles)

    def plan(self, start, goal, shape=None, heading=None):
        path = search(
            GridScenario(self.width, self.height, start, goal, self.obstacles)
        )
        return Plan(
            tuple(path.path),
            "found" if path.path else "unreachable",
            path.expanded_nodes,
        )


class AnyAngle:
    def __init__(self, layout, limit=1500):
        self.floor = Floor(layout)
        self.width, self.height, self.step = (
            layout.width,
            layout.height,
            layout.resolution,
        )
        self.limit = limit
        self.bounds = [item.polygon().bounds for item in layout.obstacles]
        self.aisles = [(aisle.start, aisle.end) for aisle in layout.aisles]
        self.plan = lru_cache(maxsize=8192)(self.plan)
        self.valid = lru_cache(maxsize=32000)(self.valid)

    def valid(self, shape, a, b, prior):
        return self.floor.segment(shape, a, b, angle(a, b), prior)

    def neighbors(self, p):
        h = self.step
        x, y = (round(c / h) for c in p)
        for i, j in (
            (0, 0),
            (0, -1),
            (1, 0),
            (0, 1),
            (-1, 0),
            (1, -1),
            (1, 1),
            (-1, 1),
            (-1, -1),
        ):
            a, b = (x + i) * h, (y + j) * h
            if 0 < a < self.width and 0 < b < self.height and (a, b) != p:
                yield a, b

    def visibility_detour(self, start, goal, shape, heading):
        # Candidate waypoints outside obstacle bounding boxes. This quick path
        # precedes the sampled search and is bounded independently of grid size.
        radius = hypot(
            shape.width / 2 + shape.clearance, shape.length / 2 + shape.clearance
        )
        gap = radius * 1.03 + 0.015
        corners = [
            (x, y)
            for a, b, c, d in self.bounds
            for x in (a - gap, c + gap)
            for y in (b - gap, d + gap)
            if 0 < x < self.width and 0 < y < self.height
        ]
        for a, b in self.aisles:
            length = dist(a, b)
            ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            corners.extend(
                [
                    (a[0] - gap * ux, a[1] - gap * uy),
                    (b[0] + gap * ux, b[1] + gap * uy),
                    a,
                    b,
                ]
            )
        corners = [
            p
            for p in corners
            if p != start
            and p != goal
            and 0 < p[0] < self.width
            and 0 < p[1] < self.height
        ]
        corners.sort(key=lambda p: (dist(start, p) + dist(p, goal), p))
        nearby = corners[:16]
        for u in nearby:
            if not self.valid(shape, start, u, heading):
                continue
            at = angle(start, u)
            if self.valid(shape, u, goal, at):
                return start, u, goal
            for v in nearby:
                if (
                    v != u
                    and self.valid(shape, u, v, at)
                    and self.valid(shape, v, goal, angle(u, v))
                ):
                    return start, u, v, goal
        return ()

    def plan(self, start, goal, shape: Shape, heading=None):
        if start == goal:
            valid = self.floor.free(shape.footprint(start, heading or 0), shape.model)
            return Plan((start,), "found") if valid else Plan()
        if self.valid(shape, start, goal, heading):
            return Plan((start, goal), "found")
        if shape.kind == "circle" and not self.floor.free(
            shape.footprint(goal, 0), shape.model
        ):
            return Plan()
        detour = (
            self.visibility_detour(start, goal, shape, heading) if self.limit else ()
        )
        if detour:
            return Plan(detour, "found")
        identifier = count()
        first = start, heading
        queue = [(dist(start, goal), next(identifier), 0.0, first)]
        costs = {first: 0.0}
        parents = {first: None}
        expanded = 0
        while queue:
            _, _, cost, current = heappop(queue)
            p, prior = current
            if cost != costs[current]:
                continue
            if self.valid(shape, p, goal, prior):
                path = [goal]
                node = current
                while node is not None:
                    path.append(node[0])
                    node = parents[node]
                return Plan(
                    tuple(self.smooth(list(reversed(path)), shape, heading)),
                    "found",
                    expanded,
                )
            if expanded >= self.limit:
                return Plan(status="budget", expanded=expanded)
            expanded += 1
            for q in self.neighbors(p):
                next_heading = angle(p, q)
                candidate = q, next_heading
                weight = cost + dist(p, q)
                if weight >= costs.get(candidate, float("inf")) or not self.valid(
                    shape, p, q, prior
                ):
                    continue
                costs[candidate] = weight
                parents[candidate] = current
                heappush(
                    queue, (weight + dist(q, goal), next(identifier), weight, candidate)
                )
        return Plan(expanded=expanded)

    def smooth(self, path, shape, heading=None):
        """Accept a shortcut only if both the incoming and next turn stay clear."""
        output = [path[0]]
        i = 0
        while i < len(path) - 1:
            for j in range(len(path) - 1, i, -1):
                arrive = angle(path[i], path[j])
                if self.valid(shape, path[i], path[j], heading) and (
                    j == len(path) - 1
                    or self.valid(shape, path[j], path[j + 1], arrive)
                ):
                    output.append(path[j])
                    heading = arrive
                    i = j
                    break
            else:
                raise AssertionError("Planner produced an unsafe path")
        return output

    def split(self, a, b, maximum):
        n = max(1, ceil(dist(a, b) / maximum))
        return [
            (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
            for i in range(1, n)
        ] + [b]
