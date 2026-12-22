from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count

from .model import Cell, Scenario


@dataclass(frozen=True)
class Result:
    path: tuple[Cell, ...]
    expanded_nodes: int

    @property
    def length(self) -> int | None:
        return len(self.path) - 1 if self.path else None


def search(s: Scenario) -> Result:
    """A* with unit costs. Break ties by distance remaining, then FIFO."""
    def distance(cell: Cell) -> int:
        return abs(s.goal[0] - cell[0]) + abs(s.goal[1] - cell[1])

    serial = count()
    h = distance(s.start)
    frontier = [(h, h, next(serial), s.start)]
    costs = {s.start: 0}
    parent: dict[Cell, Cell] = {}
    closed: set[Cell] = set()
    while frontier:
        priority, h, _, cell = heappop(frontier)
        if cell in closed or priority - h != costs[cell]:
            continue
        if cell == s.goal:
            route = [cell]
            while route[-1] != s.start:
                route.append(parent[route[-1]])
            return Result(tuple(reversed(route)), len(closed))

        # Consistency of Manhattan distance lets us close each cell once.
        closed.add(cell)
        x, y = cell
        g = costs[cell] + 1
        for neighbor in ((x, y-1), (x+1, y), (x, y+1), (x-1, y)):
            if not s.contains(neighbor) or neighbor in s.obstacles or neighbor in closed:
                continue
            if neighbor in costs and g >= costs[neighbor]:
                continue
            costs[neighbor] = g
            parent[neighbor] = cell
            h = distance(neighbor)
            heappush(frontier, (g + h, h, next(serial), neighbor))
    return Result((), len(closed))
