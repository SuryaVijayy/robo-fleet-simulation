from time import perf_counter

from pydantic import Field

from ..operations.results import Batch, metrics
from .capacity import analyze
from .engine import Engine
from .layout import Layout


def run(layout, *, check_clearance=False, diagnostics=False):
    start = perf_counter()
    engine = Engine(
        layout, check_clearance=check_clearance, diagnostics=diagnostics
    ).run()
    final = dict(metrics(engine))
    # Wall-clock values stay outside the deterministic trace.
    counters = {
        "failed_plans": engine.plans["unreachable"] + engine.plans["budget"],
        "bounded_plans": engine.plans["budget"],
        "blocked_steps": engine.blocked_steps,
        "replans": engine.replans,
        **{
            kind: sum(e["kind"] == kind for e in engine.events)
            for kind in (
                "livelock",
                "starvation",
                "recovery_attempt",
                "recovery_success",
                "recovery_timeout",
                "recovery_no_escape",
            )
        },
        "recovery_pending": len(engine.coordinator.lease),
        "min_envelope_clearance_m": engine.clearance,
    }
    if hasattr(engine, "execution_s"):
        counters["reserved_empty_s"] = sum(
            g["empty"] for f in engine.frames for g in f["grants"]
        )
        for kind in ("grant_expired", "grant_reassigned", "assignment_fallback"):
            counters[kind] = sum(x["kind"] == kind for x in engine.events)
        due = [
            j for j in engine.orders if j.deadline is not None and j.release < engine.t
        ]
        counters["on_time"] = sum(
            engine.delivered.get(j.id, float("inf")) <= j.deadline for j in due
        )
        counters["deadline_orders"] = len(due)
        counters["intersection_wait_s"] = engine.crossings.wait_s
        counters["motion_s"] = engine.execution_s
        counters["invalidations"] = sum(
            e["kind"] == "trajectory_invalidated" for e in engine.events
        )
    final.update(counters)
    return {
        **({"capacity": analyze(engine)} if hasattr(engine, "execution_s") else {}),
        **({"diagnostics": engine.diagnostics} if diagnostics else {}),
        "version": "5.0" if hasattr(engine, "execution_s") else "4.0",
        "inputs": layout.model_dump(mode="json"),
        "orders": [o.model_dump() for o in engine.orders],
        "frames": engine.frames,
        "events": engine.events,
        "metrics": final,
        "planning_ms": engine.planning_ms,
        "planning_queries": sum(engine.plans.values()),
        **({"solver_ms": engine.solver_ms} if layout.strategy.optimize else {}),
        "wall_ms": (perf_counter() - start) * 1000,
    }


class PhysicalBatch(Batch):
    scenarios: dict[str, Layout] = Field(min_length=1, max_length=12)
