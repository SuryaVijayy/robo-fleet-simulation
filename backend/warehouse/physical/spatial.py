"""Mutable broad phase, independent of the exact polygon safety predicate."""

from collections import defaultdict
from math import floor


class Spatial:
    def __init__(self, pitch=2.0):
        self.pitch = pitch
        self.buckets = defaultdict(set)
        self.members = {}
        self.large = set()

    def keys(self, bounds):
        a, b, c, d = (floor(x / self.pitch) for x in bounds)
        if (c - a + 1) * (d - b + 1) > 64:
            return None
        return tuple((i, j) for i in range(a, c + 1) for j in range(b, d + 1))

    def update(self, rid, bounds):
        old = self.members.get(rid, ())
        if old is None:
            self.large.discard(rid)
        else:
            for key in old:
                self.buckets[key].remove(rid)
                if not self.buckets[key]:
                    del self.buckets[key]
        keys = self.keys(bounds)
        self.members[rid] = keys
        if keys is None:
            self.large.add(rid)
        else:
            for key in keys:
                self.buckets[key].add(rid)

    def query(self, bounds):
        keys = self.keys(bounds)
        if keys is None:
            return sorted(self.members)
        found = set(self.large)
        for key in keys:
            found.update(self.buckets.get(key, ()))
        return sorted(found)
