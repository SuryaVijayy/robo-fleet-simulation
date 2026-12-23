import pytest

from warehouse.lab.design import Design, build


def test_generated():
    for n in [6, 16, 32, 64, 100, 200]:
        d = Design(fleet=n)
        s = build(d)
        assert (
            len(s.robots) == n
            and s.orders == build(Design(fleet=n, placement="corridor")).orders
        )
        assert all(o.release < d.warm + d.observe for o in s.orders)
    with pytest.raises(ValueError, match="parking"):
        build(Design(height=12, fleet=100))
    assert build(Design(topology="loop", mixed=True, restricted=True)).zones


def test_roster_and_safety():
    from warehouse.physical.engine import Engine

    e = Engine(
        build(Design(fleet=64, active=2, warm=0, observe=90, drain=0, rate=12)), True
    ).run()
    assert e.delivered
    for f in e.frames:
        assert len(f["active"]) <= 2 and len(f["robots"]) == 64 and not f["collisions"]
        assert all(not r["task"] or r["id"] in f["active"] for r in f["robots"])
