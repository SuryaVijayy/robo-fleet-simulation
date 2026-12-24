"""Local decision workspace, sharing the experiment worker gate."""

from threading import Thread
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException

from ..lab.api import gate
from ..lab.design import Design, build
from ..lab.runner import ROOT, read, save
from .problem import Import, Problem
from .report import run
from .search import checkpoint

router = APIRouter(prefix="/api/decision")
STORE = ROOT / ".decisions"
PUBLISHED = ROOT.parent / "benchmarks" / "phase8"
CASES = [
    "sizing",
    "dispatch",
    "layout",
    "charging",
    "robust",
    "dispatch-random",
    "dispatch-adaptive",
]
active = None


def locate(key):
    try:
        path = STORE / str(UUID(key))
    except ValueError:
        raise HTTPException(404, "Unknown search") from None
    if not (path / "input.json").exists():
        raise HTTPException(404, "Unknown search")
    return path


def launch(p, path):
    if (
        p.budget * len(p.seeds)
        + (p.shortlist + 1) * len(p.holdout) * (1 + len(p.stress))
        > 500
    ):
        raise HTTPException(
            422, "Compute limit exceeded. Reduce run size or use the offline runner."
        )
    global active
    if not gate.acquire(blocking=False):
        raise HTTPException(409, "Local workers already busy")

    def work():
        global active
        try:
            run(p, path, STORE / "cache")
        except Exception as exc:  # noqa: BLE001 - display failed job
            save(path / "progress.json", {"state": "failed", "error": str(exc)})
        finally:
            active = None
            gate.release()

    try:
        checkpoint(p, path)
        (path / "cancel").unlink(missing_ok=True)
        save(path / "progress.json", {"state": "starting"})
        active = path
        Thread(target=work, daemon=True).start()
    except ValueError as exc:
        gate.release()
        raise HTTPException(409, str(exc)) from exc
    except BaseException:
        gate.release()
        raise
    return {"key": path.name}


@router.get("")
def index():
    return [k for k in CASES if (PUBLISHED / (k + ".json")).exists()] + [
        p.parent.name
        for p in sorted(STORE.glob("*/input.json"), key=lambda p: -p.stat().st_mtime)
    ]


@router.post("")
def create(p: Problem):
    return launch(p, STORE / str(uuid4()))


@router.get("/{key}")
def status(key: str):
    if key in CASES and (PUBLISHED / (key + ".json")).exists():
        return {"state": "published", "report": read(PUBLISHED / (key + ".json"))}
    path = locate(key)
    data = read(path / "progress.json")
    if data["state"] == "complete":
        data["report"] = read(path / "report.json")
    elif active != path and data["state"] not in ("failed", "cancelled"):
        data["state"] = "interrupted"
    return data


@router.post("/{key}/resume")
def resume(key: str):
    path = locate(key)
    return launch(Problem.model_validate(read(path / "input.json")["problem"]), path)


@router.post("/{key}/cancel")
def cancel(key: str):
    locate(key).joinpath("cancel").touch()
    return {"state": "stopping"}


@router.get("/{key}/layout/{candidate}")
def layout(key: str, candidate: str):
    report = status(key).get("report", {})
    for row in report.get("ranked", []):
        if row["id"] == candidate and row["samples"]:
            return build(Design(**row["config"], seed=report["problem"]["holdout"][0]))
    raise HTTPException(404, "No replayable design")


@router.post("/import")
def import_values(payload: Import):
    try:
        return payload.apply()
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
