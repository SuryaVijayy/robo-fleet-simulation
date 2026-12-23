"""Reservations cover a single planning window including its last tick."""

import itertools


class Table:
    def __init__(self, starts, now, horizon):
        self.now, self.end = now, now + horizon
        self.vertices, self.edges, self.paths = {}, {}, {}
        for owner, cell in starts.items():
            if not self.replace(owner, [cell]):
                raise ValueError("Conflicting start cells")

    def blocker(self, owner, a, b, t):
        for other in (self.vertices.get((b, t + 1)), self.edges.get((b, a, t))):
            if other is not None and other != owner:
                return other

    def replace(self, owner, path):
        """Validate first. A failed replacement leaves the previous hold intact."""
        n = self.end - self.now + 1
        old = self.paths.get(owner, ())
        if not path or len(path) > n or (old and old[0] != path[0]):
            return False
        if self.vertices.get((path[0], self.now), owner) != owner:
            return False
        padded = tuple(path) + (path[-1],) * (n - len(path))
        for t, (a, b) in enumerate(itertools.pairwise(padded), self.now):
            if abs(a[0] - b[0]) + abs(a[1] - b[1]) > 1 or self.blocker(owner, a, b, t):
                return False
        for t, p in enumerate(old, self.now):
            del self.vertices[p, t]
        for t, (a, b) in enumerate(itertools.pairwise(old), self.now):
            del self.edges[a, b, t]
        self.paths[owner] = padded
        for t, p in enumerate(padded, self.now):
            self.vertices[p, t] = owner
        for t, (a, b) in enumerate(itertools.pairwise(padded), self.now):
            self.edges[a, b, t] = owner
        return True
