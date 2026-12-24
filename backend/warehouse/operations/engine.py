"""Single-writer coordinator. Each frame describes the interval starting at its tick."""

from math import inf

from ..fleet.matching import match
from .demand import duration, orders, stream
from .resources import Energy, Pool, Reliability, charge, drain
from .routing import Reservations, Roads


class Robot:
    def __init__(self, s, u):
        self.u = u
        self.id = u.id
        self.p = u.profile
        self.cell = u.cell
        self.wh = self.p.capacity_wh * u.initial_soc
        self.clock = Reliability(s.seed, u)
        self.speed = stream(s.seed, "speed", u.id)
        self.state = "idle"
        self.job = self.service = self.pool = None
        self.loaded = False
        self.down = self.wait = self.idle_since = 0

    def goal(self):
        if self.pool:
            return self.pool.grants.get(self.id)
        if self.job:
            return self.job.delivery if self.loaded else self.job.pickup


class Engine:
    def __init__(self, s):
        self.s = s
        self.setup_navigation(s)
        self.bots = {u.id: Robot(s, u) for u in sorted(s.robots, key=lambda r: r.id)}
        self.chargers = [Pool(spec) for spec in s.chargers]
        self.services = {}
        for spec in s.services:
            pool = Pool(spec)
            for p in spec.cells:
                self.services[p] = pool
        for r in self.bots.values():
            if r.wh < self.need(r, r.cell):
                raise ValueError(f"{r.id} cannot initially reach a charger")
        self.orders = self.make_orders()
        self.queue = {}
        self.delivered = {}
        self.events = []
        self.frames = []
        self.t = 0

        self.seen = set()
        self.jams = set()

    def setup_navigation(self, s):
        self.roads = Roads(s)
        self.energy = Energy(self.roads)
        self.table = Reservations(self.roads, s.robots)

    def make_orders(self):
        return orders(self.s)

    def distance_to(self, r, goal):
        return self.roads.distance(goal).get(r.cell, inf)

    def matching_costs(self, costs):
        return costs

    def charger_cost(self, r, goal, origin=None):
        return self.roads.distance(goal).get(origin or r.cell, inf) * self.energy.step(
            r.p
        )

    def advance_move(self, r, move, row):
        if move.due == self.t + 1:
            r.cell = self.table.finish(r.id, self.t + 1)
            r.wh = max(0, r.wh - (move.due - move.began) * r.p.move_wh_s)

    def log(self, kind, r=None, job=None, detail=""):
        self.events.append(
            {
                "tick": self.t,
                "kind": kind,
                "robot": r.id if r else None,
                "task": job.id if job else None,
                "detail": detail,
            }
        )

    def release(self, r):
        if r.pool:
            r.pool.release(r.id)
        r.pool = None
        if r.cell in self.services:
            self.services[r.cell].release(r.id)

    def cancel_move(self, r):
        self.table.cancel(r.id)

    def failure(self, r):
        if r.down:
            if self.t < r.down:
                return
            r.down = 0
            self.log("repaired", r, r.job)
        if self.t not in r.u.failures and r.clock.remaining > 0:
            return
        self.breakdown(r)

    def breakdown(self, r):
        r.down = self.t + r.clock.repair()
        self.log("failure", r, r.job, f"repair due {r.down}")
        if r.id in self.table.moves:
            self.cancel_move(r)
            self.log("reservation_cancelled", r, r.job)
        self.release(r)
        if not r.loaded:
            r.service = None
        r.wait = 0
        if r.job:
            if r.loaded:
                self.log("cargo_retained", r, r.job)
            else:
                self.queue[r.job.id] = r.job
                self.log("requeued", r, r.job)
                r.job = None

    def need(self, r, cell, job=None, loaded=False, service=None):
        return self.energy.need(r.p, cell, job, loaded, service)

    def job_cost(self, r, job):
        return self.distance_to(r, job.pickup)

    def reserve(self, r, cell):
        if r.pool and r.goal() is not None:
            return self.charger_cost(r, r.goal(), cell)
        return self.need(r, cell, r.job, r.loaded, r.service)

    def request_charge(self, r):
        choices = []
        for i, pool in enumerate(self.chargers):
            d = min(self.charger_cost(r, c) for c in pool.spec.cells)
            if d < inf and d <= r.wh + 1e-8:
                choices.append(
                    (
                        min(self.distance_to(r, c) for c in pool.spec.cells),
                        len(pool.queue) + len(pool.grants),
                        i,
                    )
                )
        if not choices:
            raise RuntimeError("Energy invariant lost")
        r.pool = self.chargers[min(choices)[2]]
        r.pool.request(r.id)
        self.log("charge_requested", r)

    def dispatch_available(self, r):
        return True

    def planning_order(self):
        return sorted(self.bots.values(), key=lambda r: (-r.wait, r.id))

    def optimize(self, idle, jobs):
        return None

    def admissible(self, jobs):
        return jobs

    def dispatch(self):
        jobs = sorted(self.queue.values(), key=lambda o: (-o.priority, o.release, o.id))
        idle = []
        for r in self.bots.values():
            if (
                r.down
                or r.job
                or r.pool
                or r.id in self.table.moves
                or not self.dispatch_available(r)
            ):
                continue
            if r.wh <= self.s.threshold * r.p.capacity_wh:
                self.request_charge(r)
            else:
                idle.append(r)
        jobs = self.admissible(jobs)
        pairs = self.optimize(idle, jobs)
        if pairs is not None:
            jobs = []
            idle = [r for r in idle if all(r != bot for bot, _ in pairs)]
        else:
            pairs = []
        for priority in sorted({j.priority for j in jobs}, reverse=True):
            if not idle:
                break
            group = [o for o in jobs if o.priority == priority]
            costs = []
            for r in idle:
                row = []
                for o in group:
                    need = self.need(r, r.cell, o)
                    ok = o.kg <= r.p.payload_kg and need <= r.wh
                    row.append(self.job_cost(r, o) if ok else None)
                    if not ok and (r.id, o.id) not in self.seen:
                        self.seen.add((r.id, o.id))
                        self.log(
                            "ineligible",
                            r,
                            o,
                            "payload" if o.kg > r.p.payload_kg else "route or energy",
                        )
                costs.append(row)
            if self.s.policy == "batch":
                selected = match(self.matching_costs(costs))
            else:
                selected = []
                unused = set(range(len(idle)))
                for j in range(len(group)):
                    eligible = [i for i in unused if costs[i][j] is not None]
                    if eligible:
                        i = min(
                            eligible,
                            key=lambda i: (
                                idle[i].idle_since
                                if self.s.policy == "fifo"
                                else costs[i][j],
                                idle[i].id,
                            ),
                        )
                        selected.append((i, j))
                        unused.remove(i)
            for i, j in selected:
                pairs.append((idle[i], group[j]))
            idle = [r for r in idle if all(r != bot for bot, _ in pairs)]
        for r, o in pairs:
            r.job = self.queue.pop(o.id)
            self.log("assigned", r, o)
        for r in idle:
            if r.wh < r.p.capacity_wh and (
                (
                    self.s.charging == "opportunity"
                    and r.wh <= self.s.opportunity * r.p.capacity_wh
                )
                or any(
                    o.kg <= r.p.payload_kg
                    and r.wh < self.need(r, r.cell, o) <= r.p.capacity_wh
                    for o in self.queue.values()
                )
            ):
                self.request_charge(r)

    def plan_charging(self):
        for pool in self.chargers:

            def choose(i, cells):
                r = self.bots[i]
                ds = [(self.distance_to(r, p), p) for p in cells]
                return min(
                    (
                        (d, p)
                        for d, p in ds
                        if d < inf and self.charger_cost(r, p) <= r.wh + 1e-8
                    ),
                    default=(0, None),
                )[1]

            pool.admit(choose)

    def service_at(self, r):
        pool = self.services.get(r.cell)
        if pool:
            pool.request(r.id)
            pool.admit(lambda rid, cells: self.bots[rid].cell)
            if r.id not in pool.grants:
                return "service_queue"
        if r.service is None:
            r.service = r.job.unload if r.loaded else r.job.load
        return "unloading" if r.loaded else "loading"

    def complete_service(self, r, at):
        if r.cell in self.services:
            self.services[r.cell].release(r.id)
        r.service = None
        kind = "delivered" if r.loaded else "picked"
        self.events.append(
            {"tick": at, "kind": kind, "robot": r.id, "task": r.job.id, "detail": ""}
        )
        if r.loaded:
            self.delivered[r.job.id] = at
            r.job = None
            r.idle_since = at
        r.loaded = not r.loaded

    def move(self, r, goal):
        length = duration(self.s, r.u, r.speed)
        for b in self.table.options(r.cell, goal, self.t, length):
            required = self.reserve(r, b)
            if r.pool:
                required = self.roads.distance(goal).get(b, inf) * self.energy.step(r.p)
            if r.wh + 1e-8 >= length * r.p.move_wh_s + required and self.table.reserve(
                r.id, r.cell, b, self.t, length
            ):
                return True
        return False

    def at_goal(self, r):
        return r.cell == r.goal()

    def before_approach(self, r):
        return None

    def decide(self, r):
        if r.down:
            return "failed"
        if r.id in self.table.moves:
            return "to_charger" if r.pool else "moving"
        if r.pool:
            if r.goal() is None:
                return "charge_queue"
            if r.goal() == r.cell:
                return "charging"
            return "to_charger" if self.move(r, r.goal()) else "blocked_charger"
        while r.job:
            waiting = self.before_approach(r)
            if waiting:
                return waiting
            if not self.at_goal(r):
                return "moving" if self.move(r, r.goal()) else "blocked"
            state = self.service_at(r)
            if r.service != 0:
                return state
            self.complete_service(r, self.t)
        return "idle"

    def clear_idle(self):
        # Move parked robots away from contested cells if they can still reach a dock.
        targets = {r.goal() for r in self.bots.values() if r.goal() is not None}
        for r in self.bots.values():
            if r.state != "idle" or r.wh <= 0:
                continue
            if r.cell not in targets:
                continue
            for b in self.roads.edges[r.cell]:
                if b not in targets and b not in self.table.cells and self.move(r, b):
                    r.state = "yielding"
                    self.log("yield", r)
                    break

    def detect(self):
        links = {}
        for r in self.bots.values():
            blocked = r.state in ("blocked", "blocked_charger")
            r.wait = r.wait + 1 if blocked else 0
            if not blocked:
                continue
            d = self.roads.distance(r.goal())
            blockers = [
                self.table.cells[b]
                for b in self.roads.edges[r.cell]
                if b in self.table.cells and d.get(b, inf) < d[r.cell]
            ]
            if blockers:
                links[r.id] = min(blockers)
            if r.wait == 8:
                self.log("stall", r, r.job)
        cycles = set()
        for origin in links:
            i = origin
            path = []
            while i in links and i not in path:
                path.append(i)
                i = links[i]
            if i in path:
                group = tuple(sorted(path[path.index(i) :]))
                if all(self.bots[k].wait >= 3 for k in group):
                    cycles.add(group)
        for group in sorted(cycles - self.jams):
            self.log("deadlock", detail=",".join(group))
        self.jams = cycles

    def step(self):
        if self.t >= self.s.ticks:
            raise StopIteration
        for o in self.orders:
            if o.release == self.t:
                self.queue[o.id] = o
                self.log("released", job=o)
        for r in self.bots.values():
            self.failure(r)
        self.dispatch()
        self.plan_charging()
        for r in self.planning_order():
            r.state = self.decide(r)
        self.clear_idle()
        self.detect()
        frame = {
            "tick": self.t,
            "queued": len(self.queue),
            "robots": [],
            "charging_queue": sum(len(p.queue) for p in self.chargers),
        }
        self.execute_interval(frame)
        frame["event_count"] = len(self.events)
        self.frames.append(frame)
        self.t += 1
        return frame

    def execute_interval(self, frame):
        for unit in self.s.robots:
            r = self.bots[unit.id]
            before = r.wh
            move = self.table.moves.get(r.id)
            row = {
                "id": r.id,
                "cell": r.cell,
                "state": r.state,
                "task": r.job.id if r.job else None,
                "loaded": r.loaded,
                "wh": before,
                "move": move.end if move else None,
                "due": move.due if move else None,
                "began": move.began if move else None,
            }
            self.operate(r, move, row)
            row.update(energy=max(0, before - r.wh), after_wh=r.wh, end=r.cell)
            frame["robots"].append(row)

    def operate(self, r, move, row):
        p = r.p
        if r.state == "charging":
            r.wh = charge(p, r.wh)
            if r.wh >= p.capacity_wh:
                self.release(r)
                self.events.append(
                    {
                        "tick": self.t + 1,
                        "kind": "charged",
                        "robot": r.id,
                        "task": None,
                        "detail": "",
                    }
                )
        elif not r.down:
            if r.job or move:
                r.clock.remaining -= 1
            if move:
                self.advance_move(r, move, row)
            elif r.state in ("loading", "unloading"):
                r.service -= 1
                r.wh = drain(p, r.wh, False, self.reserve(r, r.cell))
                if r.service == 0:
                    self.complete_service(r, self.t + 1)
            else:
                r.wh = drain(p, r.wh, False, self.reserve(r, r.cell))

    def run(self):
        while self.t < self.s.ticks:
            self.step()
        return self
