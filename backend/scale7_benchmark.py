"""Operational and compute scaling. Use a fresh checkpoint directory per revision."""

import sys
from pathlib import Path
from time import perf_counter

from warehouse.lab.runner import Batch, execute, read, save, summary
from warehouse.operations.results import estimate

OUT = Path(__file__).resolve().parents[1] / "benchmarks" / "scale7"
SEEDS = [7, 42, 101, 137, 211, 307]
SIZES = [6, 16, 32, 64, 100, 200]


def study():
    base = {"warm": 60, "observe": 300, "drain": 120, "active": 2, "rate": 5}
    cases = {}
    for n in SIZES:
        cases[f"fixed-{n}"] = base | {"fleet": n}
        cases[f"area-{n}"] = base | {"fleet": n, "height": max(12, n * 0.5)}
        cases[f"capacity-{n}"] = base | {
            "fleet": n,
            "capacity": 1 if n < 32 else 2,
            "active": 2 if n < 32 else 4,
            "rate": 10,
        }
    for n in [16, 64, 100, 200]:
        cases[f"road-{n}"] = base | {"fleet": n, "placement": "corridor"}
        cases[f"all-{n}"] = base | {"fleet": n, "active": n}
    for rate in [1, 3, 8, 12]:
        cases[f"rate-{rate}"] = base | {"fleet": 16, "rate": rate}
    for key, change in {
        "narrow": {"topology": "aisle", "corridor": 1.3},
        "wide": {"topology": "aisle", "corridor": 3},
        "loop": {"topology": "loop"},
        "mixed": {"mixed": True},
        "fault": {"fault": True},
        "capacity-only": {"capacity": 2},
        "insufficient": {"height": 10},
    }.items():
        cases[key] = base | {"fleet": 16} | change
    return Batch(cases=cases, seeds=SEEDS, workers=5)


def compare(rows):
    lookup = {(r["case"], r["seed"]): r["metrics"] for r in rows if "metrics" in r}
    out = []
    for case in sorted({r["case"] for r in rows}):
        if case.startswith("fixed-"):
            continue
        ref = "fixed-" + (
            case.split("-")[1]
            if case.startswith(("area-", "all-", "road-", "capacity-"))
            and case != "capacity-only"
            else "16"
        )
        pairs = [
            (lookup[ref, s], lookup[case, s])
            for s in SEEDS
            if (ref, s) in lookup and (case, s) in lookup
        ]
        out.append(
            {
                "case": case,
                "reference": ref,
                "delta": {
                    k: estimate(
                        [
                            y[k] - x[k]
                            for x, y in pairs
                            if x[k] is not None and y[k] is not None
                        ]
                    )
                    for k in pairs[0][0]
                }
                if pairs
                else {},
            }
        )
    return out


def main(folder):
    OUT.mkdir(exist_ok=True)
    batch = study()
    save(OUT / "design.json", batch.model_dump())
    rows = execute(batch, folder / "study", progress=lambda i: print(i, flush=True))
    save(OUT / "runs.json", rows)
    save(OUT / "summary.json", summary(rows))
    save(OUT / "paired.json", compare(rows))
    trials = []
    for mode, workers in [
        ("metrics", 1),
        ("metrics", 2),
        ("metrics", 4),
        ("events", 2),
        ("sampled", 2),
        ("full", 2),
    ]:
        spec = Batch(
            cases={
                "compute": {
                    "fleet": 64,
                    "warm": 30,
                    "observe": 120,
                    "drain": 30,
                    "active": 2,
                }
            },
            seeds=SEEDS,
            mode=mode,
            workers=workers,
        )
        directory = folder / f"{mode}-{workers}"
        timing = directory / "timing.json"
        if timing.exists():
            trials.append(read(timing))
            continue
        # A partially completed group would inflate runs/min on resume.
        # Time a fresh replicate, retaining the interrupted checkpoints.
        i = 0
        target = directory
        while target.exists():
            i += 1
            target = directory.with_name(directory.name + f"-repeat-{i}")
        start = perf_counter()
        group = execute(spec, target)
        elapsed = perf_counter() - start
        assert all("metrics" in r for r in group)
        trials.append(
            {
                "mode": mode,
                "workers": workers,
                "seconds": elapsed,
                "runs_per_min": 60 * len(group) / elapsed,
                "rows": group,
            }
        )
        save(timing, trials[-1])
    save(OUT / "compute.json", trials)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
