from warehouse.operations.model import Scenario
from warehouse.operations.routing import Reservations, Roads


def test_interval_and_cancellation():
    g = Scenario(
        robots=[{"id": "A", "cell": (0, 0)}, {"id": "B", "cell": (2, 0)}],
        chargers=[{"cells": [(0, 0)]}],
        one_way=[((0, 0), (1, 0))],
        closures=[{"cell": (1, 0), "start": 5, "end": 7}],
    )
    r = Reservations(Roads(g), g.robots)
    assert r.reserve("A", (0, 0), (1, 0), 0, 3)
    assert not r.reserve("B", (2, 0), (1, 0), 1, 1)
    r.cancel("A")
    assert r.cells[(0, 0)] == "A"
    assert r.reserve("B", (2, 0), (1, 0), 1, 1)
    assert r.finish("B", 2) == (1, 0)
    assert not r.reserve("A", (0, 0), (1, 0), 2, 1)
    assert (0, 0) not in r.roads.edges[(1, 0)]
    assert r.reserve("B", (1, 0), (2, 0), 2, 1)
    r.finish("B", 3)
    assert not r.reserve("A", (0, 0), (1, 0), 3, 3)
    assert r.reserve("A", (0, 0), (1, 0), 7, 1)
