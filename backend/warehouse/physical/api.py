from math import ceil, sqrt

from fastapi import APIRouter, HTTPException

from ..operations.results import batch, exports
from .engine import Engine
from .layout import Layout
from .results import PhysicalBatch, run

router = APIRouter(prefix="/api/physical")


@router.post("/validate")
def validate(layout: Layout, robot: int | None = None):
    try:
        engine = Engine(layout)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    result = {"valid": True, "layout": layout.model_dump(mode="json")}
    if robot is not None and 0 <= robot < len(layout.robots):
        unit = layout.robots[robot]
        shape = engine.table.shapes[unit.id]
        floor = engine.planner.floor
        pitch = max(layout.resolution, sqrt(layout.width * layout.height / 1600))
        blocked = []
        for x in range(ceil(layout.width / pitch)):
            for y in range(ceil(layout.height / pitch)):
                center = ((x + 0.5) * pitch, (y + 0.5) * pitch)
                if not floor.free(shape.footprint(center, unit.heading), shape.model):
                    blocked.append((x * pitch, y * pitch))
        result["clearance"] = {"pitch": pitch, "blocked": blocked, "robot": unit.id}
    return result


@router.post("/simulate")
def simulate(layout: Layout, diagnostics: bool = False, decisions: bool = False):
    if layout.ticks * len(layout.robots) * layout.substeps > 250000:
        raise HTTPException(
            422, "Compute limit exceeded. Reduce run size or use the offline runner."
        )
    try:
        data = run(
            layout,
            diagnostics="decisions" if decisions and not diagnostics else diagnostics,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {**data, "csv": exports(data)}


@router.post("/batch")
def compare(body: PhysicalBatch):
    size = sum(s.ticks * len(s.robots) for s in body.scenarios.values()) * len(
        body.seeds
    )
    if size > 100_000:
        raise HTTPException(
            422, "Use a headless run for batches above 100,000 robot-seconds"
        )
    try:
        data = batch(body, runner=run)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {**data, "csv": exports(data)}
