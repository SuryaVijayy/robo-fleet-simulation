"""Matched 2x2 intervention on the original dense floor, no extra floor space."""

from concurrent.futures import ProcessPoolExecutor

from capacity_benchmark import SEEDS, warehouse
from scale7_benchmark import OUT
from warehouse.lab.runner import save
from warehouse.operations.results import estimate
from warehouse.physical.capacity import analyze
from warehouse.physical.engine import Engine
from warehouse.physical.layout import Layout


def run(args):
    n, seed, park, limit, *extra = args
    data, *_ = warehouse(12, seed, density="dense", size=n)
    data["access"] = {"admission": "scheduled", "parking": "clear"}
    if limit:
        data["strategy"] = {"roster": True, "maximum": 2}
    if park:
        # Keep vertical spines and both cross aisles open.
        cells = [(5, 2), (11, 2)] + [
            (x, 2.55 + 0.99 * j)
            for j in range(12)
            for x in (0.8, 2, 3.2, 6.6, 8, 9.4, 12.8, 14, 15.2)
        ]
        for robot, p in zip(data["robots"], cells):
            robot["cell"] = p
    if extra:
        from warehouse.operations.demand import orders
        from warehouse.physical.layout import Job

        routing, extended = extra
        data.setdefault("strategy", {})["routing"] = routing
        if extended:
            data.update(ticks=360, orders=None)
            jobs = orders(Layout.model_validate(data), locations=(), order_type=Job)
            data.update(ticks=480, orders=jobs)
    engine = Engine(Layout.model_validate(data), True).run()
    return dict(
        n=n,
        seed=seed,
        park=park,
        limit=limit,
        collisions=sum(f["collisions"] for f in engine.frames),
        min_gap=engine.clearance,
        **(analyze(engine, 60, 360) if extra and extended else analyze(engine))[
            "summary"
        ],
    )


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        runs = list(
            pool.map(
                run,
                [
                    (n, s, p, l)
                    for n in (64, 100)
                    for s in SEEDS
                    for p in (False, True)
                    for l in (False, True)
                ],
            )
        )
    results = []
    for n in (64, 100):
        for p in (False, True):
            for l in (False, True):
                group = [
                    x for x in runs if (x["n"], x["park"], x["limit"]) == (n, p, l)
                ]
                results.append(
                    {
                        "n": n,
                        "park": p,
                        "limit": l,
                        "completed": estimate([x["completed"] for x in group]),
                        "completion": estimate([x["completion"] for x in group]),
                    }
                )
    save(OUT / "dense_parking.json", {"runs": runs, "results": results})
