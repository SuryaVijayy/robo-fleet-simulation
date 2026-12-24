"""Physical inputs in meters. x points right, y points down, angles are radians."""

from math import hypot
from typing import Literal

from pydantic import Field, model_validator
from shapely.geometry import Point as GeoPoint
from shapely.geometry import Polygon, box

from ..operations.model import (
    Demand,
    Name,
    Order,
    Positive,
    Profile,
    Rate,
    Scenario,
    Spec,
    Station,
    Unit,
    Window,
)

Point = tuple[float, float]


class PhysicalProfile(Profile, frozen=True):
    motion: Literal["ideal", "omni", "differential"] = "ideal"
    reverse_m_s: Positive = 0.65
    accel_m_s2: Positive = 0.8
    brake_m_s2: Positive = 1.0
    yaw_rad_s: Positive = 1.6
    yaw_accel_rad_s2: Positive = 2
    track_m: Positive = 0.5
    min_radius_m: Literal[0] = 0
    loaded_factor: float = Field(default=0.8, gt=0, le=1)
    failure_mode: Literal["brake", "lock"] = "brake"
    emergency_factor: float = Field(default=1, ge=1, le=10)
    translation_wh_m: Rate = 0.35
    accel_wh_v2: Rate = 0.06
    brake_wh_v2: Rate = 0.02
    rotation_wh_rad: Rate = 0.06
    payload_penalty: Rate = 0.3
    footprint: Literal["circle", "rectangle"] = "rectangle"
    clearance: float = Field(default=0.05, ge=0, le=10)


class RobotSpec(Unit):
    cell: Point
    heading: float = 0
    failure_times_s: list[Rate] = Field(default_factory=list, max_length=100)
    delay_times_s: list[Rate] = Field(default_factory=list, max_length=100)
    profile: PhysicalProfile = Field(default_factory=PhysicalProfile)


class Job(Order):
    deadline: Rate | None = None
    pickup_heading: float | None = None
    delivery_heading: float | None = None
    pickup: Point
    delivery: Point


class Berths(Station):
    cells: list[Point] = Field(min_length=1, max_length=100)


class PhysicalDemand(Demand):
    pickups: list[Point] = Field(default_factory=list, max_length=100)
    deliveries: list[Point] = Field(default_factory=list, max_length=100)


class Structure(Spec):
    id: Name
    kind: Literal["wall", "shelf", "obstacle", "workstation", "charger"] = "shelf"
    rectangle: tuple[float, float, float, float] | None = None
    vertices: list[Point] | None = Field(default=None, min_length=3, max_length=256)

    def polygon(self):
        if (self.rectangle is None) == (self.vertices is None):
            raise ValueError(f"{self.id}: provide one rectangle or polygon")
        if self.rectangle is not None:
            x, y, w, h = self.rectangle
            if min(w, h) <= 0:
                raise ValueError(f"{self.id}: dimensions must be positive")
            surface = box(x, y, x + w, y + h)
        else:
            surface = Polygon(self.vertices)
        if not surface.is_valid or surface.area <= 0:
            raise ValueError(f"{self.id}: invalid polygon")
        return surface


class Zone(Spec):
    vertices: list[Point] = Field(min_length=3, max_length=256)
    direction: Point | None = None
    allowed_models: list[str] | None = None

    def polygon(self):
        shape = Polygon(self.vertices)
        if not shape.is_valid or shape.area <= 0:
            raise ValueError("Invalid zone polygon")
        if self.direction is not None and hypot(*self.direction) == 0:
            raise ValueError("One-way direction must be nonzero")
        return shape


class Closure(Window):
    vertices: list[Point] = Field(min_length=3, max_length=256)

    def polygon(self):
        return Zone(vertices=self.vertices).polygon()


class Aisle(Spec):
    start: Point
    end: Point
    width: Positive

    def polygon(self):
        x, y = self.start
        u, v = self.end
        length = hypot(u - x, v - y)
        if not length:
            raise ValueError("Aisle endpoints must differ")
        dx, dy = (
            -(v - y) * self.width / (2 * length),
            (u - x) * self.width / (2 * length),
        )
        return Polygon(
            [(x + dx, y + dy), (u + dx, v + dy), (u - dx, v - dy), (x - dx, y - dy)]
        )


class AccessPolicy(Spec):
    admission: Literal["arrival", "scheduled", "fixed", "eta", "progress"] = "arrival"
    lease_s: Positive = 8
    cooldown_s: Positive = 3
    aging: Positive = 0.5
    staging: Literal["hold", "designated"] = "hold"
    parking: Literal["stay", "clear", "designated"] = "stay"
    waiting_positions: list[Point] = Field(default_factory=list, max_length=100)
    parking_positions: list[Point] = Field(default_factory=list, max_length=200)


class Weights(Spec):
    throughput: Rate = 1
    latency: Rate = 1
    tail: Rate = 1
    deadline: Rate = 2
    energy: Rate = 0.5
    congestion: Rate = 1
    availability: Rate = 0.5
    fairness: Rate = 0.5

    @model_validator(mode="after")
    def check(self):
        if not sum(self.model_dump().values()):
            raise ValueError("At least one weight must be positive")
        return self

    def normalized(self):
        values = self.model_dump()
        total = sum(values.values())
        return {k: v / total for k, v in values.items()}


