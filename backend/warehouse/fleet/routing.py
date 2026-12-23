from collections import deque
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count


class Distances:
    def __init__(self, grid):
        self.grid, self.cache = grid, {}

    def __call__(self, target):
        if target not in self.cache:
            queue = deque([target])
            costs = {target: 0}
            while queue:
                p = queue.popleft()
                for q in self.grid.neighbors(p):
                    if q not in costs:
                        costs[q] = costs[p] + 1
                        queue.append(q)
            self.cache[target] = costs
        return self.cache[target]


@dataclass
class Budget:
    remaining: int = 2_000_000
    per_search: int = 10_000


def route(grid, table, owner, target, distances, budget):
    """Return a candidate, its status and owners blocking the first step."""
    start = table.paths[owner][0]
    costs = distances(target)
    blockers = set()
    if start not in costs:
        return [start], "disconnected", blockers

    def h(p):
        return abs(target[0] - p[0]) + abs(target[1] - p[1])

    serial = count()
    queue = [(h(start), h(start), next(serial), start, table.now)]
    parents = {(start, table.now): None}
    best = None
    partial = None
    best_distance = costs[start]
    expanded = 0
    reason = "blocked"
    while queue:
        _, _, _, p, t = heappop(queue)
        if p == target:
            if all(not table.blocker(owner, p, p, k) for k in range(t, table.end)):
                best, reason = (p, t), "found"
                break
            continue
        # A partial prefix is usable only if its endpoint can be held through
        # the rest of this window. Existing reservations remain authoritative.
        if costs[p] < best_distance and all(
            not table.blocker(owner, p, p, k) for k in range(t, table.end)
        ):
            partial, best_distance = (p, t), costs[p]
        if t == table.end:
            if best is None or costs[p] < costs[best[0]]:
                best, reason = (p, t), "horizon"
                if costs[p] == costs[start] - (table.end - table.now):
                    break
            continue
        if expanded >= budget.per_search or budget.remaining <= 0:
            if best is None:
                if partial is None:
                    reason = "budget"
                else:
                    best, reason = partial, "partial"
            break
        expanded += 1
        budget.remaining -= 1
        # Every arrival at the same space-time state has identical elapsed cost.
        for q in (*grid.neighbors(p), p):
            other = table.blocker(owner, p, q, t)
            if other:
                if t == table.now and costs[q] < costs[p]:
                    blockers.add(other)
                continue
            if (q, t + 1) in parents:
                continue
            parents[q, t + 1] = (p, t)
            heappush(queue, (t + 1 - table.now + h(q), h(q), next(serial), q, t + 1))
    path = []
    while best:
        path.append(best[0])
        best = parents[best]
    return path[::-1] or [start], reason, blockers
