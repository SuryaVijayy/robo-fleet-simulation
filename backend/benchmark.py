"""Run twice from realized inputs and fail on any divergence or unsafe movement."""

import json
from dataclasses import replace
from pathlib import Path
from time import perf_counter

from warehouse.fleet.engine import Engine
from warehouse.fleet.export import csv_text, inputs_for, replay, report, tables
from warehouse.fleet.workload import generate

WALLS = [
    (x + i, y + j)
    for x in (3, 7, 11, 15)
    for y in (2, 8, 14)
    for i in range(2)
    for j in range(4)
]


def verify(data):
    last = {}
    for frame in data["frames"]:
        cells = {r["id"]: r["cell"] for r in frame["robots"]}
        assert len(set(cells.values())) == len(cells)
        for i, (x, y) in cells.items():
            assert 0 <= x < 20 and 0 <= y < 20 and (x, y) not in WALLS
            if last:
                a, b = last[i]
                assert abs(a - x) + abs(b - y) <= 1
                assert all(
                    (last[j], cells[j]) != ((x, y), (a, b)) for j in cells if j != i
                )
        last = cells
    assert data["stop"] != "safety_stop"
    assert (
        sum(
            data["metrics"][k]
            for k in ("unreleased", "queued", "active", "delivered", "failed")
        )
        == 20
    )


def run():
    folder = Path(__file__).resolve().parent.parent / "benchmarks"
    folder.mkdir(exist_ok=True)
    rows = []
    for seed in (7, 42, 101):
        base = generate(obstacles=WALLS, size=8, count=20, ticks=1000, seed=seed)
        config = inputs_for(base)
        (folder / f"seed-{seed}.json").write_text(
            json.dumps(config, sort_keys=True) + "\n"
        )
        for size in (1, 4, 8):
            for policy in ("fifo", "nearest", "batch"):
                scenario = replace(base, robots=base.robots[:size], policy=policy)
                start = perf_counter()
                data = report(Engine(scenario).run())
                ms = round((perf_counter() - start) * 1000, 2)
                verify(data)
                assert data == replay(json.loads(json.dumps(data)))
                payload = json.dumps(
                    {**data, "csv": tables(data)}, separators=(",", ":")
                ).encode()
                rows.append(
                    dict(
                        seed=seed,
                        size=size,
                        policy=policy,
                        stop=data["stop"],
                        ticks=data["elapsed"],
                        **data["metrics"],
                        expansions=data["expansions"],
                        runtime_ms=ms,
                        bytes=len(payload),
                    )
                )
                print(
                    seed,
                    size,
                    policy,
                    data["stop"],
                    data["elapsed"],
                    data["metrics"]["delivered"],
                    ms,
                    flush=True,
                )
    (folder / "runs.csv").write_text(csv_text(rows).replace("\r\n", "\n"))


if __name__ == "__main__":
    run()
