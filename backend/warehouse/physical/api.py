from fastapi import APIRouter, HTTPException
from pydantic import Field

from ..operations.results import Batch, batch, exports
from .engine import Engine
from .layout import Layout
from .results import run

router = APIRouter(prefix="/api/physical")


class PhysicalBatch(Batch):
    scenarios: dict[str, Layout] = Field(min_length=1, max_length=12)


@router.post("/validate")
def validate(layout: Layout):
    try:
        Engine(layout)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"valid": True, "layout": layout.model_dump(mode="json")}


@router.post("/simulate")
def simulate(layout: Layout):
    try:
        data = run(layout)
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
