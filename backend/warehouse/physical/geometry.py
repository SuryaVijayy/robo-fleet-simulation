"""Conservative polygonal safety envelopes and exact polygon sweeps for translation."""

from dataclasses import dataclass
from functools import lru_cache
from math import atan2, cos, hypot, pi, sin

from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union


@dataclass(frozen=True)
class Shape:
    kind: str
    width: float
    length: float
    clearance: float
    model: str

    @classmethod
    def from_profile(cls, p):
        return cls(p.footprint, p.width_m, p.length_m, p.clearance, p.model)

    @property
    def radius(self):
        return (
            hypot(self.width, self.length) / 2
            if self.kind == "rectangle"
            else max(self.width, self.length) / 2
        )

    @lru_cache(maxsize=4096)  # noqa: B019 - immutable shape and pose
    def rotation(self, at):
        # GEOS buffer vertices lie on the circle. Inflate to circumscribe it.
        return Point(at).buffer(
            (self.radius + self.clearance) / cos(pi / 48), quad_segs=12
        )

    # Immutable Shapely polygons depend only on the exact padded pose.
    @lru_cache(maxsize=8192)  # noqa: B019 - Shape is a frozen value key.
    def footprint(self, at, heading, clearance=True):
        margin = self.clearance if clearance else 0
        if self.kind == "circle":
            return Point(at).buffer((self.radius + margin) / cos(pi / 48), quad_segs=12)
        x, y = at
        c, s = cos(heading), sin(heading)
        l, w = self.length / 2 + margin, self.width / 2 + margin
        return Polygon(
            [
                (x + a * c - b * s, y + a * s + b * c)
                for a, b in [(-l, -w), (l, -w), (l, w), (-l, w)]
            ]
        )

    @lru_cache(maxsize=4096)  # noqa: B019 - No reference to a floor or engine.
    def sweep(self, a, b, heading):
        if a == b:
            return self.footprint(a, heading)
        return unary_union(
            [self.footprint(a, heading), self.footprint(b, heading)]
        ).convex_hull


def angle(a, b):
    return atan2(b[1] - a[1], b[0] - a[0])


def changed(a, b):
    # Rectangle footprint is invariant under a half turn. Actual rotation is not.
    return abs((a - b + pi) % (2 * pi) - pi) > 1e-8


class Floor:
    def __init__(self, layout):
        self.boundary = box(0, 0, layout.width, layout.height)
        solids = [o.polygon() for o in layout.obstacles]
        for aisle in layout.aisles:
            a, b, c, d, _ = aisle.polygon().exterior.coords
            solids.extend((LineString([a, b]), LineString([c, d])))
        self.solids = STRtree(solids)
        self.zones = [(z, z.polygon()) for z in layout.zones]
        self.closures = [(w, w.polygon()) for w in layout.closures]

    def free(self, region, model):
        return (
            self.boundary.contains_properly(region)
            and not len(self.solids.query(region, predicate="intersects"))
            and all(
                z.allowed_models is None
                or model in z.allowed_models
                or not region.intersects(poly)
                for z, poly in self.zones
            )
        )

    def segment(self, shape, a, b, heading, prior=None):
        swept = shape.sweep(a, b, heading)
        if not self.free(swept, shape.model):
            return False
        if shape.kind == "rectangle" and prior is not None and changed(prior, heading):
            # The mitered safety rectangle has a larger diagonal than the physical body.
            turn = Shape(
                "circle",
                0,
                2
                * hypot(
                    shape.width / 2 + shape.clearance,
                    shape.length / 2 + shape.clearance,
                ),
                0,
                shape.model,
            ).rotation(a)
            if not self.free(turn, shape.model):
                return False
        return all(
            z.direction is None
            or (b[0] - a[0]) * z.direction[0] + (b[1] - a[1]) * z.direction[1] >= -1e-9
            or not swept.intersects(poly)
            for z, poly in self.zones
        )

    def closed(self, region, start, end):
        return any(
            w.start <= end and start < w.end and region.intersects(poly)
            for w, poly in self.closures
        )
