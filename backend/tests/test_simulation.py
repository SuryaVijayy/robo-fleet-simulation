from warehouse.model import Scenario
from warehouse.simulation import simulate


def test_ticks_are_positions():
    run = simulate(Scenario(3, 1, (2, 0), (0, 0)))
    assert run.path == ((2, 0), (1, 0), (0, 0))
    assert run.path_length == 2
    assert run.computation_ms >= 0


def test_already_at_goal():
    run = simulate(Scenario(1, 1, (0, 0), (0, 0)))
    assert run.path == ((0, 0),)
    assert run.path_length == run.expanded_nodes == 0
