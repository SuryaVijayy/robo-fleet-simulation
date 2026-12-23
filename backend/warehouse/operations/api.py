from fastapi import APIRouter, HTTPException

from .model import Scenario
from .results import Batch, batch, exports, run

router = APIRouter(prefix="/api/operations")


def response(fn, body):
    try:
        data = fn(body)
        return {**data, "csv": exports(data)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/simulate")
def simulate(body: Scenario):
    return response(run, body)


@router.post("/batch")
def compare(body: Batch):
    if (
        sum(len(s.robots) * s.ticks for s in body.scenarios.values()) * len(body.seeds)
        > 500000
    ):
        raise HTTPException(
            422, "Use the headless runner for batches above 500,000 robot-seconds."
        )
    return response(batch, body)
