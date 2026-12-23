from dataclasses import replace

import pytest

from scale_benchmark import collisions
from warehouse.fleet.engine import Engine
from warehouse.fleet.export import replay, report
from warehouse.fleet.model import Start
from warehouse.fleet.reservations import Table
from warehouse.fleet.routing import Budget, Distances, route
from warehouse.fleet.workload import generate


@pytest.mark.parametrize("size", [16, 17, 32, 64, 100])
def test_roster_and_replay(size):
    s = generate(size=size, count=10, ticks=4)
    assert len({r.cell for r in s.robots}) == len({r.id for r in s.robots}) == size
    data = report(Engine(s).run())
    assert data == replay(data)
    assert collisions(data["frames"]) == (0, 0)
    assert data["limits"]["search"] == (300 if size > 16 else 10000)


def test_spawn_constraints():
    assert len(generate(5, 4, size=20).robots) == 20
    with pytest.raises(ValueError, match="Insufficient"):
        generate(5, 4, size=20, obstacles=[(1, 1)])
    with pytest.raises(ValueError):
        generate(size=101)
    with pytest.raises(ValueError):
        replace(
            generate(),
            robots=tuple(Start(str(i), (i % 20, i // 20)) for i in range(101)),
        )


def test_collision_counter_detects_both_types():
    def frame(*cells):
        return {"robots": [{"id": i, "cell": p} for i, p in enumerate(cells)]}

    a, b = (1, 2), (2, 2)
    assert collisions([frame(a, b), frame(b, a), frame(b, b)]) == (1, 1)


def test_partial_must_be_safe_to_hold():
    g = generate(5, 1, size=1)
    a, b, c, d, e = [(i, 0) for i in range(5)]
    t = Table({"a": a}, 0, 4)
    path, status, _ = route(g, t, "a", e, Distances(g), Budget(per_search=1))
    assert status == "partial" and path == [a, b] and t.replace("a", path)
    t = Table({"a": a, "b": d}, 0, 4)
    assert t.replace("b", [d, c, b])
    path, status, _ = route(g, t, "a", e, Distances(g), Budget(per_search=1))
    assert status == "budget" and path == [a]
