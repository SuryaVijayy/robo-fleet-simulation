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
