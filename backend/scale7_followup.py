"""Longer, ten-seed replication on the two-slot apron, up to the existing horizon cap."""

import sys
from pathlib import Path

from capacity_benchmark import SEEDS
from scale7_benchmark import OUT
from warehouse.lab.runner import Batch, execute, save, summary
from warehouse.operations.results import estimate

if __name__ == "__main__":
    spec = Batch(
        cases={"apron": {"warm": 100, "observe": 720, "drain": 180, "active": 2}},
        axes={"fleet": [16, 100, 200], "rate": [3, 5]},
        seeds=list(SEEDS),
        workers=5,
    )
    rows = execute(spec, Path(sys.argv[1]), progress=lambda x: print(x, flush=True))
    values = {
        (r["config"]["fleet"], r["config"]["rate"], r["seed"]): r["metrics"]
        for r in rows
        if "metrics" in r
    }
    delta = []
    for n in (16, 100, 200):
        pairs = [
            (values[n, 3, s], values[n, 5, s])
            for s in SEEDS
            if (n, 3, s) in values and (n, 5, s) in values
        ]
        delta.append(
            dict(
                fleet=n,
                **{
                    k: estimate(
                        [b[k] - a[k] for a, b in pairs if None not in (a[k], b[k])]
                    )
                    for k in [
                        "throughput_h",
                        "completion",
                        "growth_h",
                        "on_time",
                        "p95_s",
                        "ms_tick",
                    ]
                },
            )
        )
    save(
        OUT / "followup.json",
        {
            "spec": spec.model_dump(),
            "runs": rows,
            "summary": summary(rows),
            "five_minus_three": delta,
        },
    )
