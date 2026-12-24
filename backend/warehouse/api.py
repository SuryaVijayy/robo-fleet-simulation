from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from .decision.api import router as decisions
from .fleet_api import router
from .lab.api import router as experiments
from .model import Scenario
from .operations.api import router as operations
from .physical.api import router as physical
from .release_api import router as release
from .simulation import Run, simulate

app = FastAPI(title="Robo Fleet Simulation", version="1.0.0")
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


@app.middleware("http")
async def local_limits(request, call_next):
    if request.method == "POST":
        limit = 2 * 1024**2
        size = request.headers.get("content-length", "")
        if (
            not size.isdecimal()
            or len(size) > 12
            or "transfer-encoding" in request.headers
        ):
            return JSONResponse(
                {"code": "length", "detail": "Send a fixed-length request"}, 411
            )
        if int(size) > limit:
            return JSONResponse(
                {"code": "payload", "detail": "Request exceeds 2 MiB"}, 413
            )
        if (
            int(size)
            and request.headers.get("content-type", "").split(";")[0].lower()
            != "application/json"
        ):
            return JSONResponse(
                {"code": "format", "detail": "Send application/json"}, 415
            )
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    issues = [{k: e[k] for k in ("loc", "msg", "type")} for e in exc.errors()[:20]]
    return JSONResponse({"code": "invalid_input", "detail": issues}, 422)
