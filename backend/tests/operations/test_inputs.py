from statistics import mean, variance

import pytest

from warehouse.operations.demand import orders
from warehouse.operations.model import Scenario


def base(**kw):
    return Scenario.model_validate(
        {"robots": [{"id": "A", "cell": (0, 0)}], "chargers": [{"cells": [(0, 0)]}]}
        | kw
    )


def test_demand():
    s = base()
    assert orders(s) == orders(s)
    counts = [
        len(orders(base(seed=i, ticks=60, demand={"per_minute": 30})))
        for i in range(200)
    ]
    assert 28 < mean(counts) < 32 and 20 < variance(counts) < 42
    jobs = orders(
        base(
            demand={
                "spikes": [{"start": 0, "end": 90, "multiplier": 0}],
                "pickups": [(0, 0)],
            }
        )
    )
    assert jobs and all(o.release >= 90 and o.pickup == (0, 0) for o in jobs)
    assert orders(base(orders=[])) == []
    with pytest.raises(ValueError):
        base(obstacles=[(0, 0)])
    with pytest.raises(ValueError):
        base(robots=[{"id": "r", "cell": [0, 0], "profile": {"speed_m_s": 0}}])
