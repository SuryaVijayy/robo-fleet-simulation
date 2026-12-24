"""Paired dispatch and geometry controls, independent of optimization."""

import sys
from pathlib import Path

from warehouse.lab.design import Design, build
from warehouse.lab.runner import Batch, execute, save, summary
from warehouse.physical.budget import mass
from warehouse.physical.engine import Engine
from warehouse.physical.timed import envelope

OUT = Path(__file__).resolve().parents[1] / "benchmarks" / "phase8"


def egress(d):
    e = Engine(build(d))
    rows = {}
    for r in e.bots.values():
        target = min(e.s.demand.pickups, key=lambda p: abs(p[1] - r.cell[1]))
        edges = e.lattice.edges(r.p, r.cell, target, e.table.headings[r.id], mass(r))
        if not edges:
            rows[r.id] = None
            continue
        m = edges[0][0]
        rows[r.id] = sorted(
            e.table.conflicts(r.id, envelope(e.table.shapes[r.id], m, m.began, m.due))
        )
    return rows


if __name__ == "__main__":
    base = {
        "fleet": 16,
        "active": 4,
        "lanes": 4,
        "capacity": 4,
        "rate": 12,
        "paired_lanes": True,
        "strategy": {"lane_admission": True},
        "warm": 60,
        "observe": 300,
        "drain": 120,
        "access": {"parking": "stay"},
    }
    cases = {
        name: base | changes
        for name, changes in {
            "four": {},
            "two": {"active": 2},
            "one_slot": {"capacity": 1},
            "road": {"placement": "corridor"},
            "spaced": {"pitch": 2.4},
            "unmetered": {"strategy": {}},
            "cross": {"paired_lanes": False},
            "six": {"lanes": 6, "active": 6, "capacity": 6},
            "blocked": {"height": 12},
        }.items()
    }
    b = Batch(cases=cases, seeds=[7, 42, 101, 137, 211, 307], workers=5)
    result = execute(b, Path(sys.argv[1]))
    OUT.mkdir(exist_ok=True)
    save(
        OUT / "regions.json",
        {
            "spec": b.model_dump(),
            "runs": result,
            "groups": summary(result, b),
            "egress": {
                k: egress(Design(**cases[k])) for k in ["four", "road", "spaced"]
            },
        },
    )
