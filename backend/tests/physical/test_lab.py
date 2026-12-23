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


def test_checkpoint(tmp_path):
    from warehouse.lab.runner import Batch, execute

    b = Batch(
        cases={
            "ok": {"fleet": 6, "observe": 3, "warm": 0, "drain": 0},
            "bad": {"fleet": 201},
        },
        retries=1,
    )
    (tmp_path / "cancel").touch()
    assert execute(b, tmp_path) == []
    (tmp_path / "cancel").unlink()
    results = execute(b, tmp_path)
    assert sorted(r["attempts"] for r in results) == [1, 2]
    assert sum("error" in r for r in results) == 1
    assert execute(b, tmp_path) == results


def test_record_equivalence(tmp_path):
    from warehouse.lab.record import measure

    outcomes = []
    for mode in ["full", "sampled", "events", "metrics"]:
        result = measure(
            {
                "config": {"fleet": 6, "observe": 60, "warm": 5, "drain": 5, "fault": True},
                "seed": 42,
                "mode": mode,
                "every": 5,
            },
            tmp_path / mode,
        )
        outcomes.append(
            {
                k: v
                for k, v in result["metrics"].items()
                if k
                not in [
                    "trace_bytes",
                    "ms_tick",
                    "planning_ms_tick",
                    "peak_mb",
                    "speed",
                ]
            }
        )
    assert all(x == outcomes[0] for x in outcomes)
    assert outcomes[0]["collisions"] == 0
