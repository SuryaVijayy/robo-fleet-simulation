"""SI motion primitives. Positive yaw is clockwise on the warehouse map."""

from dataclasses import dataclass
from math import cos, pi, sin
from typing import Protocol

from .layout import PhysicalProfile, Point


def delta(start, end):
    return (end - start + pi) % (2 * pi) - pi


@dataclass(frozen=True)
class State:
    xy: Point
    yaw: float
    speed: float = 0
    direction: float = 0
    omega: float = 0
    acceleration: float = 0
    alpha: float = 0

    def project(self, distance):
        return (
            self.xy[0] + cos(self.direction) * distance,
            self.xy[1] + sin(self.direction) * distance,
        )

    def stop(self, limits):
        return State(
            self.project(self.speed**2 / (2 * limits.brake)),
            self.yaw + self.omega * abs(self.omega) / (2 * limits.angular),
        )


@dataclass(frozen=True)
class Limits:
    forward: float
    reverse: float
    accel: float
    brake: float
    yaw: float
    angular: float

    @classmethod
    def of(cls, p, kg=0, factor=1):
        if not 0 < factor <= 1:
            raise ValueError("Speed realization must be in (0,1]")
        scale = 1 - (1 - p.loaded_factor) * load_ratio(p, kg)
        return cls(
            p.speed_m_s * scale * factor,
            p.reverse_m_s * scale * factor,
            p.accel_m_s2 * scale,
            p.brake_m_s2 * scale,
            p.yaw_rad_s * scale,
            p.yaw_accel_rad_s2 * scale,
        )


def load_ratio(p, kg):
    return min(1, kg / p.payload_kg) if p.payload_kg else 0


class Drive(Protocol):
    def headings(self, prior: float, direction: float) -> tuple[float, ...]: ...
    def limit(self, heading: float, direction: float, limits: Limits) -> float: ...


class Omni:
    def headings(self, prior, direction):
        return tuple(dict.fromkeys((prior, direction, direction + pi)))

    def limit(self, heading, direction, limits):
        return limits.reverse if cos(heading - direction) < -1e-9 else limits.forward


class Ideal(Omni):
    def limit(self, heading, direction, limits):
        return limits.forward


class Differential(Omni):
    def headings(self, prior, direction):
        return direction, direction + pi

    def limit(self, heading, direction, limits):
        if abs(sin(heading - direction)) > 1e-9:
            raise ValueError("Differential drive cannot translate laterally")
        return super().limit(heading, direction, limits)

    def wheels(self, state: State, p: PhysicalProfile):
        linear = state.speed * cos(state.direction - state.yaw)
        offset = state.omega * p.track_m / 2
        return linear - offset, linear + offset


DRIVES: dict[str, Drive] = {
    "ideal": Ideal(),
    "omni": Omni(),
    "differential": Differential(),
}
