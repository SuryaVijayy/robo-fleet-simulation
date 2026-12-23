from math import pi

import pytest

from warehouse.physical.layout import PhysicalProfile
from warehouse.physical.motion import DRIVES, Limits, State


def test_payload_limits_and_stop():
    p = PhysicalProfile(loaded_factor=0.5, speed_m_s=2)
    limits = Limits.of(p, 100, 0.8)
    assert limits.forward == 0.8 and limits.brake == 0.5
    stop = State((1, 2), 0, 1, pi / 2, -1).stop(limits)
    assert stop.xy == pytest.approx((1, 3)) and stop.yaw == -0.5
    with pytest.raises(ValueError):
        PhysicalProfile(min_radius_m=0.5)


def test_drive_constraint():
    p = PhysicalProfile(track_m=0.4)
    drive = DRIVES["differential"]
    with pytest.raises(ValueError):
        drive.limit(0, pi / 2, Limits.of(p))
    assert drive.limit(pi, 0, Limits.of(p)) == 0.65
    assert drive.wheels(State((1, 2), 0, omega=2), p) == (-0.4, 0.4)
    assert DRIVES["omni"].limit(0, pi / 2, Limits.of(p)) == 1


def test_analytical_equations_and_compatible_segments():
    from warehouse.physical.trajectory import Ramp, coalesce

    short = Ramp.build(1, 3, 1, 1)
    assert short.duration == 2 and short.peak == 1 and short.cruise == 0
    long = Ramp.build(12, 2, 1, 0.5)
    assert (long.up, long.cruise, long.down) == (2, 3, 4)
    assert long.sample(1) == (0.5, 1, 1)
    assert long.sample(7) == (11, 1, -0.5)
    assert long.sample(9) == (12, 0, 0)
    assert coalesce([(0, 0), (1, 0), (2, 0), (2, 1)]) == ((0, 0), (2, 0), (2, 1))


def test_finite_turn_parallel_axes_and_convergence():
    from warehouse.physical.trajectory import leg

    p = PhysicalProfile(motion="differential")
    path = leg(p, (1, 1), (1, 5), 0, pi / 2)
    assert path.turn.duration > 1
    assert path.sample(0.2).omega > 0 and path.sample(0.2).speed == 0
    assert path.sample(path.due).xy == (1, 5)
    for i in range(201):
        s = path.sample(i * path.duration / 200)
        assert 0 <= s.speed <= 1.0000001 and -1 <= s.acceleration <= 0.8
        assert abs(s.omega) <= 1.600001 and abs(s.alpha) <= 2
    with pytest.raises(ValueError):
        leg(p, (1, 1), (1, 5), 0, pi / 2, parallel=True)
    omni = leg(PhysicalProfile(motion="omni"), (1, 1), (1, 5), 0, pi / 2, parallel=True)
    assert omni.sample(0.2).speed > 0 and omni.sample(0.2).omega > 0

    def error(n):
        dt = path.duration / n
        return abs(sum(path.sample(i * dt).speed * dt for i in range(n)) - 4)

    assert error(1000) < error(10) and error(1000) < 1e-4


def test_brake_during_each_phase():
    from warehouse.physical.trajectory import leg

    p = PhysicalProfile(motion="differential")
    move = leg(p, (0, 0), (10, 0), pi / 2, 0)
    for t in [0.25, move.offset + 0.2, move.offset + 3, move.due - 0.2]:
        halt = move.stop(t)
        assert halt.sample(t).xy == move.sample(t).xy
        assert halt.sample(halt.due).speed == halt.sample(halt.due).omega == 0
        assert halt.end[0] <= 10.000001
        assert halt.end == move.sample(t).stop(move.limits).xy


def test_pivot_does_not_bill_linear_work():
    from warehouse.physical.trajectory import leg

    p = PhysicalProfile(motion="differential", brake_wh_v2=40)
    m = leg(p, (0, 0), (0, 0), 0, pi / 2)
    assert m.energy(p, 0) == pytest.approx(
        p.idle_wh_s * m.duration + p.rotation_wh_rad * pi / 2
    )
    straight = leg(p, (0, 0), (6, 0), 0, 0)
    assert straight.energy(p, 0) == pytest.approx(
        6 * p.translation_wh_m + p.accel_wh_v2 + 40 + p.idle_wh_s * straight.duration
    )
