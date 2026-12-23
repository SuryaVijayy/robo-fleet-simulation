"""Immutable experiment inputs, mutable per-run state and recorded events."""

from dataclasses import dataclass
from typing import Literal

from ..model import Cell

MAX_ROBOTS = 100

State = Literal["idle", "assigned", "moving", "waiting", "completed"]


@dataclass(frozen=True)
class Order:
    id: str
    pickup: Cell
    delivery: Cell
    release: int = 0


@dataclass(frozen=True)
class Start:
    id: str
    cell: Cell


@dataclass(frozen=True)
class Scenario:
    width: int
    height: int
    obstacles: frozenset[Cell]
    robots: tuple[Start, ...]
    orders: tuple[Order, ...]
    seed: int = 0
    policy: str = "fifo"
    ticks: int = 300

    def __post_init__(self):
        for n, cap in [
            (self.width, 100),
            (self.height, 100),
            (self.ticks, 1000),
            (len(self.robots), MAX_ROBOTS),
            (len(self.orders), 100),
        ]:
            if type(n) is not int or not 1 <= n <= cap:
                raise ValueError(f"Expected 1–{cap}, received {n}")
        if (
            self.policy not in ("fifo", "nearest", "batch")
            or type(self.seed) is not int
        ):
            raise ValueError("Invalid policy or seed")
        for group in (self.robots, self.orders):
            ids = {x.id for x in group}
            if len(ids) != len(group) or any(
                not isinstance(i, str) or not i.strip() for i in ids
            ):
                raise ValueError("IDs must be unique and nonempty")
        starts = {r.cell for r in self.robots}
        if len(starts) != len(self.robots):
            raise ValueError("Robots cannot share a start")
        points = starts | {p for o in self.orders for p in (o.pickup, o.delivery)}
        if points & self.obstacles:
            raise ValueError("Endpoints and starts must be open")
        if any(type(o.release) is not int or o.release < 0 for o in self.orders):
            raise ValueError("Release ticks must be nonnegative integers")
        for x, y in points | self.obstacles:
            if (
                type(x) is not int
                or type(y) is not int
                or not (0 <= x < self.width and 0 <= y < self.height)
            ):
                raise ValueError("Invalid grid cell")

    def neighbors(self, p):
        x, y = p
        for a, b in ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)):
            if (
                0 <= a < self.width
                and 0 <= b < self.height
                and (a, b) not in self.obstacles
            ):
                yield a, b


@dataclass
class Robot:
    id: str
    cell: Cell
    state: State = "idle"
    task: Order | None = None
    loaded: bool = False
    idle_since: int = 0
    assigned_at: int = 0
    waits: int = 0

    @property
    def target(self):
        if self.task:
            return self.task.delivery if self.loaded else self.task.pickup


@dataclass(frozen=True)
class Event:
    tick: int
    kind: str
    robot: str = ""
    task: str = ""
    detail: str = ""
