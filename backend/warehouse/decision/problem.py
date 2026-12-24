"""Finite search domains. Positive weights use fixed unit scales, independent of the sample."""

from decimal import Decimal
from itertools import product
from math import prod
from typing import Literal

from pydantic import Field, model_validator

from ..lab.design import Design
from ..operations.model import Positive, Rate, Spec
from .economics import Prices

SCALES = {
    "throughput_h": -100,
    "completion": -1,
    "on_time": -1,
    "mean_s": 60,
    "p95_s": 120,
    "wh_per_order": 10,
    "cost_h": 100,
    "cost_order": 1,
    "period_cost": 10000,
    "growth_h": 100,
    "backlog_final": 10,
}
FIELDS = {
    "policy",
    "charging",
    "fleet",
    "active",
    "mixed",
    "speed",
    "battery",
    "capacity",
    "chargers",
    "topology",
    "corridor",
    "lanes",
    "paired_lanes",
    "placement",
    "pitch",
    "width",
    "height",
    "strategy.routing",
    "strategy.coordination",
    "strategy.optimize",
    "strategy.predictive",
    "strategy.lane_admission",
    "access.parking",
    "access.admission",
    "access.staging",
}


class Span(Spec):
    low: float
    high: float
    step: Positive = 1

    def values(self):
        x, end, step = (Decimal(str(v)) for v in (self.low, self.high, self.step))
        out = []
        while x <= end:
            if len(out) >= 500:
                raise ValueError("Range exceeds 500 values")
            out.append(float(x))
            x += step
        return out


class Source(Spec):
    kind: Literal["hypothetical", "user", "external"]
    reference: str = Field(min_length=1, max_length=200, pattern=r"\S")


class Problem(Spec):
    sources: dict[str, Source] = Field(default_factory=dict)
    prices: Prices = Field(default_factory=Prices)
    base: Design = Field(default_factory=Design)
    variables: dict[str, list[int | float | str | bool] | Span] = Field(
        min_length=1, max_length=16
    )
    objectives: dict[str, Rate] = Field(default_factory=lambda: {"cost_order": 1})
    minimum: dict[str, float] = Field(default_factory=lambda: {"completion": 1})
    maximum: dict[str, float] = Field(default_factory=dict)
    method: Literal["exhaustive", "random", "adaptive"] = "exhaustive"
    budget: int = Field(12, ge=1, le=500)
    search_seed: int = 71
    seeds: list[int] = Field(
        default_factory=lambda: [7, 42, 101], min_length=2, max_length=30
    )
    holdout: list[int] = Field(
        default_factory=lambda: [401, 503, 601], min_length=2, max_length=30
    )
    workers: int = Field(3, ge=1, le=6)
    shortlist: int = Field(2, ge=1, le=10)
    stress: list[Literal["demand", "fault", "charging", "speed"]] = Field(
        default_factory=list, max_length=4
    )
    demand_multiplier: Positive = 1.25
    speed_multiplier: Positive = 0.85

    @model_validator(mode="after")
    def check(self):
        allowed = {
            f"{prefix}.{field}"
            for prefix, schema in (("base", Design), ("prices", Prices))
            for field in schema.model_fields
        }
        if self.sources.keys() - allowed:
            raise ValueError("Cite a base or prices field")
        seeds = self.seeds + self.holdout
        if len(set(seeds)) != len(seeds):
            raise ValueError("Distinct training and holdout seeds required")
        if self.variables.keys() - FIELDS:
            raise ValueError("Unsupported decision variable")
        if (
            self.objectives.keys() | self.minimum.keys() | self.maximum.keys()
        ) - SCALES.keys() or not sum(self.objectives.values()):
            raise ValueError("Unknown metric or zero objective")
        if any(v > self.maximum.get(k, v) for k, v in self.minimum.items()):
            raise ValueError("Contradictory constraints")
        levels = self.levels()
        for field, values in levels.items():
            if field in {
                "mixed",
                "paired_lanes",
                "strategy.optimize",
                "strategy.predictive",
                "strategy.lane_admission",
            }:
                expected = (bool,)
            elif field in {
                "placement",
                "topology",
                "charging",
                "policy",
                "strategy.routing",
                "strategy.coordination",
                "access.admission",
                "access.parking",
                "access.staging",
            }:
                expected = (str,)
            else:
                expected = (int, float)
            if any(type(v) not in expected for v in values):
                raise ValueError(f"Wrong type for {field}")
        if len(set(self.stress)) != len(self.stress):
            raise ValueError("Select unique stress cases")
        if (
            any(not v or len(set(v)) != len(v) for v in levels.values())
            or prod(map(len, levels.values())) > 20000
        ):
            raise ValueError("Use unique levels and 1–20000 combinations")
        return self

    def levels(self):
        return {
            k: v.values() if isinstance(v, Span) else v
            for k, v in self.variables.items()
        }

    def baseline(self):
        # Keep identifiers of the original default policy configurations.
        c = self.base.model_dump(exclude={"seed"})
        for key, default in (("charging", "fixed"), ("policy", "nearest")):
            if c[key] == default and key not in self.variables:
                del c[key]
        return c

    def candidates(self):
        levels = self.levels()
        for values in product(*levels.values()):
            c = self.baseline()
            for k, v in zip(levels, values):
                if "." in k:
                    parent, child = k.split(".")
                    c[parent][child] = v
                else:
                    c[k] = v
            yield c

    def score(self, means):
        return sum(
            w * means[k] / SCALES[k] for k, w in self.objectives.items() if w
        ) / sum(self.objectives.values())


class Import(Spec):
    problem: Problem
    source: Source
    base: dict = Field(default_factory=dict)
    prices: dict = Field(default_factory=dict)

    def apply(self):
        data = self.problem.model_dump()
        for key, values in (("base", self.base), ("prices", self.prices)):
            data[key].update(values)
            for field in values:
                data["sources"][key + "." + field] = self.source.model_dump()
        return Problem.model_validate(data)
