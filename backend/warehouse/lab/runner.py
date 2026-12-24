"""Local process-per-trial scheduler. Only the parent publishes completed results."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from itertools import product
from math import prod
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from ..operations.model import Spec
from ..operations.results import estimate

ROOT = Path(__file__).resolve().parents[2]
TRIAL_SECONDS = 300
MAX_WORKERS = min(6, max(1, (os.cpu_count() or 2) - 1))


class Batch(Spec):
    cases: dict[str, dict] = Field(
        default_factory=lambda: {"default": {}}, min_length=1, max_length=100
    )
    axes: dict[str, list] = Field(default_factory=dict, max_length=10)
    seeds: list[int] = Field(default_factory=lambda: [42], min_length=1, max_length=100)
    workers: int = Field(default=2, ge=1, le=32)
    mode: Literal["full", "sampled", "events", "metrics"] = "metrics"
    every: int = Field(default=10, ge=1, le=1000)
    retries: int = Field(default=0, ge=0, le=3)

    @model_validator(mode="after")
    def check(self):
        if (
            "seed" in self.axes
            or len(set(self.seeds)) != len(self.seeds)
            or not 1
            <= len(self.seeds) * len(self.cases) * prod(map(len, self.axes.values()))
            <= 3000
        ):
            raise ValueError("Require distinct seeds and 1–3000 trials")
        return self


def revision():
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    return result.stdout.strip() or "unversioned"


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def jobs(batch, rev):
    for case, base in batch.cases.items():
        for values in product(*batch.axes.values()):
            config = base | dict(zip(batch.axes, values))
            config.pop("seed", None)
            for seed in batch.seeds:
                job = {
                    "case": case,
                    "config": config,
                    "seed": seed,
                    "mode": batch.mode,
                    "every": batch.every,
                    "revision": rev,
                    "config_hash": digest(config),
                }
                yield dict(job, id=digest(job))


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, allow_nan=False))
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text())


def rows(folder):
    return [read(p) for p in sorted(folder.glob("*.result"))]


def summary(results, batch=None):
    reference = next(iter(batch.cases)) if batch else None

    def axes(config):
        return digest({k: config[k] for k in batch.axes})

    controls = {
        (axes(r["config"]), r["seed"]): r["metrics"]
        for r in results
        if r["case"] == reference and "metrics" in r
    }
    groups = {}
    for r in results:
        groups.setdefault((r["case"], r["config_hash"]), []).append(r)
    out = []
    for (case, key), group in groups.items():
        ok = [r["metrics"] for r in group if "metrics" in r]
        out.append(
            {
                "case": case,
                "config_hash": key,
                "config": group[0]["config"],
                "failed": len(group) - len(ok),
                "completed": len(ok),
                "stats": {k: estimate([m[k] for m in ok]) for k in ok[0]} if ok else {},
            }
        )
        if batch and case != reference and ok:
            key_axes = axes(group[0]["config"])
            pairs = [
                (controls[key_axes, r["seed"]], r["metrics"])
                for r in group
                if "metrics" in r and (key_axes, r["seed"]) in controls
            ]
            out[-1]["reference"] = reference
            out[-1]["delta"] = {
                k: estimate(
                    [
                        m[k] - b[k]
                        for b, m in pairs
                        if m[k] is not None and b[k] is not None
                    ]
                )
                for k in ok[0]
            }
    return out


def execute(batch, folder, retry=False, progress=None, cancelled=None):
    folder.mkdir(parents=True, exist_ok=True)
    rev = revision()
    spec = folder / "batch.json"
    identity = batch.model_dump(exclude={"workers", "retries"})
    if spec.exists():
        old = read(spec)
        if old["identity"] != identity or old["revision"] != rev:
            raise ValueError("Use a new folder for changed inputs or revision")
    todo = {j["id"]: j for j in jobs(batch, rev)}
    save(
        spec,
        {
            "identity": identity,
            "revision": rev,
            "total": len(todo),
            "batch": batch.model_dump(),
        },
    )
    for r in rows(folder):
        if not (retry and "error" in r):
            todo.pop(r["id"], None)
    count = len(todo)
    live = {}
    attempts = {}
    limit = min(batch.workers, MAX_WORKERS, 2 if batch.mode == "full" else MAX_WORKERS)
    began = time.monotonic()

    def status(state):
        info = {
            "state": state,
            "pending": len(todo),
            "running": len(live),
            "workers": limit,
            "elapsed": time.monotonic() - began,
            "scheduled": count,
        }
        save(folder / "status.json", info)
        if progress:
            progress(info)

    try:
        status("running")
        while todo or live:
            if (folder / "cancel").exists() or (cancelled and cancelled()):
                break
            previous = len(live)
            while todo and len(live) < limit:
                k, j = todo.popitem()
                attempts[k] = attempts.get(k, 0) + 1
                save(folder / (k + ".job"), j)
                p = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "warehouse.lab.runner",
                        "--trial",
                        str((folder / (k + ".job")).resolve()),
                    ],
                    cwd=ROOT,
                    env=os.environ
                    | {
                        "OMP_NUM_THREADS": "1",
                        "OPENBLAS_NUM_THREADS": "1",
                        "MKL_NUM_THREADS": "1",
                    },
                )
                live[k] = (p, j, time.monotonic())
            if len(live) != previous:
                status("running")
            for k, (p, j, started) in list(live.items()):
                expired = (
                    p.poll() is None and time.monotonic() - started > TRIAL_SECONDS
                )
                if expired:
                    p.kill()
                    p.wait()
                if p.poll() is None:
                    continue
                del live[k]
                tmp = folder / (k + ".output")
                result = (
                    read(tmp)
                    if p.returncode == 0 and tmp.exists()
                    else {
                        "error": "Worker timeout"
                        if expired
                        else f"Worker exit {p.returncode}"
                    }
                )
                tmp.unlink(missing_ok=True)
                if "error" in result:
                    with (folder / "failures.jsonl").open("a") as f:
                        print(json.dumps(j | result), file=f)
                    if attempts[k] <= batch.retries:
                        todo[k] = j
                        continue
                save(folder / (k + ".result"), j | result | {"attempts": attempts[k]})
                (folder / (k + ".job")).unlink()
                status("running")
            time.sleep(0.04)
    finally:
        for p, _, _started in live.values():
            p.terminate()
            p.wait()
        for k in live:
            for ext in (".partial", ".output", ".job"):
                (folder / (k + ext)).unlink(missing_ok=True)
        todo.update({k: j for k, (_, j, _) in live.items()})
        live.clear()
        status("cancelled" if todo else "complete")
    results = rows(folder)
    save(folder / "summary.json", summary(results, batch))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--trial", type=Path)
    parser.add_argument("spec", nargs="?", type=Path)
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("--retry", action="store_true")
    args = parser.parse_args()
    if args.trial:
        from .record import measure

        try:
            result = measure(read(args.trial), args.trial)
        except Exception as exc:  # noqa: BLE001 - preserve trial failure
            result = {"error": f"{type(exc).__name__}: {exc}"}
        save(args.trial.with_suffix(".output"), result)
    else:
        if not args.spec or not args.folder:
            parser.error("provide spec.json and output folder")
        (args.folder / "cancel").unlink(missing_ok=True)
        execute(Batch.model_validate(read(args.spec)), args.folder, args.retry, print)
