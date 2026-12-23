"""Reproduce Phase 6 with its own engine and a read-only observer."""

import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import capacity_profile as archive
from capacity_benchmark import warehouse
from intelligence_benchmark import inputs

OUT = archive.OUT.parent / "scale7"


def probe(root, data):
    sys.path.insert(0, root)
    from shapely.geometry import box
    from shapely.ops import unary_union

    from warehouse.physical import engine
    from warehouse.physical.layout import Layout

    assert Path(engine.__file__).is_relative_to(root)
    e = engine.Engine(Layout.model_validate(data), True)
    shape = next(iter(e.table.shapes.values()))
    regions = list(e.table.regions.values())
    floor = box(0, 0, e.s.width, e.s.height)
    # Fixed idle poses, disk proxy for arbitrary yaw. Count disconnected pieces.
    radius = shape.radius + shape.clearance
    free = floor.buffer(-radius).difference(
        unary_union([p.buffer(radius) for p in regions])
    )
    stats = Counter()
    series = []
    while e.t < e.s.ticks:
        f = e.step()
        rows = {r["id"]: r for r in f["robots"]}
        edges = [(r["id"], k) for r in rows.values() for k in r["blockers"]]
        for _, k in edges:
            b = rows[k]
            stats[
                "edge_move"
                if b["move"]
                else "edge_assigned"
                if b["task"]
                else "edge_idle"
            ] += 1
        stats.update(r["state"] for r in rows.values())
        if e.t % 5 == 0:
            series.append(
                {
                    "t": e.t,
                    "edges": edges,
                    "busy": sum(bool(r["task"]) for r in rows.values()),
                    "active": len(f["active"]),
                    "grants": len(f["grants"]),
                    "waiting": len(e.access.queue),
                    "delivered": len(e.delivered),
                    "meters": sum(r["distance_m"] for r in rows.values()),
                }
            )
    counts = Counter(x["kind"] for x in e.events)
    return {
        "occupied": sum(p.area for p in regions) / floor.area,
        "components": len(getattr(free, "geoms", [free])),
        "events": dict(counts),
        "plans": dict(e.plans),
        "states": dict(stats),
        "series": series,
        "completed": len(e.delivered),
        "collisions": sum(f["collisions"] for f in e.frames),
    }


def trial(item):
    root, n, seed, arm = item
    body, *_ = warehouse(12, seed, density="dense", size=n)
    data, _ = inputs(
        "dense" + str(n), body, "bundle" if arm == "bundle" else "baseline"
    )
    if arm == "four":
        data["robots"] = data["robots"][:4]
    if arm == "whole":
        data["reservation"] = "whole"
    if arm == "arrival":
        data["access"]["admission"] = "arrival"
    if arm == "capacity":
        for s in data["services"]:
            s["capacity"] = 2
    if arm == "spread":
        for s in data["services"]:
            for x, y in list(s["cells"]):
                s["cells"].append([x + 2, y])
        for i, j in enumerate(data["orders"]):
            if i % 2:
                for key in ["pickup", "delivery"]:
                    j[key][0] += 2
    raw = subprocess.check_output(
        [sys.executable, __file__, str(root)], input=json.dumps(data), text=True
    )
    return dict(n=n, seed=seed, arm=arm, **json.loads(raw))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(json.dumps(probe(sys.argv[1], json.load(sys.stdin))))
    else:
        OUT.mkdir(exist_ok=True)
        archive.BASE = "5fd4d53"
        with archive.archived() as root, ThreadPoolExecutor(4) as pool:
            rows = list(
                pool.map(
                    trial,
                    [
                        (root, n, s, a)
                        for n in [64, 100]
                        for s in [7, 42, 101]
                        for a in [
                            "baseline",
                            "bundle",
                            "whole",
                            "four",
                            "capacity",
                            "arrival",
                            "spread",
                        ]
                    ],
                )
            )
        (OUT / "probe.json").write_text(json.dumps(rows))
