from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .decision.api import router as decisions
from .fleet_api import router
from .lab.api import router as experiments
from .model import Scenario
from .operations.api import router as operations
from .physical.api import router as physical
from .release_api import router as release
from .simulation import Run, simulate

app = FastAPI(title="Robo Fleet Simulation")
app.include_router(router)
app.include_router(operations)
app.include_router(experiments)
app.include_router(decisions)
app.include_router(physical)
app.include_router(release)
Point = tuple[StrictInt, StrictInt]


class Layout(BaseModel):
    model_config = ConfigDict(extra="forbid")
    width: StrictInt = 20
    height: StrictInt = 20
    start: Point
    goal: Point
    obstacles: list[Point] = Field(default_factory=list, max_length=10000)


@app.post("/api/simulate")
def run(layout: Layout) -> Run:
    try:
        scenario = Scenario(
            layout.width,
            layout.height,
            layout.start,
            layout.goal,
            frozenset(layout.obstacles),
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return simulate(scenario)
