"""Physical navigation adapter for the Phase 3 operations clock."""

from collections import Counter
from math import dist, inf
from time import perf_counter

from ..operations.demand import orders
from ..operations.engine import Engine as Operations
from .geometry import Shape
from .layout import Job
from .planning import AnyAngle
from .traffic import Traffic, audit


class PhysicalEnergy:
    def __init__(self, engine, layout):
        self.engine = engine
        self.berths = [p for station in layout.chargers for p in station.cells]

    def leg(self, p, a, b, heading=None):
        if a == b:
            return 0.0
        length = self.engine.route(a, b, Shape.from_profile(p), heading).distance
        if length == inf:
            return inf
        return length / (p.speed_m_s * (1 - p.variability)) * p.move_wh_s

    def need(self, p, cell, job=None, loaded=False, service=None):
        cost = 0
        if job:
            if not loaded:
                cost += self.leg(p, cell, job.pickup)
                cell = job.pickup
                cost += (job.load if service is None else service) * p.idle_wh_s
            cost += self.leg(p, cell, job.delivery)
            cell = job.delivery
            cost += (
                job.unload if not loaded or service is None else service
            ) * p.idle_wh_s
        return cost + min(self.leg(p, cell, b) for b in self.berths)


class Engine(Operations):
    def __init__(self, s, check_clearance=False, *, diagnostics=False):
        self.check_clearance = check_clearance
        self.planning_ms = 0.0
        self.plans = Counter()
        self.blocked_steps = 0
        self.clearance = None
        self.paths = {}
        self.diagnostics = [] if diagnostics else None
        self.replans = 0
        super().__init__(s)
        self.validate_stations()
        self.table.journal = self.diagnostics

    def setup_navigation(self, s):
        self.planner = AnyAngle(s, limit=400)
        self.energy = PhysicalEnergy(self, s)
        self.table = Traffic(self.planner.floor, s.robots)

    def route(self, a, b, shape, heading=None):
        start = perf_counter()
        path = self.planner.plan(a, b, shape, heading)
        self.planning_ms += (perf_counter() - start) * 1000
        self.plans[path.status] += 1
        return path

    def validate_stations(self):
        starts = {}
        for unit in self.s.robots:
            starts.setdefault(self.table.shapes[unit.id], []).append(unit.cell)
        for station in self.s.services + self.s.chargers:
            for p in station.cells:
                # Reachability is checked against at least one actual start and model.
                if not any(
                    self.route(a, p, shape).points
                    for shape, origins in starts.items()
                    for a in origins
                ):
                    raise ValueError(
                        f"Station {p} is inaccessible at this navigation resolution"
                    )

    def make_orders(self):
        if self.s.orders is not None:
            return orders(self.s, order_type=Job)
        s = self.s
        points = [
            (x + 0.5, y + 0.5)
            for x in range(int(s.width))
            for y in range(int(s.height))
        ]
        shapes = set(self.table.shapes.values())
        # Stable order of candidate coordinates. A place need only fit one profile.
        points = [
            p
            for p in points
            if any(
                self.planner.floor.free(shape.footprint(p, 0), shape.model)
                for shape in shapes
            )
        ]
        if not points:
            points = sorted({u.cell for u in s.robots})
        return orders(s, locations=points, order_type=Job)

    def distance_to(self, r, goal):
        return self.route(r.cell, goal, self.table.shapes[r.id]).distance

    def charger_cost(self, r, goal, origin=None):
        return self.energy.leg(r.p, origin or r.cell, goal)

    def matching_costs(self, costs):
        return [
            [round(x * 1000) if x is not None else None for x in row] for row in costs
        ]

    def move(self, r, goal):
        p = r.p
        shape = self.table.shapes[r.id]
        heading = self.table.headings[r.id]
        self.replans += 1
        plan = self.route(r.cell, goal, shape, heading)
        self.trace(r, "plan", goal=goal, route=plan.points, outcome=plan.status)
        self.paths[r.id] = plan.points
        if not plan.points or len(plan.points) < 2:
            self.blocked_steps += 1
            return False
        a = r.cell
        speed = p.speed_m_s * (1 + r.speed.uniform(-p.variability, p.variability))
        waypoint = plan.points[1]
        primary = self.planner.split(a, waypoint, max(self.s.resolution, 1.5))[0]
        # Wait briefly before trying a lateral route around occupied space.
        options = [primary]
        if r.wait >= 3:
            options.extend(
                sorted(self.planner.neighbors(a), key=lambda b: dist(b, goal))
            )
        for b in options:
            need = self.reserve(r, b)
            if not (
                need < inf and r.wh + 1e-8 >= need + dist(a, b) / speed * p.move_wh_s
            ):
                continue
            if self.try_reserve(r, b, speed):
                self.paths[r.id] = (
                    (a, b, *plan.points[1:]) if b != waypoint else plan.points
                )
                if b != primary:
                    self.log("rerouted", r, r.job)
                return True
        self.blocked_steps += 1
        return False

    def cancel_move(self, r):
        self.table.cancel(r.id, self.t)

    def trace(self, r, event, **details):
        if self.diagnostics is not None:
            self.diagnostics.append(
                {
                    "tick": self.t,
                    "event": event,
                    "robot": r.id,
                    "position": r.cell,
                    "heading": self.table.headings[r.id],
                    "task": r.job.id if r.job else None,
                    "loaded": r.loaded,
                    "wait": r.wait,
                    **details,
                }
            )

    def try_reserve(self, r, destination, speed):
        accepted = self.table.reserve(r.id, destination, self.t, speed)
        self.trace(
            r,
            "intent",
            destination=destination,
            accepted=accepted,
            reason=self.table.last_reason,
            conflicts=self.table.last_conflicts,
        )
        return accepted

    def advance_move(self, r, move, row):
        end = min(self.t + 1, move.due)
        span = end - max(self.t, move.began)
        past = r.cell
        r.cell = self.table.advance(r.id, end)
        r.wh = max(0, r.wh - span * r.p.move_wh_s)
        row["distance_m"] = dist(past, r.cell)

    def clear_idle(self):
        targets = [r.goal() for r in self.bots.values() if r.goal() is not None]
        for r in self.bots.values():
            if r.state != "idle" or not any(dist(r.cell, t) < 0.8 for t in targets):
                continue
            for b in sorted(
                self.planner.neighbors(r.cell),
                key=lambda p: -min(dist(p, t) for t in targets),
            ):
                if min(dist(b, t) for t in targets) > 0.85 and self.move(r, b):
                    r.state = "yielding"
                    self.log("yield", r)
                    break

    def step(self):
        self.table.blockers.clear()
        self.paths = {
            rid: path for rid, path in self.paths.items() if rid in self.table.moves
        }
        frame = super().step()
        for row in frame["robots"]:
            rid = row["id"]
            row["heading"] = self.table.headings[rid]
            row["path"] = self.paths.get(rid, ())
        frame["collisions"] = self.interval_conflicts
        frame["minimum_clearance_m"] = self.interval_clearance
        return frame

    def detect(self):
        # At this point every accepted sweep is present, including first-instant turns.
        self.interval_conflicts = 0
        self.interval_clearance = None
        if self.check_clearance:
            self.interval_conflicts, self.interval_clearance = audit(
                list(self.table.regions.values())
            )
            if self.interval_clearance is not None:
                self.clearance = min(
                    self.interval_clearance,
                    self.clearance if self.clearance is not None else inf,
                )
        links = {}
        for r in self.bots.values():
            blocked = r.state in ("blocked", "blocked_charger")
            r.wait = r.wait + 1 if blocked else 0
            blockers = self.table.blockers.get(r.id)
            if r.wait >= 3 and blockers:
                links[r.id] = min(blockers)
            if r.wait == 8:
                self.log("stall", r, r.job)
        cycles = set()
        for start in links:
            chain = []
            current = start
            while current in links and current not in chain:
                chain.append(current)
                current = links[current]
            if current in chain:
                cycles.add(tuple(sorted(chain[chain.index(current) :])))
        for group in sorted(cycles - self.jams):
            self.log("deadlock", detail=",".join(group))
        self.jams = cycles
