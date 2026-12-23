from warehouse.fleet.reservations import Table
from warehouse.fleet.routing import Budget, Distances, route
from warehouse.fleet.workload import generate


def test_atomic_edges_vertices_and_expiry():
    a, b, c = (0, 0), (1, 0), (2, 0)
    t = Table({"A": a, "B": c}, 7, 3)
    assert t.replace("A", [a, b])
    assert not t.replace("B", [c, b])
    assert t.vertices[c, 10] == "B"
    assert t.blocker("B", b, a, 7) == "A"
    assert not t.blocker("B", b, a, 8)
    assert not t.replace("A", [a, b, c])
    assert t.vertices[b, 10] == "A"
    assert not t.blocker("B", b, c, 10)


def test_wait_follow_and_cutoff():
    g = generate(6, 1, size=1)
    a, b, c, d, e, f = [(i, 0) for i in range(6)]
    t = Table({"A": a, "B": b}, 0, 4)
    assert t.replace("B", [b, b, c, d, e])
    path, reason, _ = route(g, t, "A", c, Distances(g), Budget())
    assert path == [a, a, b, c] and reason == "found"
    assert t.replace("A", path)
    t = Table({"A": a}, 9, 2)
    assert route(g, t, "A", f, Distances(g), Budget())[:2] == ([a, b, c], "horizon")
    assert route(g, t, "A", f, Distances(g), Budget(0))[1] == "budget"
    g = generate(6, 1, [b], size=1)
    assert route(g, t, "A", f, Distances(g), Budget())[1] == "disconnected"
