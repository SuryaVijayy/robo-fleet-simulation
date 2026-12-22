from collections import deque
from itertools import product

import pytest

from warehouse.model import Scenario
from warehouse.pathfinding import search


def bfs(s):
    """Independent unit-cost reference, including its own neighbor generation."""
    queue = deque([(s.start, 0)])
    seen = {s.start}
    while queue:
        (x, y), distance = queue.popleft()
        if (x, y) == s.goal:
            return distance
        for a, b in [(x-1, y), (x+1, y), (x, y-1), (x, y+1)]:
            if 0 <= a < s.width and 0 <= b < s.height:
                if (a, b) not in seen and (a, b) not in s.obstacles:
                    seen.add((a, b))
                    queue.append(((a, b), distance + 1))
    return None


def test_all_three_by_three_layouts():
    cells = sorted(set(product(range(3), repeat=2)) - {(0, 0), (2, 2)})
    for flags in product([False, True], repeat=len(cells)):
        shelves = frozenset(c for c, flag in zip(cells, flags) if flag)
        s = Scenario(3, 3, (0, 0), (2, 2), shelves)
        result = search(s)
        assert result == search(s)
        assert result.length == bfs(s)
        path = result.path
        if path:
            assert (path[0], path[-1]) == (s.start, s.goal)
            assert not shelves.intersection(path)
            assert all(0 <= x < 3 and 0 <= y < 3 for x, y in path)
            assert all(abs(x-a) + abs(y-b) == 1
                       for (x, y), (a, b) in zip(path, path[1:]))


def test_distances_and_expansions():
    assert search(Scenario(20, 20, (0, 0), (19, 19))).length == 38
    detour = Scenario(5, 3, (0, 1), (4, 1), frozenset({(2, 1)}))
    assert search(detour).length == 6
    assert search(Scenario(2, 1, (0, 0), (1, 0))).expanded_nodes == 1
    assert search(Scenario(3, 1, (0, 0), (2, 0), frozenset({(1, 0)}))).path == ()


@pytest.mark.parametrize("cell", [(-1, 0), (2, 0), (True, 1), (0.5, 1), (0, 0)])
def test_invalid_shelf(cell):
    with pytest.raises(ValueError):
        Scenario(2, 2, (0, 0), (1, 1), frozenset({cell}))