class Strategy(Spec):
    lane_admission: bool = False
    roster: bool = False
    weights: Weights = Field(default_factory=Weights)
    coordination: Literal["aged", "rotate", "urgent"] = "aged"
    predictive: bool = False
    optimize: bool = False
    solver_ms: Rate = 100
    batch_limit: int = Field(default=40, ge=1, le=200)
    routing: Literal[
        "legacy", "distance", "time", "traffic", "reservation", "energy", "orthogonal"
    ] = "legacy"
    energy_price: Rate = 0
    wait_price: Rate = 1
    dynamic: bool = False
    minimum: int = Field(default=1, ge=1, le=200)
    maximum: int = Field(default=200, ge=1, le=200)
    smart_parking: bool = False


class Layout(Scenario):
    intersections: list[Zone] = Field(default_factory=list, max_length=16)
    strategy: Strategy = Field(default_factory=Strategy)
    access: AccessPolicy = Field(default_factory=AccessPolicy)
    version: Literal[4, 5] = 4
    substeps: int = Field(default=5, ge=1, le=50)
    reservation: Literal["timed", "whole"] = "timed"
    objective: Literal["time", "energy"] = "time"
    width: float = Field(default=20, gt=0, le=500)
    height: float = Field(default=20, gt=0, le=500)
    resolution: float = Field(default=0.6, ge=0.1, le=10)
    obstacles: list[Structure] = Field(default_factory=list, max_length=500)
    robots: list[RobotSpec] = Field(min_length=1, max_length=200)
    chargers: list[Berths] = Field(min_length=1, max_length=100)
    services: list[Berths] = Field(default_factory=list, max_length=100)
    demand: PhysicalDemand = Field(default_factory=PhysicalDemand)
    orders: list[Job] | None = Field(default=None, max_length=1000)
    zones: list[Zone] = Field(default_factory=list, max_length=100)
    aisles: list[Aisle] = Field(default_factory=list, max_length=100)
    closures: list[Closure] = Field(default_factory=list, max_length=100)
    one_way: tuple[()] = ()
    cell_m: Literal[1] = 1

    @model_validator(mode="after")
    def check(self):
        boundary = box(0, 0, self.width, self.height)
        if self.width / self.resolution * self.height / self.resolution > 250000:
            raise ValueError("Increase navigation resolution for this floor")
        collections = (
            [r.id for r in self.robots],
            [r.cell for r in self.robots],
            [o.id for o in self.orders or []],
            [o.id for o in self.obstacles],
        )
        if any(len(items) != len(set(items)) for items in collections):
            raise ValueError(
                "Robot, start, job and structure identifiers must be unique"
            )
        obstacles = []
        for item in self.obstacles:
            shape = item.polygon()
            if not boundary.covers(shape) or any(
                shape.intersection(other).area > 0 for other in obstacles
            ):
                raise ValueError(
                    f"{item.id}: structure overlaps another or exceeds the floor"
                )
            obstacles.append(shape)
        for item in [*self.intersections, *self.zones, *self.aisles, *self.closures]:
            if not boundary.covers(item.polygon()):
                raise ValueError("Zone, closure or aisle extends beyond the floor")
        if self.strategy.minimum > min(len(self.robots), self.strategy.maximum):
            raise ValueError("Invalid operational fleet bounds")
        if self.strategy != Strategy() and all(
            u.profile.motion == "ideal" for u in self.robots
        ):
            raise ValueError("Fleet intelligence requires a finite drive")
        if self.intersections and any(r.profile.motion == "ideal" for r in self.robots):
            raise ValueError("Intersections require finite drives")
        if any(z.direction or z.allowed_models is not None for z in self.intersections):
            raise ValueError("Use plain polygons for intersections")
        policy = self.access
        if policy != AccessPolicy() and all(
            u.profile.motion == "ideal" for u in self.robots
        ):
            raise ValueError("Access policies require a finite-motion fleet")
        if policy.staging == "designated" and (
            not policy.waiting_positions or policy.admission == "arrival"
        ):
            raise ValueError(
                "Designated staging requires scheduled access and waiting positions"
            )
        if policy.parking == "designated" and not policy.parking_positions:
            raise ValueError("Provide designated parking positions")
        spaces = policy.waiting_positions + policy.parking_positions
        ports = {p for station in self.services + self.chargers for p in station.cells}
        ports.update(self.demand.pickups + self.demand.deliveries)
        ports.update(p for j in self.orders or [] for p in (j.pickup, j.delivery))
        if len(set(spaces)) != len(spaces) or ports.intersection(spaces):
            raise ValueError(
                "Waiting and parking positions must be distinct from each other and service locations"
            )
        points = spaces + (
            [r.cell for r in self.robots] + self.demand.pickups + self.demand.deliveries
        )
        for group in (self.chargers, self.services):
            berths = [p for station in group for p in station.cells]
            if len(set(berths)) != len(berths) or any(
                st.capacity > len(st.cells) for st in group
            ):
                raise ValueError("Each capacity slot requires a distinct berth")
            points.extend(berths)
        for order in self.orders or []:
            points.extend((order.pickup, order.delivery))
        if any(lo > hi for lo, hi in (self.demand.load, self.demand.unload)):
            raise ValueError("Invalid service duration range")
        for p in map(GeoPoint, points):
            if not boundary.contains(p) or any(o.covers(p) for o in obstacles):
                raise ValueError("Spawn, order or station lies outside free floor")
        return self
