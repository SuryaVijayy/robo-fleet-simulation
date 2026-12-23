from math import pi

import pytest

from warehouse.physical.geometry import Floor
from warehouse.physical.timed import TimedTraffic, envelope
from warehouse.physical.trajectory import leg

from .test_layout import layout


def crossing(mode="timed", x=2, y=6):
    p = {
        "motion": "omni",
        "footprint": "circle",
        "length_m": 0.4,
        "width_m": 0.4,
        "speed_m_s": 3,
        "brake_m_s2": 3,
        "accel_m_s2": 3,
    }
    s = layout(
        reservation=mode,
        robots=[
            {"id": "A", "cell": [x, 3], "profile": p},
            {"id": "B", "cell": [4, y], "profile": p},
        ],
    )
    table = TimedTraffic(Floor(s), s)
    a = leg(s.robots[0].profile, (x, 3), (9, 3), 0, 0)
    b = leg(s.robots[1].profile, (4, y), (4, 1), 0, 0)
    assert table.commit("A", a)
    return table, a, b


def test_time_separation_and_fallback():
    t, _a, b = crossing(x=3, y=7)
    assert t.commit("B", b)
    whole, _, b = crossing("whole", 3, 7)
    assert not whole.commit("B", b)
    t, _, b = crossing(y=5)
    assert not t.commit("B", b)


@pytest.mark.parametrize("lock", [True, False])
def test_failure_cascade(lock):
    t, _a, b = crossing(x=3, y=7)
    assert t.commit("B", b)
    t.journal = []
    for rid in ["A", "B"]:
        t.advance(rid, 0.7)
    assert t.interrupt("A", 0.7, lock) == ["A", "B"]
    assert ("A" in t.moves) != lock
    assert t.moves["B"].emergency
    assert not t.regions["A"].intersects(t.regions["B"])
    assert sum(e["event"] == "invalidated" for e in t.journal) == 2


def test_between_samples_and_opposing():
    t, a, b = crossing(y=5)
    shape = t.shapes["A"]
    for time in (0, 2):
        assert not envelope(shape, a, time, time).intersects(
            envelope(shape, b, time, time)
        )
    assert not t.commit("B", b)
    s = layout(
        robots=[
            {"id": key, "cell": [x, 3], "profile": {"motion": "differential"}}
            for key, x in zip("AB", [1, 8])
        ]
    )
    t = TimedTraffic(Floor(s), s)
    p = s.robots[0].profile
    assert t.commit("A", leg(p, (1, 3), (6.5, 3), 0, 0))
    assert not t.commit("B", leg(p, (8, 3), (2, 3), 0, pi))


def test_following_requires_room_to_stop():
    for brake, accepted in [(0.15, False), (2, True)]:
        s = layout(
            robots=[
                {
                    "id": k,
                    "cell": [x, 3],
                    "profile": {"motion": "differential", "brake_m_s2": b},
                }
                for k, x, b in [("A", 3, 2), ("B", 1, brake)]
            ]
        )
        t = TimedTraffic(Floor(s), s)
        assert t.commit("A", leg(s.robots[0].profile, (3, 3), (9, 3), 0, 0))
        assert t.commit("B", leg(s.robots[1].profile, (1, 3), (7, 3), 0, 0)) == accepted
