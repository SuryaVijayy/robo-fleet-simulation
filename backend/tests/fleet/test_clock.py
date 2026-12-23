from dataclasses import replace

import pytest

from warehouse.fleet.engine import Clock
from warehouse.fleet.model import Order, Start
from warehouse.fleet.workload import generate


def test_streams():
    a = generate(seed=3)
    assert a == generate(seed=3)
    assert a.orders == generate(size=8, seed=3).orders
    assert a.orders != generate(seed=4).orders
    for changes in [
        {"robots": a.robots * 2},
        {"orders": a.orders * 2},
        {"robots": (Start("a", (0, 0)), Start("b", (0, 0)))},
        {"orders": (replace(a.orders[0], release=-1),)},
    ]:
        with pytest.raises(ValueError):
            replace(a, **changes)
    with pytest.raises(ValueError):
        generate(1, 1, size=2)


def test_clock():
    p = (0, 0)
    scenario = generate(1, 1, size=1, orders=[Order(i, p, p, 1) for i in "ba"])

    def replay():
        c = Clock(scenario)
        c.begin()
        assert not c.queue
        for i in "ab":
            c.advance({"R01": p})
            c.begin()
            assert next(iter(c.queue)) == i
            c.assign("R01", i)
            assert c.robots["R01"].state == "completed"
            with pytest.raises(ValueError):
                c.assign("R01", i)
        assert [e.tick for e in c.events if e.kind == "delivered"] == [1, 2]
        return c.events

    assert replay() == replay()
