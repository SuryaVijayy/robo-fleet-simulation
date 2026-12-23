from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .fleet.engine import Engine
from .fleet.export import report, tables
from .fleet.model import MAX_ROBOTS, Order, Start
from .fleet.workload import generate

router = APIRouter(prefix="/api/fleet")
Point = tuple[StrictInt, StrictInt]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Placement(Input):
    id: str = Field(min_length=1, max_length=40)
    cell: Point


class Job(Input):
    id: str = Field(min_length=1, max_length=40)
    pickup: Point
    delivery: Point
    release: StrictInt = 0


class Experiment(Input):
    width: StrictInt = 20
    height: StrictInt = 20
    obstacles: list[Point] = Field(default_factory=list, max_length=10000)
    size: StrictInt = Field(default=4, ge=1, le=MAX_ROBOTS)
    count: StrictInt = 20
    robots: list[Placement] | None = Field(default=None, max_length=MAX_ROBOTS)
    orders: list[Job] | None = Field(default=None, max_length=100)
    policy: Literal["fifo", "nearest", "batch"] = "fifo"
    ticks: StrictInt = 300
    seed: StrictInt = 42


@router.post("/simulate")
def simulate_fleet(body: Experiment):
    params = body.model_dump()
    if body.robots is not None:
        params["robots"] = [Start(**r) for r in params["robots"]]
    if body.orders is not None:
        params["orders"] = [Order(**o) for o in params["orders"]]
    try:
        scenario = generate(**params)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    data = report(Engine(scenario).run())
    return {**data, "csv": tables(data)}
