from .model import Event, Robot, Scenario


class Clock:
    """Only the coordinator mutates positions and advances logical time."""
    def __init__(self, scenario: Scenario):
        self.scenario = scenario
        self.t = 0
        self.robots = {r.id: Robot(r.id, r.cell) for r in sorted(scenario.robots, key=lambda r:r.id)}
        self.queue = {}
        self.events = []

    def begin(self):
        for r in self.robots.values():
            if r.state == "completed" and r.idle_since <= self.t:
                r.state = "idle"
        for o in sorted(self.scenario.orders, key=lambda o:o.id):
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
