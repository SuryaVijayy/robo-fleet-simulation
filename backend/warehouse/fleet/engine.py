from collections import Counter

from .allocation import POLICIES
from .model import Event, Robot, Scenario
from .recovery import Recovery
from .reservations import Table
from .routing import Budget, Distances, route


class Clock:
    """Only the coordinator mutates positions and advances logical time."""

    def __init__(self, scenario: Scenario):
        self.scenario = scenario
        self.t = 0
        self.robots = {
            r.id: Robot(r.id, r.cell)
            for r in sorted(scenario.robots, key=lambda r: r.id)
        }
        self.queue = {}
        self.events = []

    def begin(self):
        for r in self.robots.values():
            if r.state == "completed" and r.idle_since <= self.t:
                r.state = "idle"
        for o in sorted(self.scenario.orders, key=lambda o: o.id):
            if o.release == self.t:
                self.queue[o.id] = o
                self.events.append(Event(self.t, "released", task=o.id))

    def assign(self, robot_id, task_id):
        r = self.robots[robot_id]
        if r.state != "idle" or task_id not in self.queue:
            raise ValueError("Invalid dispatch")
        r.task = self.queue.pop(task_id)
        r.assigned_at = self.t
        r.state = "assigned"
        self.events.append(Event(self.t, "assigned", r.id, task_id))
        self.arrive(r)

    def arrive(self, r):
        if not r.task:
            return
        if not r.loaded and r.cell == r.task.pickup:
            r.loaded = True
            self.events.append(Event(self.t, "picked", r.id, r.task.id))
        if r.loaded and r.cell == r.task.delivery:
            self.events.append(Event(self.t, "delivered", r.id, r.task.id))
            r.state, r.idle_since = "completed", self.t + 1
            r.task, r.loaded, r.waits = None, False, 0

    def advance(self, positions):
        self.t += 1
        for rid, r in self.robots.items():
            moved = r.cell != positions[rid]
            r.cell = positions[rid]
            r.waits = r.waits + 1 if r.task and not moved else 0
            if r.task or moved:
                r.state = "moving" if moved else "waiting"
            elif r.state == "moving":
                r.state = "idle"
            self.arrive(r)


def safe(grid, starts, ends):
    if set(starts) != set(ends) or len(set(ends.values())) != len(ends):
        return False
    owners = {p: i for i, p in starts.items()}
    for i, a in starts.items():
        b = ends[i]
        if b != a and (
            b not in grid.neighbors(a) or (b in owners and ends[owners[b]] == a)
        ):
            return False
    return True


class Engine(Clock):
    def __init__(self, scenario, budget=None):
        super().__init__(scenario)
        self.distances = Distances(scenario)
        self.recovery = Recovery()
        # Keep Phase 2 defaults for existing experiments. Limit the share
        # a single search can consume in larger fleets.
        self.budget = budget or Budget(
            per_search=300 if len(scenario.robots) > 16 else 10_000
        )
        self.searches = Counter()
        self.initial_budget = self.budget.remaining
        self.blockers = {}
        self.stop = None
        self.frames = []
        self.actions = {}
        self.done = set()

    def dispatch(self):
        self.begin()
        for o in list(self.queue.values()):
            reach = self.distances(o.pickup)
            if o.delivery not in reach or not any(
                r.cell in reach for r in self.robots.values()
            ):
                self.events.append(
                    Event(self.t, "failed", task=o.id, detail="disconnected")
                )
                self.done.add(o.id)
                del self.queue[o.id]
        idle = [
            r
            for r in self.robots.values()
            if r.state == "idle" and r.id not in self.recovery.frozen
        ]
        if idle and self.queue:
            pairs = list(
                POLICIES[self.scenario.policy](
                    idle, list(self.queue.values()), self.distances
                )
            )
            for rid, oid in pairs:
                self.assign(rid, oid)

    def plan(self):
        priority, yields, horizon = self.recovery.observe(
            self, self.distances, self.blockers
        )
        starts = {i: r.cell for i, r in self.robots.items()}
        table = Table(starts, self.t, horizon)

        def rank(i):
            r = self.robots[i]
            return (
                priority.index(i) if i in priority else len(priority),
                -r.waits,
                r.assigned_at,
                i,
            )

        self.blockers = {}
        ends = starts.copy()
        for i in sorted(starts, key=rank):
            r = self.robots[i]
            target = yields.get(i, r.target)
            if target is None or i in self.recovery.frozen:
                continue
            path, reason, blocked = route(
                self.scenario, table, i, target, self.distances, self.budget
            )
            if self.budget.remaining <= 0:
                self.searches["work_limit"] += 1
                self.stop = "work_limit"
                return
            self.searches[reason] += 1
            if reason == "horizon" and path[-1] == r.cell:
                self.searches["no_progress"] += 1
            if reason == "budget":
                self.events.append(Event(self.t, "search_limit", i))
            if reason == "horizon" and path[-1] == r.cell:
                path = [r.cell]
            if not table.replace(i, path):
                self.stop = "safety_stop"
                return
            ends[i] = table.paths[i][1]
            if ends[i] == r.cell and blocked:
                self.blockers[i] = min(blocked)
        if not safe(self.scenario, starts, ends):
            self.stop = "safety_stop"
            return
        frozen = self.recovery.frozen
        if frozen and not any(
            r.task and i not in frozen for i, r in self.robots.items()
        ):
            future = any(o.release > self.t for o in self.scenario.orders)
            available = any(
                r.id not in frozen and r.cell in self.distances(o.pickup)
                for r in self.robots.values()
                for o in self.queue.values()
            )
            if not future and not available:
                self.stop = "stalled"
                return
        self.actions = {}
        for i, r in self.robots.items():
            moved = ends[i] != r.cell
            if i in yields and moved:
                self.events.append(Event(self.t, "yield", i))
            if r.task:
                action = ("loaded" if r.loaded else "empty") if moved else "wait"
            else:
                action = "recovery" if moved else "idle"
            self.actions[i] = action
        self.advance(ends)

    def step(self):
        """Return the current tick snapshot and prepare the next joint state."""
        if self.stop:
            raise StopIteration
        if self.t < self.scenario.ticks:
            self.dispatch()
        self.done.update(e.task for e in self.events if e.kind == "delivered")
        if len(self.done) == len(self.scenario.orders):
            self.stop = "finished"
        elif self.t >= self.scenario.ticks:
            self.stop = "tick_limit"
        frame = {
            "tick": self.t,
            "robots": [
                {
                    "id": i,
                    "cell": r.cell,
                    "state": r.state,
                    "task": r.task.id if r.task else None,
                    "loaded": r.loaded,
                    "action": self.actions.get(i, "idle"),
                }
                for i, r in self.robots.items()
            ],
        }
        self.frames.append(frame)
        if not self.stop:
            self.plan()
        return frame

    def __iter__(self):
        while not self.stop:
            yield self.step()

    def run(self):
        for _ in self:
            pass
        return self
