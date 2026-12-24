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
