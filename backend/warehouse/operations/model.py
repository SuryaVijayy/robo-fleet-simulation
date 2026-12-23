from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from ..fleet.model import MAX_ROBOTS

Cell = tuple[StrictInt, StrictInt]
Positive = Annotated[float, Field(gt=0)]
Rate = Annotated[float, Field(ge=0)]
Tick = Annotated[int, Field(ge=0, le=100000)]
Name = Annotated[str, Field(min_length=1, max_length=48)]
Policy = Literal["fifo", "nearest", "batch"]


class Spec(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, validate_default=True
    )


class Profile(Spec):
    model: Name = "Standard"
    width_m: Positive = 0.65
    length_m: Positive = 0.9
    speed_m_s: Positive = 1
    variability: float = Field(default=0.1, ge=0, le=0.95)
    payload_kg: Rate = 100
    capacity_wh: Positive = 120
    move_wh_s: Rate = 0.45
    idle_wh_s: Rate = 0.04
    charge_wh_s: Positive = 3
    mtbf_s: Rate = 600
    mttr_s: Positive = 15
    repair: Literal["fixed", "exponential", "uniform"] = "exponential"


class Unit(Spec):
    id: Name
    cell: Cell
    profile: Profile = Field(default_factory=Profile)
    initial_soc: float = Field(default=1, gt=0, le=1)
    failures: list[Tick] = Field(default_factory=list, max_length=100)


class Order(Spec):
    id: Name
    pickup: Cell
    delivery: Cell
    release: Tick = 0
    priority: int = 0
    kg: Rate = 10
    load: Tick = 2
    unload: Tick = 2


class Window(Spec):
    start: Tick
    end: Tick

    @model_validator(mode="after")
    def valid(self):
        if self.end <= self.start:
            raise ValueError("Window end must exceed start")
        return self


class Spike(Window):
    multiplier: float = Field(ge=0, le=100)


class Closure(Window):
    cell: Cell


class Station(Spec):
    cells: list[Cell] = Field(min_length=1, max_length=100)
    capacity: int = Field(default=1, ge=1, le=100)


class Demand(Spec):
    per_minute: float = Field(default=12, ge=0, le=600)
    spikes: list[Spike] = Field(default_factory=list, max_length=20)
    pickups: list[Cell] = Field(default_factory=list, max_length=100)
    deliveries: list[Cell] = Field(default_factory=list, max_length=100)
    rush_probability: float = Field(default=0.15, ge=0, le=1)
    load: tuple[Tick, Tick] = (1, 4)
    unload: tuple[Tick, Tick] = (1, 3)
    kg: Rate = 10


class Scenario(Spec):
    width: int = Field(default=20, ge=1, le=100)
    height: int = Field(default=20, ge=1, le=100)
    cell_m: Positive = 1
    obstacles: set[Cell] = Field(default_factory=set, max_length=10000)
    ticks: int = Field(default=180, ge=1, le=1000)
    seed: StrictInt = 42
    policy: Policy = "nearest"
    charging: Literal["fixed", "opportunity"] = "fixed"
    threshold: float = Field(default=0.25, ge=0, lt=1)
    opportunity: float = Field(default=0.7, ge=0, le=1)
    robots: list[Unit] = Field(min_length=1, max_length=MAX_ROBOTS)
    chargers: list[Station] = Field(min_length=1, max_length=100)
    services: list[Station] = Field(default_factory=list, max_length=100)
    demand: Demand = Field(default_factory=Demand)
    orders: list[Order] | None = Field(default=None, max_length=1000)
    closures: list[Closure] = Field(default_factory=list, max_length=100)
    one_way: list[tuple[Cell, Cell]] = Field(default_factory=list, max_length=1000)

    @model_validator(mode="after")
    def check(self):
        def unique(items):
            if len(items) != len(set(items)):
                raise ValueError("Duplicate IDs or cells")

        unique([r.id for r in self.robots])
        unique([r.cell for r in self.robots])
        unique([o.id for o in self.orders or []])
        locations = (
            [r.cell for r in self.robots] + self.demand.pickups + self.demand.deliveries
        )
        locations.extend(c.cell for c in self.closures)
        for station in self.chargers + self.services:
            if station.capacity > len(station.cells):
                raise ValueError("Provide a distinct berth for each server")
            locations.extend(station.cells)
        for group in [self.chargers, self.services]:
            unique([p for s in group for p in s.cells])
        for a, b in self.one_way:
            if abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1 or (b, a) in self.one_way:
                raise ValueError("One-way edges must join adjacent cells consistently")
            locations.extend((a, b))
        for order in self.orders or []:
            locations.extend((order.pickup, order.delivery))
        if any(lo > hi for lo, hi in (self.demand.load, self.demand.unload)):
            raise ValueError("Invalid service duration range")
        if self.obstacles.intersection(locations) or any(
            not (0 <= x < self.width and 0 <= y < self.height)
            for x, y in [*locations, *self.obstacles]
        ):
            raise ValueError("Invalid warehouse coordinates")
        return self
