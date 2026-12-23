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
