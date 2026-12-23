from itertools import product
from random import Random

from warehouse.fleet.allocation import batch, fifo, nearest
from warehouse.fleet.engine import Engine
from warehouse.fleet.matching import match
from warehouse.fleet.model import Order, Robot
from warehouse.fleet.routing import Distances
from warehouse.fleet.workload import generate


def oracle(matrix):
    options = []
    for chosen in product(range(-1, len(matrix[0])), repeat=len(matrix)):
        jobs = [j for j in chosen if j >= 0]
        if len(set(jobs)) != len(jobs):
            continue
        costs = [matrix[i][j] for i, j in enumerate(chosen) if j >= 0]
        if None not in costs:
            options.append((-len(jobs), sum(costs)))
    return min(options)


def test_exact_batch():
    assert match([[1, 2], [2, 5]]) == [(0, 1), (1, 0)]
    rng = Random(7)
    for n, m in product(range(1, 5), repeat=2):
        for _ in range(15):
            matrix = [
                [rng.choice([None, 0, 1, 5, 9]) for _ in range(m)] for _ in range(n)
            ]
            pairs = match(matrix)
            assert pairs == match(matrix)
            assert (
                len({i for i, j in pairs}) == len({j for i, j in pairs}) == len(pairs)
            )
            assert (-len(pairs), sum(matrix[i][j] for i, j in pairs)) == oracle(matrix)


def test_policies():
    a, b = Robot("a", (0, 0)), Robot("b", (2, 3), idle_since=2)
    o = Order("X", (2, 0), (2, 1))
    d = Distances(generate(3, 4, [(1, 0), (1, 1)]))
    assert list(fifo([b, a], [o], d)) == [("a", "X")]
    assert list(nearest([a, b], [o], d)) == [("b", "X")]
    assert list(batch([a, b], [o], d)) == [("b", "X")]
    b.cell = (2, 2)
    assert list(nearest([b, a], [o], Distances(generate(3, 4)))) == [("a", "X")]


def test_policy_integration():
    for policy in ("fifo", "nearest", "batch"):
        e = Engine(generate(6, 6, policy=policy, size=3, count=8)).run()
        assert e.stop == "finished"
        for order in e.scenario.orders:
            events = [x for x in e.events if x.task == order.id]
            assert [x.kind for x in events] == [
                "released",
                "assigned",
                "picked",
                "delivered",
            ]
            assert len({x.robot for x in events[1:]}) == 1
