"""Unit-capacity min-cost max-flow on a bipartite graph."""

from heapq import heappop, heappush
from math import inf
from time import perf_counter


def match(costs, deadline=None):
    """Return row-column pairs. None is forbidden. Costs are nonnegative."""
    if not costs:
        return []
    rows, cols = len(costs), len(costs[0])
    source, sink = rows + cols, rows + cols + 1
    graph = [{} for _ in range(sink + 1)]
    for i, row in enumerate(costs):
        graph[source][i] = 0
        for j, cost in enumerate(row):
            if cost is not None:
                graph[i][rows + j] = cost
    for j in range(cols):
        graph[rows + j][sink] = 0
    potential = [0] * len(graph)
    while True:
        distance = [inf] * len(graph)
        parent = {}
        distance[source] = 0
        heap = [(0, source)]
        while heap:
            if deadline is not None and perf_counter() >= deadline:
                raise TimeoutError
            d, u = heappop(heap)
            if d != distance[u]:
                continue
            for v, c in graph[u].items():
                candidate = d + c + potential[u] - potential[v]
                if candidate < distance[v]:
                    distance[v] = candidate
                    parent[v] = u
                    heappush(heap, (candidate, v))
        if sink not in parent:
            break
        for i, d in enumerate(distance):
            if d != inf:
                potential[i] += d
        # Reverse every edge on the augmenting path. Later paths may undo pairs.
        v = sink
        while v != source:
            u = parent[v]
            graph[v][u] = -graph[u].pop(v)
            v = u
    return sorted((i, j) for j in range(cols) for i in graph[rows + j] if i < rows)
