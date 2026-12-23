from time import perf_counter

from pydantic import Field

from ..operations.results import Batch, metrics
from .engine import Engine
from .layout import Layout


def run(layout, *, check_clearance=False, diagnostics=False):
    start = perf_counter()
    engine = Engine(
        layout, check_clearance=check_clearance, diagnostics=diagnostics
    ).run()
    final = dict(metrics(engine))
    # Wall-clock values stay outside the deterministic trace.
    diagnostics = {
        "failed_plans": engine.plans["unreachable"] + engine.plans["budget"],
        "bounded_plans": engine.plans["budget"],
        "blocked_steps": engine.blocked_steps,
        "replans": engine.replans,
        "min_envelope_clearance_m": engine.clearance,
    }
    final.update(diagnostics)
    return {
        **({"diagnostics": engine.diagnostics} if diagnostics else {}),
        "version": "4.0",
        "inputs": layout.model_dump(mode="json"),
        "orders": [o.model_dump() for o in engine.orders],
        "frames": engine.frames,
        "events": engine.events,
        "metrics": final,
        "planning_ms": engine.planning_ms,
        "wall_ms": (perf_counter() - start) * 1000,
    }


class PhysicalBatch(Batch):
    scenarios: dict[str, Layout] = Field(min_length=1, max_length=12)
