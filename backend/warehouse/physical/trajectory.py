"""Exact evaluation of piecewise constant acceleration between operational decisions."""

from dataclasses import dataclass, replace
from math import copysign, dist, sqrt

from .geometry import angle
from .motion import DRIVES, Limits, State, delta, load_ratio


@dataclass(frozen=True)
class Ramp:
    length: float
    peak: float
    up: float
    cruise: float
    down: float

    @classmethod
    def build(cls, length, cap, accel, brake, ideal=False):
        if not length:
            return cls(0, 0, 0, 0, 0)
        if ideal:
            return cls(length, cap, 0, length / cap, 0)
        peak = min(cap, sqrt(2 * length / (1 / accel + 1 / brake)))
        up, down = peak / accel, peak / brake
        return cls(length, peak, up, max(0, length / peak - (up + down) / 2), down)

    @classmethod
    def halt(cls, speed, brake):
        return cls(speed**2 / (2 * brake), speed, 0, 0, speed / brake)

    @property
    def duration(self):
        return self.up + self.cruise + self.down

    def sample(self, t):
        if t < 0:
            return 0, 0, 0
        if t >= self.duration:
            return self.length, 0, 0
        if t < self.up:
            a = self.peak / self.up
            return a * t * t / 2, a * t, a
        if t < self.up + self.cruise or not self.down:
            return self.peak * (t - self.up / 2), self.peak, 0
        b = self.peak / self.down
        left = self.duration - t
        return self.length - b * left * left / 2, b * left, -b

    def work(self, t, p):
        # Integrate changes of v² separately on acceleration and braking.
        x, v, _ = self.sample(t)
        top = self.peak**2 if t >= self.up else v * v
        return (
            p.translation_wh_m * x
            + (p.accel_wh_v2 * top if self.up else 0)
            + p.brake_wh_v2 * (top - v * v)
        )


@dataclass(frozen=True)
class Leg:
    initial: State
    end: tuple
    heading: float
    began: float
    linear: Ramp
    turn: Ramp
    sign: float
    limits: Limits
    parallel: bool = False
    emergency: bool = False

    @property
    def start(self):
        return self.initial.xy

    @property
    def offset(self):
        return 0 if self.parallel else self.turn.duration

    @property
    def duration(self):
        return max(self.turn.duration, self.offset + self.linear.duration)

    @property
    def due(self):
        return self.began + self.duration

    def sample(self, time):
        if time >= self.due:
            return State(self.end, self.heading, direction=self.initial.direction)
        t = time - self.began
        x, v, a = self.linear.sample(t - self.offset)
        yaw, w, alpha = self.turn.sample(t)
        xy = self.end if x >= self.linear.length else self.initial.project(x)
        return State(
            xy,
            self.initial.yaw + self.sign * yaw,
            v,
            self.initial.direction,
            self.sign * w,
            a,
            self.sign * alpha,
        )

    def stop(self, time, factor=1):
        state = self.sample(time)
        limits = replace(
            self.limits,
            brake=self.limits.brake * factor,
            angular=self.limits.angular * factor,
        )
        final = state.stop(limits)
        return Leg(
            state,
            final.xy,
            final.yaw,
            time,
            Ramp.halt(state.speed, limits.brake),
            Ramp.halt(abs(state.omega), limits.angular),
            copysign(1, state.omega),
            limits,
            True,
            True,
        )

    def energy(self, p, kg, elapsed=None):
        t = self.duration if elapsed is None else max(0, min(elapsed, self.duration))
        if p.motion == "ideal":
            return t * p.move_wh_s
        work = (
            self.linear.work(t - self.offset, p)
            + p.rotation_wh_rad * self.turn.sample(t)[0]
        )
        return p.idle_wh_s * t + work * (1 + p.payload_penalty * load_ratio(p, kg))


def leg(p, start, end, prior, heading, kg=0, factor=1, began=0, parallel=False):
    limits = Limits.of(p, kg, factor)
    ideal = p.motion == "ideal"
    direction = angle(start, end)
    cap = (
        DRIVES[p.motion].limit(heading, direction, limits)
        if start != end
        else limits.forward
    )
    if parallel:
        if p.motion != "omni":
            raise ValueError("Only omni supports simultaneous yaw and translation")
        cap = min(limits.forward, limits.reverse)
    change = delta(prior, heading)
    turn = Ramp.build(
        0 if ideal else abs(change), limits.yaw, limits.angular, limits.angular
    )
    linear = Ramp.build(dist(start, end), cap, limits.accel, limits.brake, ideal)
    return Leg(
        State(start, heading if ideal else prior, direction=direction),
        end,
        heading,
        began,
        linear,
        turn,
        copysign(1, change),
        limits,
        parallel,
    )


def coalesce(points):
    """Avoid restarting the profile at redundant, collinear waypoints."""
    result = []
    for q in points:
        if result and result[-1] == q:
            continue
        if (
            len(result) >= 2
            and abs(delta(angle(*result[-2:]), angle(result[-1], q))) < 1e-10
        ):
            result.pop()
        result.append(q)
    return tuple(result)
