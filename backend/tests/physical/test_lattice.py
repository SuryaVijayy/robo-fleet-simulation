from math import pi

import pytest

from warehouse.physical.lattice import Lattice
from warehouse.physical.layout import PhysicalProfile
from warehouse.physical.planning import AnyAngle

from .test_layout import layout


def test_posture_in_tight_aisle():
    planner = Lattice(
        AnyAngle(layout(aisles=[{"start": (1, 4), "end": (9, 4), "width": 1}]))
    )
    p = PhysicalProfile(motion="differential", width_m=0.6, length_m=1.2)
    path = planner.plan(p, (6, 4), (2, 4), 0)
    assert path.legs[0].linear.peak == p.reverse_m_s
    assert not path.legs[0].turn.length
    assert not planner.edges(p, (6, 4), (2, 4), pi / 2, 0)
    assert not planner.edges(p, (6, 4), (2, 4), 0, 0, pi / 2)
    assert planner.plan(p, (6, 4), (6, 4), 0, terminal=pi / 2).status != "found"


def test_motion_costs_and_terminal_turn():
    geometry = AnyAngle(layout())
    p = PhysicalProfile(motion="differential", reverse_m_s=0.1, rotation_wh_rad=3)
    fast = Lattice(geometry).plan(p, (7, 2), (2, 2), 0)
    cheap = Lattice(geometry, "energy").plan(p, (7, 2), (2, 2), 0)
    assert fast.cost(p, 0, "time") < cheap.cost(p, 0, "time")
    assert cheap.cost(p, 0, "energy") < fast.cost(p, 0, "energy")
    path = Lattice(geometry).plan(p, (1, 2), (5, 2), 0, terminal=pi / 2)
    assert path.legs[-1].heading == pytest.approx(pi / 2)
    assert path.legs[-1].turn.duration > 0 and path.legs[-1].start == (5, 2)


def test_bounded_search_and_detour():
    geometry = AnyAngle(layout(obstacles=[{"id": "rack", "rectangle": (4, 2, 1, 4)}]))
    p = PhysicalProfile(motion="differential")
    path = Lattice(geometry).plan(p, (1, 4), (8, 4), 0)
    assert len(path.legs) >= 2
    restricted = AnyAngle(
        layout(obstacles=[{"id": "rack", "rectangle": (4, 0, 1, 8)}]), limit=1
    )
    assert Lattice(restricted, limit=1).plan(p, (1, 4), (8, 4), 0).status == "budget"
