from warehouse.operations.model import Profile, Station, Unit
from warehouse.operations.resources import Pool, Reliability, charge, drain


def test_charge_and_reserve():
    p = Profile(capacity_wh=10, move_wh_s=2, idle_wh_s=0.5, charge_wh_s=3)
    assert charge(p, 9) == 10 and charge(p, 3) == 6
    assert drain(p, 10, True, 4) == 8 and drain(p, 8, False, 4) == 7.5
    assert drain(p, 4, False, 4) == 4


def test_capacity():
    pool = Pool(Station(cells=[(0, 0), (1, 0)], capacity=1))
    for rid in "aba":
        pool.request(rid)
    pool.admit(lambda _, cells: cells[0])
    assert pool.queue == ["b"] and len(pool.grants) == 1
    pool.release("a")
    pool.admit(lambda _, cells: cells[0])
    assert list(pool.grants) == ["b"]


def test_repair_draws():
    for kind in ["uniform", "fixed", "exponential"]:
        u = Unit(id="r", cell=(0, 0), profile=Profile(repair=kind, mttr_s=8))
        a, b = Reliability(2, u), Reliability(2, u)
        assert a.remaining == b.remaining
        assert a.repair() == b.repair()
        if kind == "fixed":
            assert a.repair() == 8
