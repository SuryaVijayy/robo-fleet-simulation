"""Track persistent dependencies and coordinate a bounded yielding maneuver."""

from collections import defaultdict, deque
from dataclasses import dataclass
from math import dist


def cycles(graph):
    """Strongly connected components with more than one participant."""

    def reachable(start):
        seen = set()
        pending = [start]
        while pending:
            node = pending.pop()
            if node not in seen:
                seen.add(node)
                pending.extend(graph.get(node, ()))
        return seen

    remaining = set(graph)
    groups = []
    reaches = {node: reachable(node) for node in graph}
    while remaining:
        node = min(remaining)
        group = {other for other in reaches[node] if node in reaches.get(other, ())}
        remaining -= group
        if len(group) > 1:
            groups.append(tuple(sorted(group)))
    return groups


@dataclass
class Progress:
    goal: tuple
    distance: float
    since: int
    visited: deque
    repeated: bool = False

    def visit(self, cell, now):
        distance = dist(cell, self.goal)
        if distance < self.distance - 0.12:
            self.since, self.distance = now, distance
            self.visited.clear()
            self.repeated = False
        position = tuple(round(x / 0.18) for x in cell)
        if self.visited and self.visited[-1] == position:
            return
        self.repeated |= position in self.visited
        self.visited.append(position)


@dataclass
class Maneuver:
    leader: str
    yielder: str
    until: int
    progress: float
    goal: tuple
    group: tuple


class Coordinator:
    def __init__(self, *, exclusive=False):
        self.exclusive = exclusive
        self.progress = {}
        self.edge_since = {}
        self.attempts = defaultdict(int)
        self.retry_after = {}
        self.lease = {}
        self.labels = {}
        self.episodes = set()

    def observe(self, engine):
        now = engine.t
        blockers = {}
        transient = set()
        all_edges = {}
        for rid, r in engine.bots.items():
            target = r.goal()
            attempt = engine.intents.get(rid)
            if (
                not target
                or r.down
                or r.state
                in (
                    "intersection_wait",
                    "access_wait",
                    "staging",
                    "staged",
                    "stage_blocked",
                    "parking",
                    "park_blocked",
                )
            ):
                self.progress.pop(rid, None)
                continue
            key = (target, r.job.id if r.job else None, r.loaded)
            last = self.progress.get(rid)
            if not last or last[0] != key:
                last = (
                    key,
                    Progress(target, dist(r.cell, target), now, deque(maxlen=20)),
                )
                self.progress[rid] = last
            last[1].visit(r.cell, now)
            if attempt:
                for dependency in attempt:
                    other = dependency["robot"]
                    if dependency["expires"] is not None:
                        transient.add(rid)
                    else:
                        edge = (rid, other)
                        all_edges[edge] = self.edge_since.get(edge, now)
                        blockers.setdefault(rid, set()).add(other)
        self.edge_since = all_edges
        graph = {}
        for (rid, other), since in all_edges.items():
            if now - since >= 2:
                graph.setdefault(rid, set()).add(other)
        cycle_groups = cycles(graph)
        active = set()
        groups = []
        self.labels = {}
        for group in cycle_groups:
            active.add(("deadlock", group))
            groups.append(group)
            for rid in group:
                self.labels[rid] = "deadlock"
        for rid, r in engine.bots.items():
            if rid not in self.progress or rid in self.labels:
                continue
            key, progress = self.progress[rid]
            elapsed = now - progress.since
            state = engine.route_status.get(rid)
            if state in ("unreachable", "budget") and r.state.startswith("blocked"):
                label = "planning_limit" if state == "budget" else "route_unavailable"
            elif progress.repeated and elapsed >= 6:
                label = "livelock"
            elif (
                elapsed >= 7
                and r.state.startswith("blocked")
                and (rid in graph or rid not in transient)
            ):
                label = "starvation"
            elif r.state.startswith("blocked"):
                label = (
                    "temporary_wait"
                    if rid in transient or elapsed < 7
                    else "starvation"
                )
            else:
                continue
            self.labels[rid] = label
            if label in ("livelock", "starvation"):
                active.add((label, (rid,)))
                group = tuple(sorted({rid, *blockers.get(rid, ())}))
                if group not in groups:
                    groups.append(group)
        for name, group in sorted(active - self.episodes):
            engine.log(name, detail=",".join(group))
        self.episodes = active
        for rid, label in self.labels.items():
            r = engine.bots[rid]
            engine.trace(
                r,
                "coordination",
                classification=label,
                goal=r.goal(),
                repeated_position=self.progress[rid][1].repeated
                if rid in self.progress
                else False,
                dependencies=sorted(blockers.get(rid, ())),
                no_progress=now - self.progress[rid][1].since
                if rid in self.progress
                else 0,
            )
        return groups, blockers

    def expire(self, engine):
        for rid, maneuver in list(self.lease.items()):
            leader = engine.bots[maneuver.leader]
            yielder = engine.bots[rid]
            success = (
                leader.goal() != maneuver.goal
                or dist(leader.cell, maneuver.goal) + 0.75 < maneuver.progress
            )
            invalid = leader.down or yielder.down
            if success or invalid or engine.t >= maneuver.until:
                result = (
                    "recovery_success"
                    if success and not invalid
                    else "recovery_timeout"
                )
                engine.log(result, leader, leader.job, f"yielded by {rid}")
                del self.lease[rid]

    def participants(self):
        return {rid for m in self.lease.values() for rid in m.group} | (
            set(self.lease) if self.exclusive else set()
        )

    def recover(self, engine, groups, blockers):
        busy = self.participants()
        for group in groups:
            if busy.intersection(group):
                continue
            leaders = sorted(
                (
                    engine.bots[rid]
                    for rid in group
                    if engine.bots[rid].goal()
                    and not engine.bots[rid].down
                    and rid not in engine.table.moves
                ),
                key=lambda r: (
                    (self.progress[r.id][1].since, -r.wait, r.id)
                    if r.id in self.progress
                    else (engine.t, 0, r.id)
                ),
            )
            for leader in leaders:
                target = leader.goal()
                key = (
                    leader.id,
                    target,
                    leader.job.id if leader.job else None,
                    leader.loaded,
                )
                candidates = sorted(
                    blockers.get(leader.id, ()),
                    key=lambda rid: (engine.bots[rid].goal() is not None, rid),
                )
                if (
                    not candidates
                    or self.attempts[key] >= 3
                    or self.retry_after.get(key, 0) > engine.t
                ):
                    continue
                self.attempts[key] += 1
                self.retry_after[key] = engine.t + 5
                engine.log(
                    "recovery_attempt",
                    leader,
                    leader.job,
                    f"try {self.attempts[key]} with {','.join(candidates)}",
                )
                for bid in candidates:
                    # A cycle may also depend on a blocker outside its SCC.
                    if self.exclusive and bid in busy:
                        continue
                    other = engine.bots[bid]
                    if (
                        other.down
                        or bid in engine.table.moves
                        or other.service is not None
                        or other.pool
                    ):
                        continue
                    if engine.retreat(other, leader):
                        self.lease[bid] = Maneuver(
                            leader.id,
                            bid,
                            engine.t + 14,
                            dist(leader.cell, target),
                            target,
                            group,
                        )
                        busy.update(group)
                        if self.exclusive:
                            busy.add(bid)
                        engine.log(
                            "recovery_committed",
                            other,
                            other.job,
                            f"yielding to {leader.id}",
                        )
                        break
                else:
                    engine.log("recovery_no_escape", leader, leader.job)
                break
