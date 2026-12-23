"""Physical navigation adapter for the Phase 3 operations clock."""

from collections import Counter
from math import cos, dist, inf, pi, sin
from time import perf_counter

from ..operations.demand import orders
from ..operations.engine import Engine as Operations
from .coordination import Coordinator
from .geometry import Shape, angle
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


def Engine(s, check_clearance=False, *, diagnostics=False):
    engine_type = PhysicalEngine
    if any(u.profile.motion != "ideal" for u in s.robots):
        from .kinetic import KineticEngine

        engine_type = KineticEngine
    return engine_type(s, check_clearance, diagnostics=diagnostics)


class PhysicalEngine(Operations):
    def __init__(self, s, check_clearance=False, *, diagnostics=False):
        self.check_clearance = check_clearance
        self.planning_ms = 0.0
        self.plans = Counter()
        self.blocked_steps = 0
        self.clearance = None
        self.paths = {}
        self.decisions_only = diagnostics == "decisions"
        self.diagnostics = [] if diagnostics else None
        self.replans = 0
        self.coordinator = Coordinator()
        self.pending = {}
        self.intents = {}
        self.desired = {}
        self.route_status = {}
        self.plan_pause = {}
        super().__init__(s)
        self.validate_stations()
        self.table.journal = None if self.decisions_only else self.diagnostics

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
        if s.demand.pickups and s.demand.deliveries:
            return orders(s, locations=(), order_type=Job)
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

    def dispatch_available(self, r):
        return r.id not in self.coordinator.lease

    def dispatch(self):
        self.coordinator.expire(self)
        super().dispatch()

    def planning_order(self):
        leaders = {m.leader for m in self.coordinator.lease.values()}
        return sorted(
            self.bots.values(), key=lambda r: (r.id not in leaders, -r.wait, r.id)
        )

    def decide(self, r):
        if r.id in self.coordinator.lease and not r.down:
            return "yielding" if r.id in self.table.moves else "yield_hold"
        return super().decide(r)

    def move(self, r, goal):
        shape = self.table.shapes[r.id]
        heading = self.table.headings[r.id]
        a = r.cell
        cached = self.pending.get(r.id)
        if cached and cached[0] == goal:
            remaining = cached[1]
            if remaining and remaining[0] == a:
                remaining = remaining[1:]
        else:
            remaining = ()
        if not remaining:
            key = (a, goal, heading)
            cooldown = self.plan_pause.get(r.id)
            if cooldown and cooldown[0] == key and self.t < cooldown[1]:
                self.blocked_steps += 1
                return False
            self.replans += 1
            plan = self.route(a, goal, shape, heading)
            self.route_status[r.id] = plan.status
            self.trace(r, "plan", goal=goal, route=plan.points, outcome=plan.status)
            remaining = plan.points[1:]
            if not remaining:
                self.plan_pause[r.id] = (key, self.t + 4)
                self.blocked_steps += 1
                return False
        self.pending[r.id] = (goal, remaining)
        self.paths[r.id] = (a, *remaining)
        self.route_status[r.id] = "found"
        speed = r.p.speed_m_s * (1 + r.speed.uniform(-r.p.variability, r.p.variability))
        waypoint = remaining[0]
        primary = self.planner.split(a, waypoint, max(self.s.resolution, 1.5))[0]
        self.desired[r.id] = primary
        candidates = [primary]
        if dist(a, primary) > 0.65:
            candidates.append(tuple((x + y) / 2 for x, y in zip(a, primary)))
        direct_count = len(candidates)
        # Prefer a monotonic local detour after waiting. Retreats that give up
        # progress require an explicit coordination commitment.
        if r.wait >= 3:
            candidates.extend(
                sorted(
                    (
                        b
                        for b in self.planner.neighbors(a)
                        if dist(b, waypoint) < dist(a, waypoint) - 0.15
                    ),
                    key=lambda b: (dist(b, waypoint), b),
                )[:4]
            )
        for n, b in enumerate(candidates):
            need = self.reserve(r, b)
            if not (
                need < inf and r.wh + 1e-8 >= need + dist(a, b) / speed * r.p.move_wh_s
            ):
                continue
            success = self.try_reserve(r, b, speed)
            blockers = self.table.last_conflicts
            # A holonomic translation can preserve rectangular posture when
            # the turn envelope is blocked. The translated sweep is checked.
            if (
                not success
                and shape.kind == "rectangle"
                and abs(
                    (self.table.travel_heading(r.id, b) - heading + pi) % (2 * pi) - pi
                )
                > 0.17
            ):
                success = self.try_reserve(r, b, speed, heading=heading)
                if not success and self.table.last_conflicts:
                    blockers = self.table.last_conflicts
            if success:
                self.intents.pop(r.id, None)
                if n >= direct_count:
                    self.pending.pop(r.id, None)
                    self.log("rerouted", r, r.job)
                self.paths[r.id] = (
                    (a, b, *remaining) if b != waypoint else (a, *remaining)
                )
                return True
            if n == 0:
                self.intents[r.id] = blockers
        self.blocked_steps += 1
        return False

    def retreat(self, other, leader):
        """Commit one validated escape edge and hold its endpoint for the leader."""
        origin = other.cell
        target = self.desired.get(leader.id)
        if target is None or target == leader.cell:
            return False
        leader_shape = self.table.shapes[leader.id]
        corridor = leader_shape.sweep(leader.cell, target, angle(leader.cell, target))
        self.table.shapes[other.id]
        facing = angle(leader.cell, target)
        candidates = []
        for length in (0.75, 1.25, 1.75, 2.5):
            for offset in (
                pi / 2,
                -pi / 2,
                pi,
                0,
                pi / 4,
                -pi / 4,
                3 * pi / 4,
                -3 * pi / 4,
            ):
                b = (
                    origin[0] + length * cos(facing + offset),
                    origin[1] + length * sin(facing + offset),
                )
                candidates.append(b)
        for b in candidates:
            if self.escape(other, b, corridor):
                return True
        return False

    def escape(self, other, b, corridor):
        origin = other.cell
        shape = self.table.shapes[other.id]
        heading = self.table.headings[other.id]
        endpoint = shape.footprint(b, heading)
        if corridor.intersects(endpoint) or not self.planner.floor.free(
            endpoint, shape.model
        ):
            return False
        speed = other.p.speed_m_s * (1 - other.p.variability)
        duration = dist(origin, b) / speed
        if duration > 8:
            return False
        cost = duration * other.p.move_wh_s
        if other.wh + 1e-8 < cost + self.reserve(other, b):
            return False
        if self.try_reserve(other, b, speed, heading=heading):
            self.pending.pop(other.id, None)
            self.paths[other.id] = (origin, b)
            other.state = "yielding"
            return True
        return False

    def cancel_move(self, r):
        self.pending.pop(r.id, None)
        self.table.cancel(r.id, self.t)

    def trace(self, r, event, **details):
        if self.decisions_only and (
            event not in {"candidate", "rejected", "route_score", "charge_forecast"}
            or len(self.diagnostics) >= 20000
        ):
            return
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

    def try_reserve(self, r, destination, speed, *, heading=None):
        accepted = self.table.reserve(r.id, destination, self.t, speed, heading=heading)
        self.trace(
            r,
            "intent",
            destination=destination,
            requested_heading=heading,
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
        # The recovery policy clears idle blockers identified by actual swept
        # conflicts, including blockers away from task endpoints.
        pass

    def step(self):
        self.table.blockers.clear()
        self.intents.clear()
        self.desired.clear()
        self.paths = {
            rid: path for rid, path in self.paths.items() if rid in self.table.moves
        }
        frame = super().step()
        for row in frame["robots"]:
            rid = row["id"]
            row["heading"] = self.table.headings[rid]
            row["path"] = self.paths.get(rid, ())
            row["wait"] = self.bots[rid].wait
            row["coordination"] = self.coordinator.labels.get(rid)
        frame["collisions"] = self.interval_conflicts
        frame["minimum_clearance_m"] = self.interval_clearance
        return frame

    def detect(self):
        for r in self.bots.values():
            r.wait = r.wait + 1 if r.state in ("blocked", "blocked_charger") else 0
        groups, blockers = self.coordinator.observe(self)
        self.coordinator.recover(self, groups, blockers)
        self.interval_conflicts = 0
        self.interval_clearance = None
        if self.check_clearance:
            self.audit_interval()

    def audit_interval(self):
        self.interval_conflicts, self.interval_clearance = audit(
            list(self.table.regions.values())
        )
        if self.interval_clearance is not None:
            self.clearance = min(
                self.interval_clearance,
                self.clearance if self.clearance is not None else inf,
            )
