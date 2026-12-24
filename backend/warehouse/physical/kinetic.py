"""Finite-motion adapter to operations, shared dispatch and bounded coordination."""

from collections import Counter
from math import dist, inf
from time import perf_counter

from . import charging
from .access import Access
from .allocation import allocate
from .budget import Budget, mass, terminal
from .capacity import capture
from .crossings import Crossings
from .engine import PhysicalEngine
from .geometry import changed
from .lattice import Lattice
from .motion import State
from .planning import AnyAngle
from .prediction import select
from .timed import TimedTraffic, envelope
from .traffic import audit
from .trajectory import leg


class KineticEngine(PhysicalEngine):
    def setup_navigation(self, s):
        self.planner = AnyAngle(s, limit=400)
        self.coordinator.exclusive = True
        self.lattice = Lattice(
            self.planner,
            s.objective
            if s.strategy.routing == "legacy"
            else "energy"
            if s.strategy.routing == "energy"
            else "time",
        )
        self.energy = Budget(self, s)
        self.table = TimedTraffic(self.planner.floor, s)
        self.work = Counter()
        self.solver_ms = 0.0
        self.heat = {}
        self.static_audit = None
        self.record_frame = True
        self.access = Access(s)
        self.crossings = Crossings(s)
        self.now = 0
        self.disruptions = {}
        self.execution_s = 0
        for u in s.robots:
            for kind, times in [
                ("failure", u.failure_times_s),
                ("delay", u.delay_times_s),
            ]:
                for t in times:
                    self.disruptions.setdefault(int(t), set()).add((t, u.id, kind))

    def validate_stations(self):
        self.ports = (
            set(self.services)
            | {p for j in self.orders for p in (j.pickup, j.delivery)}
            | set(self.energy.berths)
        )
        for station in self.s.services + self.s.chargers:
            for target in station.cells:
                if not any(
                    self.distance_to(r, target) < inf for r in self.bots.values()
                ):
                    raise ValueError(
                        f"Station {target} inaccessible under motion constraints"
                    )

        for point in self.s.access.parking_positions + self.s.access.waiting_positions:
            if not any(self.distance_to(r, point) < inf for r in self.bots.values()):
                raise ValueError(
                    f"No feasible route to waiting or parking position {point}"
                )

    def query(self, *args):
        start = perf_counter()
        path = self.lattice.plan(*args)
        self.planning_ms += (perf_counter() - start) * 1000
        self.plans[path.status] += 1
        return path

    def need(self, r, cell, job=None, loaded=False, service=None):
        return self.energy.estimate(
            r.p, cell, self.table.headings[r.id], job, loaded, service
        )

    def charger_cost(self, r, goal, origin=None):
        return self.energy.estimate(
            r.p, origin or r.cell, self.table.headings[r.id], dock=goal
        )

    def distance_to(self, r, goal):
        return self.query(
            r.p, r.cell, goal, self.table.headings[r.id], mass(r), None
        ).cost(r.p, mass(r), self.s.objective)

    def job_cost(self, r, job):
        return self.energy.estimate(
            r.p, r.cell, self.table.headings[r.id], job, objective=self.s.objective
        )

    def request_charge(self, r):
        if self.s.strategy.predictive:
            available = sum(not (u.pool or u.down) for u in self.bots.values())
            if (
                r.wh > self.s.threshold * r.p.capacity_wh
                and available <= self.s.strategy.minimum
            ):
                return
            return charging.choose(self, r)
        if not any(self.charger_cost(r, b) <= r.wh + 1e-8 for b in self.energy.berths):
            self.log("stranded", r, r.job)
            return
        super().request_charge(r)

    def at_goal(self, r):
        yaw = terminal(r.job, r.loaded)
        return r.cell == r.goal() and (
            yaw is None or not changed(self.table.headings[r.id], yaw)
        )

    def planning_order(self):
        order = self.policy_order()
        return self.crossings.order(order) if self.crossings.areas else order

    def policy_order(self):
        mode = self.s.strategy.coordination
        if mode == "aged":
            return super().planning_order()
        leaders = {m.leader for m in self.coordinator.lease.values()}
        rank = {rid: (i - self.t) % len(self.bots) for i, rid in enumerate(self.bots)}

        def priority(r):
            deadline = (
                r.job.deadline if r.job and r.job.deadline is not None else self.t + 60
            )
            score = (
                rank[r.id]
                if mode == "rotate"
                else max(0, deadline - self.t) - 10 * r.loaded
            )
            return r.id not in leaders, score - 3 * r.wait, r.id

        return sorted(self.bots.values(), key=priority)

    def admissible(self, jobs):
        # Horizontal lanes share a token from assignment through discharge.
        # Uncollected requeues release it. Loaded failures retain ownership.
        if not self.s.strategy.lane_admission:
            return jobs
        busy = {r.job.pickup[1] for r in self.bots.values() if r.job}
        heads = []
        for j in jobs:
            if j.pickup[1] not in busy:
                heads.append(j)
                busy.add(j.pickup[1])
        return heads

    def optimize(self, idle, jobs):
        if self.s.strategy.optimize and idle and jobs:
            return allocate(self, idle, jobs)

    def dispatch_available(self, r):
        return super().dispatch_available(r) and r.id in self.active

    def dispatch(self):
        if self.crossings.areas:
            self.crossings.begin(self)
        cfg = self.s.strategy
        if cfg.predictive:
            charging.review(self)
        self.active = set(self.bots)
        if cfg.roster:
            # Retain jobs, including failed carriers. Fill open slots from the
            # configured launch order before drawing on the reserve apron.
            self.active = {r.id for r in self.bots.values() if r.job}
            for r in self.bots.values():
                if len(self.active) >= cfg.maximum:
                    break
                if not (
                    r.down
                    or r.pool
                    or r.id in self.coordinator.lease
                    or r.id in self.table.moves
                ):
                    self.active.add(r.id)
        elif cfg.dynamic:
            busy = {r.id for r in self.bots.values() if r.job}
            n = min(cfg.maximum, max(cfg.minimum, len(busy) + len(self.queue)))
            targets = {o.pickup for o in self.queue.values()}
            free = sorted(
                (
                    r
                    for r in self.bots.values()
                    if not (r.down or r.job or r.pool or r.id in self.table.moves)
                ),
                key=lambda r: (
                    min((dist(r.cell, p) for p in targets), default=0),
                    r.id,
                ),
            )
            self.active = busy | {r.id for r in free[: max(0, n - len(busy))]}
        if self.access.dynamic:
            self.access.tick(self)
        super().dispatch()
        if cfg.predictive:
            charging.stagger(self)
        if self.access.policy.admission != "arrival":
            # Existing requests keep their place. On the same tick prefer robots
            # already at the requested port and then the shorter approach.
            ready = [
                r
                for r in self.bots.values()
                if r.job
                and not r.down
                and r.id not in self.table.moves
                and r.id not in self.coordinator.lease
            ]
            for r in sorted(ready, key=lambda r: (dist(r.cell, r.goal()), r.id)):
                self.access.register(r)

    def release(self, r):
        self.access.release(r.id)
        super().release(r)

    def complete_service(self, r, at):
        if self.access.dynamic:
            self.access.exits[r.cell] = (r.id, at + 3)
            self.log("exit_reserved", r, r.job, str(r.cell))
        self.work[r.id] += int(r.loaded)
        self.access.release(r.id)
        super().complete_service(r, at)

    def before_approach(self, r):
        return self.access.approach(self, r)

    def decide(self, r):
        if r.id in self.table.moves and self.table.moves[r.id].emergency:
            return "braking"
        if r.id in self.access.relocations:
            if r.id in self.table.moves:
                return self.access.relocations[r.id]
            del self.access.relocations[r.id]
        state = super().decide(r)
        if r.id in self.crossings.denied:
            return "intersection_wait"
        if state == "idle":
            return self.access.park(self, r) or state
        return state

    def attempt(self, r, template, factor, escape=False, relocation=False):
        kg = mass(r)
        m = leg(
            r.p,
            r.cell,
            template.end,
            self.table.headings[r.id],
            template.heading,
            kg,
            factor,
            self.t,
            template.parallel,
        )
        if escape and not relocation and m.duration > 8:
            return False
        need = self.energy.estimate(
            r.p,
            m.end,
            m.heading,
            r.job,
            r.loaded,
            r.service,
            dock=r.goal() if r.pool else None,
        )
        if r.wh + 1e-8 < need + m.energy(r.p, kg):
            self.trace(r, "insufficient_reserve", destination=m.end)
            return False
        requested = (
            self.crossings.request(self, r, m, escape) if self.crossings.areas else []
        )
        if requested is None:
            return False
        ok = self.table.commit(r.id, m)
        if ok and requested:
            self.crossings.grant(self, r, m, requested)
        self.trace(
            r,
            "intent",
            destination=m.end,
            accepted=ok,
            reason=self.table.last_reason,
            conflicts=self.table.last_conflicts,
            factor=factor,
            due=m.due,
            nominal_due=self.t + template.duration,
        )
        if ok:
            if factor < 1:
                self.trace(
                    r, "retimed", nominal_due=self.t + template.duration, due=m.due
                )
            self.intents.pop(r.id, None)
        elif not escape:
            self.intents[r.id] = self.table.last_conflicts
        return ok

    def move(self, r, goal):
        yaw = self.table.headings[r.id]
        final = terminal(r.job, r.loaded) if r.job else None
        key = (r.cell, yaw, goal, final, mass(r))
        cached = self.pending.get(r.id)
        if cached and cached[0] == key:
            path, factor = cached[1:]
        else:
            self.replans += 1
            path = self.query(r.p, r.cell, goal, yaw, mass(r), final)
            path = select(self, r, path, goal, final)
            factor = 1 - r.speed.random() * r.p.variability
            self.pending[r.id] = (key, path, factor)
            self.route_status[r.id] = path.status
            self.trace(
                r,
                "plan",
                goal=goal,
                route=[m.end for m in path.legs],
                outcome=path.status,
            )
        if path.legs:
            first = path.legs[0]
            self.paths[r.id] = (r.cell, *(m.end for m in path.legs))
            self.desired[r.id] = first.end
            if self.attempt(r, first, factor):
                self.pending.pop(r.id, None)
                return True
        self.blocked_steps += 1
        return False

    def escape(self, other, b, corridor):
        rid = other.id
        for edge in self.lattice.edges(
            other.p, other.cell, b, self.table.headings[rid], mass(other)
        ):
            m = edge[0]
            if corridor.intersects(self.table.shapes[rid].footprint(b, m.heading)):
                continue
            if self.attempt(other, m, 1 - other.p.variability, True):
                self.access.relocations.pop(rid, None)
                self.pending.pop(rid, None)
                self.paths[rid] = (other.cell, b)
                other.state = "yielding"
                return True
        return False

    def interrupt(self, r, lock=False):
        for rid in self.table.interrupt(r.id, self.now, lock):
            self.access.relocations.pop(rid, None)
            self.pending.pop(rid, None)
            self.paths.pop(rid, None)
            self.log(
                "trajectory_invalidated",
                self.bots[rid],
                detail=f"trigger {r.id} at {self.now:g}",
            )
            self.trace(self.bots[rid], "interrupted", time_s=self.now, trigger=r.id)

    def cancel_move(self, r):
        self.interrupt(r, r.p.failure_mode == "lock")

    def breakdown(self, r):
        super().breakdown(r)
        r.down += self.now - self.t
        if r.id in self.table.moves:
            r.down = max(r.down, self.table.moves[r.id].due)

    def failure(self, r):
        self.now = self.t
        super().failure(r)

    def disrupt(self, r, kind):
        if r.down:
            return
        first = len(self.events)
        if kind == "failure":
            self.breakdown(r)
        elif r.id in self.table.moves:
            self.log("speed_delay", r, r.job)
            self.interrupt(r)
        for evt in self.events[first:]:
            evt["tick"] = self.now
            if evt["kind"] == "failure":
                evt["detail"] = f"repair due {r.down:g}"

    def audit_interval(self):
        # Full spatial sweeps can intersect at different times.
        pass

    def inspect(self, lo, hi):
        regions = [
            envelope(self.table.shapes[k], self.table.moves[k], lo, hi)
            if k in self.table.moves
            else area
            for k, area in self.table.regions.items()
        ]
        # Shapely geometries are immutable. Never reuse an audit across
        # moving intervals, replaced poses or a change in ordering.
        previous = self.static_audit
        if (
            not self.table.moves
            and previous
            and len(previous[0]) == len(regions)
            and all(a is b for a, b in zip(previous[0], regions))
        ):
            hits, gap = previous[1]
        else:
            hits, gap = audit(regions)
            self.static_audit = (regions, (hits, gap)) if not self.table.moves else None
        if hits and hi - lo > 0.001:
            mid = (lo + hi) / 2
            self.inspect(lo, mid)
            self.inspect(mid, hi)
            return
        self.interval_conflicts += hits
        if gap is not None:
            self.interval_clearance = min(
                gap,
                self.interval_clearance if self.interval_clearance is not None else inf,
            )
            self.clearance = min(
                gap, self.clearance if self.clearance is not None else inf
            )

    def sample(self, r):
        m = self.table.moves.get(r.id)
        s = m.sample(self.now) if m else State(r.cell, self.table.headings[r.id])
        stop = s.stop(m.limits) if m and r.p.motion != "ideal" else s
        r.motion = s
        r.stop = stop
        r.progress = (self.now - m.began) / m.duration if m and m.duration else 1
        return {
            "t": self.now,
            "xy": s.xy,
            "yaw": s.yaw,
            "v": s.speed,
            "a": s.acceleration,
            "omega": s.omega,
            "alpha": s.alpha,
            "direction": s.direction,
            "stop": stop.xy,
            "stop_yaw": stop.yaw,
            "braking": bool(m and m.emergency),
            "down": bool(r.down),
            "progress": r.progress,
        }

    def execute_interval(self, frame):
        rows = {}
        active = set(self.table.moves)
        events = sorted(self.disruptions.get(self.t, ()))
        for time, rid, kind in events:
            if time == self.t:
                self.disrupt(self.bots[rid], kind)
        for unit in self.s.robots:
            r = self.bots[unit.id]
            m = self.table.moves.get(r.id)
            row = {
                "id": r.id,
                "cell": r.cell,
                "state": r.state,
                "task": r.job.id if r.job else None,
                "loaded": r.loaded,
                "wh": r.wh,
                "move": m.end if m else None,
                "due": m.due if m else None,
                "began": m.began if m else None,
                "samples": [self.sample(r)] if self.record_frame else [],
                "distance_m": 0,
                "motion_s": 0,
                "plan": [],
            }
            if m:
                if not r.down:
                    r.clock.remaining -= 1
                if self.record_frame:
                    for t in sorted(
                        {
                            m.began,
                            m.began + m.turn.duration,
                            m.began + m.offset + m.linear.up,
                            m.began + m.offset + m.linear.up + m.linear.cruise,
                            m.due,
                        }
                    ):
                        pose = m.sample(t)
                        row["plan"].append({"t": t, "xy": pose.xy, "yaw": pose.yaw})
            rows[r.id] = row
            frame["robots"].append(row)
        frame["active"] = sorted(self.active)
        frame["grants"] = [
            {
                "robot": rid,
                "point": point,
                "until": self.access.until.get(rid),
                "empty": self.bots[rid].cell != point,
            }
            for rid, point in self.access.grants.items()
        ]
        self.heat = {p: v * 0.85 for p, v in self.heat.items() if v > 0.05}
        for r in self.bots.values():
            if r.state.startswith("blocked"):
                point = tuple(round(x) for x in r.cell)
                self.heat[point] = self.heat.get(point, 0) + 1
        frame["heat"] = [(p, v) for p, v in self.heat.items()]
        capture(self, frame)
        n = self.s.substeps
        times = {self.t + i / n for i in range(1, n + 1)} | {
            t for t, _, _ in events if t > self.t
        }
        for end in sorted(times):
            if self.check_clearance:
                self.inspect(self.now, end)
            for rid, m in list(self.table.moves.items()):
                r = self.bots[rid]
                row = rows[rid]
                elapsed = min(end, m.due) - self.now
                self.execution_s += elapsed
                row["motion_s"] += elapsed
                cost = m.energy(r.p, mass(r), end - m.began) - m.energy(
                    r.p, mass(r), self.now - m.began
                )
                r.wh = max(0, r.wh - cost)
                before = r.cell
                r.cell = self.table.advance(rid, end)
                row["distance_m"] += dist(before, r.cell)
            self.now = end
            for time, rid, kind in events:
                if time == end:
                    self.disrupt(self.bots[rid], kind)
            for rid, row in rows.items():
                if self.record_frame and (
                    rid in active or any(rid == key for _, key, _ in events)
                ):
                    row["samples"].append(self.sample(self.bots[rid]))
        for rid, row in rows.items():
            r = self.bots[rid]
            if rid in active and not r.down and rid not in self.table.moves:
                idle = max(0, 1 - row["motion_s"])
                if idle > 1e-10:
                    r.wh = max(
                        min(r.wh, self.reserve(r, r.cell)), r.wh - idle * r.p.idle_wh_s
                    )
            if rid not in active and not r.down:
                self.operate(r, None, row)
            row.update(energy=max(0, row["wh"] - r.wh), after_wh=r.wh, end=r.cell)
