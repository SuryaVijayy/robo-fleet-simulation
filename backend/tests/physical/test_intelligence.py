from warehouse.physical.engine import Engine

from .test_capacity import one


def trip(**options):
    return one(orders=[{"id": "m", "pickup": [8, 2], "delivery": [2, 2]}], **options)


def test_expiration_preserves_sweep_and_progress_renews():
    for mode in ("fixed", "progress"):
        e = Engine(trip(access={"admission": mode, "lease_s": 1}))
        e.step()
        original = e.table.moves["A"]
        e.step()
        assert e.table.moves["A"] is original
        assert ("A" in e.access.grants) == (mode == "progress")
