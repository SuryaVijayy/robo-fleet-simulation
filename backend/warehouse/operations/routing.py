"""Directed distances and conservative interval reservations."""

from collections import deque
from dataclasses import dataclass
from functools import lru_cache

from .model import Cell


@dataclass(frozen=True)
class Move:
    start: Cell
    end: Cell
    due: int
    began: int


class Roads:
    def __init__(self, s):
        self.s = s
        self.edges = {}
        self.reverse = {}
        banned = {(b, a) for a, b in s.one_way}
        for x in range(s.width):
            for y in range(s.height):
                a = x, y
                if a in s.obstacles:
                    continue
                self.edges[a] = []
                for b in ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)):
                    if (
                        0 <= b[0] < s.width
                        and 0 <= b[1] < s.height
                        and b not in s.obstacles
                        and (a, b) not in banned
                    ):
                        self.edges[a].append(b)
                        self.reverse.setdefault(b, []).append(a)
        self.distance = lru_cache(maxsize=256)(self._distance)

    def _distance(self, goal):
        q = deque([goal])
        dist = {goal: 0}
        while q:
            p = q.popleft()
            for a in self.reverse.get(p, []):
                if a not in dist:
                    dist[a] = dist[p] + 1
                    q.append(a)
        return dist

    def blocked(self, p, start, end):
        return any(
            w.cell == p and w.start <= end and start < w.end for w in self.s.closures
        )


class Reservations:
    """Hold the origin and the destination for an entire traversal, including repair interruptions."""

    def __init__(self, roads, robots):
        self.roads = roads
        self.cells = {r.cell: r.id for r in robots}
        self.moves = {}

    def reserve(self, rid, a, b, t, duration):
        end = t + duration
        if (
            duration < 1
            or rid in self.moves
            or self.cells.get(a) != rid
            or b in self.cells
            or b not in self.roads.edges[a]
            or self.roads.blocked(b, t, end)
        ):
            return False
        self.cells[b] = rid
        self.moves[rid] = Move(a, b, end, t)
        return True

    def cancel(self, rid):
        if rid in self.moves:
            del self.cells[self.moves.pop(rid).end]

    def finish(self, rid, t):
        move = self.moves[rid]
        if t != move.due:
            raise ValueError("Traversal not due")
        del self.cells[move.start]
        del self.moves[rid]
        return move.end

    def options(self, a, goal, t, duration):
        distances = self.roads.distance(goal)

        def free(b):
            return b not in self.cells and not self.roads.blocked(b, t, t + duration)

        # Search a detour only when every static shortest first step is blocked.
        best = [
            b
            for b in self.roads.edges[a]
            if free(b) and distances.get(b, 1e9) < distances.get(a, 1e9)
        ]
        if best:
            return best
        visited = {a}
        q = deque([(a, None)])
        while q and len(visited) < 512:
            p, first = q.popleft()
            for b in self.roads.edges[p]:
                if b in visited or not free(b):
                    continue
                if b == goal:
                    return [first or b]
                visited.add(b)
                q.append((b, first or b))
        return []
