from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from .lab.design import Design, build
from .lab.runner import ROOT

router = APIRouter(prefix="/api/release")


@router.get("/{study}")
def evidence(study: Literal["pilot", "shift", "dock_probe", "confirmation"]):
    return FileResponse(
        ROOT.parent / "benchmarks" / "release" / (study + ".json"),
        filename=study + ".json",
    )


@router.post("/design")
def generate(body: Design):
    try:
        return build(body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
