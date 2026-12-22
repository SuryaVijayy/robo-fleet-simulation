from dataclasses import dataclass
from time import perf_counter_ns
from typing import Literal

from .model import Cell, Scenario
from .pathfinding import search


@dataclass(frozen=True)
class Run:
    status: Literal["found", "unreachable"]
    path: tuple[Cell, ...]
    path_length: int | None
    expanded_nodes: int
    computation_ms: float


def simulate(scenario: Scenario) -> Run:
    """Position at tick t is path[t]. An empty path indicates no feasible run."""
    start = perf_counter_ns()
    result = search(scenario)
    elapsed = (perf_counter_ns() - start) / 1_000_000
    return Run("found" if result.path else "unreachable", result.path,
               result.length, result.expanded_nodes, elapsed)
