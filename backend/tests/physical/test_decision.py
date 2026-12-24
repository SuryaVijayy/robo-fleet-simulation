import pytest

from warehouse.decision.problem import Problem


def test_domain():
    p = Problem(
        variables={
            "speed": {"low": 1, "high": 1.4, "step": 0.2},
            "strategy.lane_admission": [True, False],
        },
        objectives={"throughput_h": 2},
    )
    assert len(list(p.candidates())) == 6 and p.score({"throughput_h": 100}) == -1
    for args in [
        {"variables": {"rate": [0]}},
        {"variables": {"fleet": []}},
        {"variables": {"fleet": [4]}, "holdout": [7, 8]},
    ]:
        with pytest.raises(ValueError):
            Problem(**args)


def test_prices():
    from warehouse.decision.economics import Prices
    from warehouse.lab.design import Design

    c = Design(fleet=4, mixed=True).model_dump()
    m = {"energy_wh": 1000, "ticks": 900, "total_done": 2}
    rates = Prices(electricity_kwh=0.25, period_hours=40)
    cost, parts = rates.evaluate(c, m)
    assert parts["electricity"] == 1 and parts["acquisition"] == 5.4
    assert cost["period_cost"] == sum(parts.values()) * 40
    assert cost["cost_order"] == cost["cost_h"] / 8
    assert rates.evaluate(c, m | {"total_done": 0})[0]["cost_order"] is None


def test_budget_cancel_resume_cache(tmp_path):
    from warehouse.decision.search import Cancelled, checkpoint, explore

    def assess(p, c, rows):
        return {"eligible": True, "score": c["fleet"], "config": c, "rows": rows}

    folder = tmp_path / "a"
    p = Problem(
        base={"fleet": 4, "active": 1, "observe": 5, "warm": 0, "drain": 0},
        variables={"fleet": [2, 3, 4]},
        seeds=[1, 2],
        method="adaptive",
        budget=2,
    )
    rev = checkpoint(p, folder)

    def run(dest):
        checkpoint(p, dest)
        return explore(p, dest, tmp_path / "cache", assess, rev)

    (folder / "cancel").touch()
    with pytest.raises(Cancelled):
        run(folder)
    (folder / "cancel").unlink()
    first = run(folder)
    assert len(first) == 2 and first == run(folder)
    again = run(tmp_path / "b")
    assert [x["config"] for x in first] == [x["config"] for x in again]
    assert all(x["cached"] for x in again)


def test_pareto_and_missing():
    from warehouse.decision.ranking import assess, rank

    p = Problem(
        variables={"fleet": [4, 6]}, objectives={"throughput_h": 1, "cost_h": 1}
    )

    def point(n, t, done=1):
        c = p.base.model_dump() | {"fleet": n}
        m = {
            "arrivals": 1,
            "collisions": 0,
            "completion": done,
            "backlog_final": 1 - done,
            "throughput_h": t,
            "ticks": 120,
            "energy_wh": 100,
            "total_done": done,
        }
        return assess(p, c, [{"seed": 7, "metrics": m}])

    a, b, c, d = point(4, 100), point(6, 200), point(6, 90), point(4, 300, 0)
    rank(p, [a, b, c, d])
    assert a["pareto"] and b["pareto"] and not c["pareto"] and not d["eligible"]
    assert point(4, None)["score"] is None


def test_holdout_stresses_and_matched_seeds():
    from warehouse.decision.validation import paired, stress_config

    p = Problem(variables={"fleet": [4]})
    c = p.base.model_dump()
    assert stress_config(p, c, "demand")["rate"] > c["rate"]
    assert stress_config(p, c, "speed")["speed"] < c["speed"]
    assert stress_config(p, c, "fault")["fault"]
    assert stress_config(p, c, "charging")["battery"] == 45

    def rows(ids):
        return {"samples": [{"seed": i, "metrics": {"done": i}} for i in ids]}

    change = paired(rows([1, 2, 3]), rows([2, 1, 4]))["done"]
    assert change["n"] == 2 and change["mean"] == 0


def test_no_recommendation_if_holdout_fails():
    from warehouse.decision.report import recommend

    p = Problem(variables={"fleet": [4]})
    r = {"eligible": True, "id": "x"}
    assert recommend(p, [r], {"x": {"nominal": {"eligible": False}}})["id"] is None


def test_failed_search_and_price_only_cache(tmp_path):
    from warehouse.decision.report import run

    p = Problem(
        base={"active": 2, "rate": 5, "warm": 15, "observe": 60, "drain": 150},
        variables={"fleet": [1, 2]},
        seeds=[7, 42],
        holdout=[307, 401],
        maximum={"cost_h": 1},
    )
    result = run(p, tmp_path / "first", tmp_path / "cache")
    assert result["recommendation"]["id"] is None
    assert any("invalid trial" in x["violations"] for x in result["ranked"])
    q = p.model_copy(
        update={"maximum": {}, "prices": p.prices.model_copy(update={"robot": 10000})}
    )
    adjusted = run(q, tmp_path / "other", tmp_path / "cache")
    valid = next(x for x in adjusted["ranked"] if x["config"]["fleet"] == 2)
    assert valid["cached"]
    assert valid["components"]["acquisition"] == 1
    # The less expensive candidate passes training but misses an independent seed.
    assert (
        valid["eligible"]
        and "unfinished work"
        in adjusted["checks"][valid["id"]]["nominal"]["violations"]
    )
    assert adjusted["recommendation"]["id"] is None


def test_published_decisions_replay_and_recompute():
    from warehouse.decision.api import layout, status
    from warehouse.decision.ranking import assess
    from warehouse.lab.runner import digest
    from warehouse.physical.engine import Engine

    for case in ["sizing", "dispatch", "layout", "charging", "robust"]:
        report = status(case)["report"]
        problem = Problem.model_validate(report["problem"])
        winner = report["recommendation"]["id"]
        assert {digest(c) for c in problem.candidates()} == {
            r["id"] for r in report["ranked"]
        }
        assert all(x["eligible"] for x in report["checks"][winner].values())
        row = report["ranked"][0]
        assert assess(problem, row["config"], row["samples"])["score"] == row["score"]
        design = layout(case, winner)
        assert design.seed == problem.holdout[0]
        assert not Engine(design, True).step()["collisions"]


def test_policy_and_variable_types():
    from warehouse.lab.design import Design, build

    p = Problem(variables={"policy": ["fifo", "batch"], "charging": ["opportunity"]})
    assert [build(Design(**c)).policy for c in p.candidates()] == ["fifo", "batch"]
    with pytest.raises(ValueError):
        Problem(variables={"fleet": ["wrong"]})
