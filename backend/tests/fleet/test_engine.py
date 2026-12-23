from warehouse.fleet.engine import Engine, safe
from warehouse.fleet.model import Order, Start
from warehouse.fleet.routing import Budget
from warehouse.fleet.workload import generate


def check(engine):
    last = {}
    for t, frame in enumerate(engine.frames):
        cells = {r["id"]: r["cell"] for r in frame["robots"]}
        assert frame["tick"] == t
        assert len(set(cells.values())) == len(cells)
        for i, (x, y) in cells.items():
            assert 0 <= x < engine.scenario.width and 0 <= y < engine.scenario.height
            assert (x, y) not in engine.scenario.obstacles
            if last:
                a, b = last[i]
                assert abs(a - x) + abs(b - y) <= 1
                for j, other in cells.items():
                    if i != j:
                        assert (last[i], last[j]) != (other, cells[i])
        last = cells
    return engine


def example(w, h, starts, goals, walls=(), budget=None):
    g = generate(
        w,
        h,
        walls,
        robots=[Start(str(i), p) for i, p in enumerate(starts)],
        orders=[Order(str(i), p, q) for i, (p, q) in enumerate(zip(starts, goals))],
    )
    return check(Engine(g, budget).run())


def test_intersection_and_safety():
    a, b = (0, 1), (1, 0)
    e = example(3, 3, [a, b], [(2, 1), (1, 2)])
    assert e.stop == "finished"
    assert not safe(e.scenario, {0: a, 1: (1, 1)}, {0: (1, 1), 1: a})
    assert not safe(e.scenario, {0: a, 1: b}, {0: (1, 1), 1: (1, 1)})
    assert e.frames == Engine(e.scenario).run().frames


def test_corridor_and_independent_order():
    a, b = (0, 0), (1, 0)
    e = example(2, 3, [a, b, (0, 2)], [b, a, (1, 2)], [(0, 1), (1, 1)])
    assert e.stop == "stalled" and e.t < 40
    kinds = [x.kind for x in e.events]
    assert kinds.count("deadlock") == 1 and kinds.count("retry") == 3
    assert "exhausted" in kinds and "delivered" in kinds


def test_passing_bay():
    a, b = (0, 0), (1, 0)
    e = example(3, 2, [a, b], [(2, 0), a], [(0, 1), (2, 1)])
    assert e.stop == "finished"
    assert any(x.kind == "yield" for x in e.events)


def test_idle_blocker_and_budget():
    a, b = (0, 0), (1, 0)
    e = example(3, 2, [a, b], [(2, 0)], [(0, 1), (2, 1)])
    assert e.stop == "finished"
    assert any(x.kind == "yield" for x in e.events)
    assert example(3, 1, [a], [(2, 0)], budget=Budget(1)).stop == "work_limit"


def test_disconnected():
    e = example(3, 1, [(0, 0)], [(2, 0)], [(1, 0)])
    assert e.stop == "finished" and e.events[-1].kind == "failed"


def test_bent_single_lane_cannot_swap():
    a, b = (0, 0), (1, 0)
    e = example(2, 2, [a, b], [b, a], [(0, 1)])
    assert e.stop == "stalled" and e.t < 80


def test_releases_and_parallel_steps():
    for seed in range(5):
        scenario = generate(6, 6, size=4, count=10, seed=seed, ticks=70)
        e = check(Engine(scenario).run())
        assert e.t <= 70
        for task in scenario.orders:
            events = [x.kind for x in e.events if x.task == task.id]
            assert (
                events == ["released", "assigned", "picked", "delivered"][: len(events)]
            )
