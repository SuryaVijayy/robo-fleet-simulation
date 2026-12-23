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
