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


def test_surplus_parks_off_route():
    from .test_capacity import pair

    s = pair(
        orders=[],
        strategy={"dynamic": True, "smart_parking": True},
        access={"parking_positions": [[4, 6], [4, 2]]},
    )
    e = Engine(s, True).run()
    assert len(e.active) == 1 and e.bots["B"].cell == (4, 6)
    assert not any(f["collisions"] for f in e.frames)


def test_reservation_detour():
    from .test_capacity import pair

    s = pair(
        strategy={"routing": "reservation", "wait_price": 10},
        orders=[{"id": "X", "pickup": [2, 2], "delivery": [8, 2], "load": 0}],
    )
    s.robots[1].cell = (5, 2)
    e = Engine(s, True, diagnostics=True)
    e.step()
    assert e.table.moves["A"].end != (8, 2)
    assert any(d["event"] == "route_score" and d["selected"] for d in e.diagnostics)


def test_solver_fallback_and_battery():
    for limit in (0, 100):
        s = trip(strategy={"optimize": True, "solver_ms": limit})
        e = Engine(s)
        e.step()
        assert any(
            x["kind"] == ("assignment_exact" if limit else "assignment_fallback")
            for x in e.events
        )
        e = Engine(s)
        e.bots["A"].wh = 0.001
        assert e.optimize(list(e.bots.values()), e.orders) == []


def test_stagger_and_ownership():
    from warehouse.physical.charging import review

    from .test_capacity import pair

    e = Engine(pair(strategy={"predictive": True}, orders=[]))
    for r in e.bots.values():
        r.wh = r.p.capacity_wh * 0.5
    e.step()
    assert sum(bool(r.pool) for r in e.bots.values()) == 1
    e = Engine(trip())
    r = e.bots["A"]
    r.wh = 0.01
    r.job = e.orders[0]
    r.loaded = True
    review(e)
    assert r.job
    r.loaded = False
    review(e)
    assert not r.job and e.queue


def test_coordination_order():
    from .test_capacity import pair

    e = Engine(pair(strategy={"coordination": "rotate"}))
    assert e.planning_order()[0].id == "A"
    e.t = 1
    assert e.planning_order()[0].id == "B"
    e.bots["A"].wait = 10
    assert e.planning_order()[0].id == "A"


def test_weights_and_replay():
    import pytest

    from warehouse.physical.layout import Weights

    w = Weights()
    assert (
        Weights(**{k: v * 3 for k, v in w.model_dump().items()}).normalized()
        == w.normalized()
    )
    with pytest.raises(ValueError):
        Weights(**dict.fromkeys(w.model_dump(), 0))
    s = trip(
        strategy={"optimize": True, "coordination": "urgent", "routing": "traffic"}
    )
    assert Engine(s).run().frames == Engine(s).run().frames


def test_simultaneous_grants_age_out_distance_advantage():
    from .test_capacity import pair

    for age, winner in [(0, "A"), (30, "B")]:
        e = Engine(pair(access={"admission": "fixed"}))
        a, b = e.bots.values()
        a.job = b.job = e.orders[0]
        e.access.register(b)
        e.t = age
        e.access.since["B"] = 0
        e.access.admit(e, a)
        assert e.access.grants == {winner: (2, 2)}
        if winner == "B":
            e.t += 8
            e.access.tick(e)
            e.access.admit(e, a)
            assert e.access.grants == {"A": (2, 2)}
            assert any(x["kind"] == "grant_reassigned" for x in e.events)


def test_exit_hold_expires_and_service_is_protected():
    from .test_capacity import pair

    e = Engine(pair(access={"admission": "progress", "lease_s": 1}), True)
    for _ in range(10):
        e.step()
    assert (2, 2) in e.access.exits
    assert not any(x["kind"] == "grant_expired" for x in e.events)
    e.run()
    assert not e.access.exits and len(e.delivered) == 2
    assert not any(f["collisions"] for f in e.frames)


def test_bad_bay_rejected_even_when_center_is_inside():
    import pytest

    with pytest.raises(ValueError, match="parking position"):
        Engine(trip(access={"parking_positions": [[0.01, 4]]}))


def test_park_corridor_blocker_and_replay_decisions():
    from warehouse.physical.results import run

    from .test_capacity import pair

    s = pair(
        orders=[
            {"id": "T", "pickup": [2, 2], "delivery": [8, 2], "load": 0, "deadline": 40}
        ],
        strategy={"smart_parking": True, "optimize": True},
        access={"parking_positions": [[5, 6]]},
    )
    s.robots[1].cell = (5, 2)
    result = run(s, diagnostics="decisions", check_clearance=True)
    assert any(x["kind"] == "parking" and x["robot"] == "B" for x in result["events"])
    assert result["metrics"]["collisions"] == 0
    assert result["metrics"]["on_time"] == 1
    assert {x["event"] for x in result["diagnostics"]} == {"candidate"}


def test_paired_experiment_reproducible():
    from intelligence_benchmark import cases, inputs, summarize

    c, b, _w, _stop, _ = next(cases([42]))
    a, d = inputs(c, b, "baseline")
    v, d2 = inputs(c, b, "bundle")
    assert d == d2 and all("deadline" not in j for j in a["orders"])
    for j in v["orders"]:
        j.pop("deadline")
    assert a["orders"] == v["orders"] == next(cases([42]))[1]["orders"]
    rows = [
        {"case": c, "variant": p, "seed": i, "value": i + delta}
        for i in range(4)
        for p, delta in [("baseline", 0), ("bundle", 3)]
    ]
    summary = summarize(rows)[0]
    assert summary["low95"] == summary["high95"] == 3
