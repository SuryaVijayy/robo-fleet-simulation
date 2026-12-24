"""Local single-server workspace. Workers never share an engine or replay."""

import json
from threading import Lock, Thread
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response

from .runner import ROOT, Batch, execute, jobs, read, revision, rows, save, summary

router = APIRouter(prefix="/api/experiments")
STORE = ROOT / ".experiments"
gate = Lock()
active = None


def locate(key: UUID):
    path = STORE / str(key)
    if not (path / "input.json").exists():
        raise HTTPException(404, "Unknown experiment")
    return path


def launch(path, batch, retry):
    if sum(1 for _ in jobs(batch, "")) * (batch.retries + 1) > (
        32 if batch.mode == "full" else 500
    ):
        raise HTTPException(
            422, "Compute limit exceeded. Reduce run size or use the offline runner."
        )
    global active
    if not gate.acquire(blocking=False):
        raise HTTPException(409, "A local batch is already running")

    def work():
        global active
        try:
            execute(batch, path, retry)
        except Exception as exc:  # noqa: BLE001 - report controller failures to the workspace
            save(path / "status.json", {"state": "failed", "error": str(exc)})
        finally:
            active = None
            gate.release()

    try:
        path.mkdir(parents=True, exist_ok=True)
        (path / "cancel").unlink(missing_ok=True)
        save(path / "input.json", batch.model_dump())
        save(path / "status.json", {"state": "starting"})
        active = path
        Thread(target=work, daemon=True).start()
    except BaseException:
        active = None
        gate.release()
        raise
    return {"key": path.name}


@router.get("")
def history():
    return [
        p.parent.name
        for p in sorted(
            STORE.glob("*/input.json"), key=lambda p: p.stat().st_mtime, reverse=True
        )
    ]


@router.post("")
def submit(batch: Batch):
    return launch(STORE / str(uuid4()), batch, False)


@router.get("/study")
def study():
    root = ROOT.parent / "benchmarks" / "scale7"
    results = read(root / "runs.json")
    groups = summary(results)
    comparisons = {item["case"]: item for item in read(root / "paired.json")}
    for g in groups:
        if g["case"] in comparisons:
            g.update(comparisons[g["case"]])
    return {
        "status": {"state": "published"},
        "spec": read(root / "design.json"),
        "total": len(results),
        "rows": results,
        "groups": groups,
    }


@router.get("/{key}")
def detail(key: UUID):
    path = locate(key)
    state = read(path / "status.json")
    if active != path and state["state"] in ("running", "starting"):
        state["state"] = "interrupted"
    results = rows(path)
    spec = Batch.model_validate(read(path / "input.json"))
    return {
        "status": state,
        "total": len({j["id"] for j in jobs(spec, "")}),
        "spec": spec.model_dump(),
        "rows": results,
        "groups": summary(results, spec),
    }


@router.post("/{key}/cancel")
def stop(key: UUID):
    locate(key).joinpath("cancel").touch()
    return {"state": "stopping"}


@router.post("/{key}/resume")
def resume(key: UUID, retry: bool = False):
    path = locate(key)
    if (path / "batch.json").exists() and read(path / "batch.json")[
        "revision"
    ] != revision():
        raise HTTPException(409, "Software revision changed. Start a new batch.")
    return launch(path, Batch.model_validate(read(path / "input.json")), retry)


@router.get("/{key}/export")
def export(key: UUID, stats: bool = False):
    data = rows(locate(key))
    name = "summary" if stats else "runs"
    return Response(
        json.dumps(
            summary(data, Batch.model_validate(read(locate(key) / "input.json")))
            if stats
            else data
        ),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{name}-{key}.json"'},
    )


@router.get("/{key}/trace/{trial}")
def trace(key: UUID, trial: str):
    path = locate(key)
    if len(trial) != 64 or any(c not in "0123456789abcdef" for c in trial):
        raise HTTPException(404)
    file = path / (trial + ".jsonl.gz")
    if not file.exists():
        raise HTTPException(404)
    return FileResponse(file, filename=file.name)
