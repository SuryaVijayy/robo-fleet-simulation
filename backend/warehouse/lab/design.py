"""Parallel work lanes above a separate reserve apron. Units are metres and seconds."""

from typing import Literal

from pydantic import Field

from ..operations.demand import orders, stream
from ..operations.model import Spec
from ..physical.geometry import Floor
from ..physical.layout import Job, Layout
from ..physical.timed import TimedTraffic


class Design(Spec):
    fleet: int = Field(16, ge=1, le=200)
    active: int = Field(4, ge=1, le=200)
    width: float = Field(28, ge=16, le=100)
    height: float = Field(40, ge=10, le=120)
    pitch: float = Field(1.32, ge=1.1, le=4)
    lanes: int = Field(2, ge=1, le=10)
    capacity: int = Field(1, ge=1, le=10)
    corridor: float = Field(2, ge=1, le=3)
    topology: Literal["open", "aisle", "loop"] = "open"
    placement: Literal["apron", "corridor", "random"] = "apron"
    policy: Literal["fifo", "nearest", "batch"] = "nearest"
    charging: Literal["fixed", "opportunity"] = "fixed"
    paired_lanes: bool = False
    speed: float = Field(1.3, gt=0, le=4)
    battery: float = Field(1000, gt=0, le=5000)
    variability: float = Field(0.1, ge=0, le=0.8)
    mixed: bool = False
    restricted: bool = False
    fault: bool = False
    chargers: int = Field(2, ge=1, le=6)
    rate: float = Field(6, ge=0, le=100)
    warm: int = Field(30, ge=0)
    observe: int = Field(120, ge=1)
    drain: int = Field(60, ge=0)
    seed: int = 42
    strategy: dict = Field(default_factory=dict)
    access: dict = Field(default_factory=dict)


def build(d: Design):
    if (
        d.capacity > d.lanes
        or d.active > d.fleet
        or d.warm + d.observe + d.drain > 1000
    ):
        raise ValueError("Check capacity, active count and horizon")
    w, h = d.width, d.height
    ys = [2 + 4 * i for i in range(d.lanes)]
    start = w / 2 - 5
    picks = [(start, y) for y in ys]
    drops = [(start + 10, y) for y in ys]
    docks = [{"cells": [(1, 1 + 2 * i)]} for i in range(d.chargers)]
    staging = [(start + 12, y) for y in ys]
    launch = [(start - 1.5, y) for y in ys]
    apron = [
        (2.5 + i * d.pitch, 4 * d.lanes + 1 + j * d.pitch)
        for j in range(int((h - 4 * d.lanes - 1) / d.pitch))
        for i in range(int((w - 3) / d.pitch))
    ]
    road = [(start + 1.25 * i, y) for i in (4, 2, 6, 1, 3, 5, 7) for y in ys]
    if len(apron) < d.fleet - len(launch):
        raise ValueError("Insufficient parking area for fleet and pitch")
    slots = apron[:]
    if d.placement == "corridor":
        slots = road + slots
    if d.placement == "random":
        slots = road + slots
        stream(d.seed, "spawn").shuffle(slots)
    starts = (launch + slots)[: d.fleet]
    robots = [
        {
            "id": f"R{i:03}",
            "cell": p,
            "failures": [d.warm + d.observe // 3] if i == 0 and d.fault else [],
            "profile": {
                "model": "M" if d.mixed and i % 2 else "D",
                "motion": "omni" if d.mixed and i % 2 else "differential",
                "width_m": 0.55,
                "length_m": 0.75,
                "speed_m_s": d.speed,
                "variability": d.variability,
                "mtbf_s": 0,
                "capacity_wh": d.battery,
            },
        }
        for i, p in enumerate(starts)
    ]
    zones = []
    aisles = []
    for y in ys:
        if d.topology == "aisle":
            aisles.append(
                {"start": (start + 2, y), "end": (start + 8, y), "width": d.corridor}
            )
        if d.topology == "loop":
            for mid, sign in [(y, 1), (y + 1.9, -1)]:
                r = d.corridor / 4
                zones.append(
                    {
                        "vertices": [
                            (start + x, mid + dy)
                            for x, dy in [(2, -r), (8, -r), (8, r), (2, r)]
                        ],
                        "direction": [sign, 0],
                    }
                )
    if d.restricted:
        zones.append(
            {
                "vertices": [(0, 0), (1.7, 0), (1.7, 1.7), (0, 1.7)],
                "allowed_models": ["D"],
            }
        )
    s = Layout(
        width=w,
        height=h,
        robots=robots,
        policy=d.policy,
        charging=d.charging,
        ticks=d.warm + d.observe,
        seed=d.seed,
        substeps=2,
        zones=zones,
        aisles=aisles,
        chargers=docks,
        services=[{"cells": p, "capacity": d.capacity} for p in (picks, drops)],
        demand={
            "per_minute": d.rate,
            "pickups": picks,
            "deliveries": drops,
            "load": [2, 2],
            "unload": [2, 2],
        },
        strategy={
            "roster": not d.strategy.get("dynamic", False),
            **d.strategy,
            "maximum": d.active,
        },
        access={
            "admission": "scheduled",
            "parking": "clear",
            "parking_positions": apron[: d.fleet],
            "waiting_positions": staging,
            **d.access,
        },
    )
    TimedTraffic(Floor(s), s)
    jobs = orders(s, locations=(), order_type=Job)
    for j in jobs:
        if d.paired_lanes:
            j.delivery = drops[picks.index(j.pickup)]
        j.deadline = j.release + 120
    return s.model_copy(update={"orders": jobs, "ticks": s.ticks + d.drain})
