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
                "config": {
                    "fleet": 6,
                    "observe": 60,
                    "warm": 5,
                    "drain": 5,
                    "fault": True,
                },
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


def test_interrupted_parallel_resume_and_seed_streams(tmp_path):
    from warehouse.lab.runner import Batch, execute

    serial = Batch(
        cases={"small": {"fleet": 6, "observe": 30, "warm": 0, "drain": 5}},
        seeds=[42, 7],
        workers=1,
        axes={"active": [1, 2]},
    )
    folder = tmp_path / "checkpoint"

    def stop_after_first(info):
        if info["pending"] == 3 and not info["running"]:
            (folder / "cancel").touch()

    done = execute(serial, folder, progress=stop_after_first)
    assert len(done) == 1
    (folder / "cancel").unlink()
    parallel = serial.model_copy(update={"workers": 2})
    resumed = execute(parallel, folder)
    assert done[0] in resumed and len(resumed) == 4
    assert build(Design(seed=42)).orders != build(Design(seed=7)).orders
    for a, b in zip(resumed, execute(serial, tmp_path / "other"), strict=True):
        assert a["id"] == b["id"]
        for k, value in a["metrics"].items():
            if k not in {"ms_tick", "planning_ms_tick", "peak_mb", "speed"}:
                assert b["metrics"][k] == value
    with pytest.raises(ValueError, match="new folder"):
        execute(Batch(), folder)


def test_orthogonal_checked_route():
    from warehouse.physical.engine import Engine

    from .test_capacity import pair

    s = pair(
        strategy={"routing": "orthogonal", "wait_price": 3},
        orders=[{"id": "box", "pickup": [2, 2], "delivery": [8, 6], "load": 0}],
    )
    s.robots[1].cell = (5, 4)
    e = Engine(s, True)
    e.step()
    assert e.table.moves["A"].end in [(8, 2), (2, 6)]
    e.run()
    assert e.delivered and not any(f["collisions"] for f in e.frames)


def test_dense_blocking_and_recovery_evidence():
    from capacity_benchmark import warehouse
    from warehouse.physical.engine import Engine
    from warehouse.physical.layout import Layout

    body, *_ = warehouse(12, 7, density="dense", size=64)
    body["access"] = {"admission": "scheduled", "parking": "clear"}
    e = Engine(Layout.model_validate(body), True).run()
    assert any(r["blockers"] for f in e.frames for r in f["robots"])
    assert any(evt["kind"] == "recovery_attempt" for evt in e.events)
    assert not any(f["collisions"] for f in e.frames)


def test_trace_content_and_audit_invalidation(tmp_path):
    import gzip
    import json

    from warehouse.lab.record import measure
    from warehouse.physical.engine import Engine

    from .test_capacity import pair

    for mode in ["events", "sampled", "full"]:
        measure(
            {
                "config": {
                    "fleet": 6,
                    "warm": 0,
                    "observe": 12,
                    "drain": 0,
                    "rate": 30,
                },
                "seed": 7,
                "mode": mode,
                "every": 5,
            },
            tmp_path / mode,
        )
        with gzip.open(tmp_path / (mode + ".jsonl.gz"), "rt") as source:
            log = [json.loads(line) for line in source]
        assert any("events" in item for item in log)
        assert (
            sum("frame" in item for item in log)
            == {"full": 12, "events": 0, "sampled": 4}[mode]
        )
        assert any("diagnostics" in item for item in log) == (mode == "full")
    e = Engine(pair(orders=[]), True)
    e.step()
    assert e.static_audit and not e.interval_conflicts
    e.table.regions["B"] = e.table.regions["A"]
    e.inspect(1, 1.0001)
    assert e.interval_conflicts


def test_delta_matched_on_seed_and_factor():
    from warehouse.lab.runner import Batch, jobs, summary

    batch = Batch(
        cases={"control": {}, "test": {}}, axes={"rate": [2, 4]}, seeds=[7, 42]
    )
    runs = list(jobs(batch, "test"))
    for r in runs:
        r["metrics"] = {
            "done": r["seed"] + (r["config"]["rate"] if r["case"] == "test" else 0)
        }
    runs[0].pop("metrics")
    result = [g for g in summary(runs, batch) if g["case"] == "test"]
    assert [g["delta"]["done"]["mean"] for g in result] == [2, 4]
    assert [g["delta"]["done"]["n"] for g in result] == [1, 2]
