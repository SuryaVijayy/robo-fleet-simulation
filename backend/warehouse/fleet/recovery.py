"""Bounded recovery per blocked group. Unrelated robots continue to run."""

from .model import Event


class Recovery:
    def __init__(self):
        self.progress = {}
        self.cycles = {}
        self.episodes = {}
        self.frozen = set()

    def observe(self, clock, distances, blockers):
        t, robots = clock.t, clock.robots
        stalled = []
        active = {
            e.robot for e in clock.events if e.tick == t and e.kind == "delivered"
        }
        for rid, r in robots.items():
            if not r.task or rid in self.frozen:
                continue
            key = (rid, r.task.id, r.loaded)
            d = distances(r.target)[r.cell]
            best, since = self.progress.get(key, (d, t))
            if d < best:
                best, since = d, t
            self.progress[key] = best, since
            if since == t:
                active.add(rid)
            if t - since >= 8:
                stalled.append(rid)

        for group in list(self.episodes):
            if active.intersection(group) or not any(robots[i].task for i in group):
                clock.events.append(Event(t, "resolved", detail=",".join(group)))
                del self.episodes[group]
                for i in group:
                    r = robots[i]
                    if r.task:
                        self.progress[i, r.task.id, r.loaded] = (
                            distances(r.target)[r.cell],
                            t,
                        )

        # Follow the first deterministic dependency for each blocked robot.
        cycles = set()
        for rid in sorted(blockers):
            chain = []
            while rid in blockers and rid not in chain:
                chain.append(rid)
                rid = blockers[rid]
            if rid in chain:
                cycles.add(tuple(sorted(chain[chain.index(rid) :])))
        self.cycles = {g: self.cycles.get(g, 0) + 1 for g in sorted(cycles)}
        candidates = [(g, "deadlock") for g, n in self.cycles.items() if n >= 3]
        for rid in stalled:
            group = {rid}
            while rid in blockers and blockers[rid] not in group:
                rid = blockers[rid]
                group.add(rid)
            candidates.append((tuple(sorted(group)), "stall"))
        for group, kind in candidates:
            if self.frozen.intersection(group) or any(
                set(group).intersection(g) for g in self.episodes
            ):
                continue
            self.episodes[group] = t
            clock.events.append(Event(t, kind, detail=",".join(group)))

        priority, yields, horizon = [], {}, 16
        for group, start in list(self.episodes.items()):
            age = t - start
            detail = ",".join(group)
            if age >= 24:
                self.frozen.update(group)
                del self.episodes[group]
                clock.events.append(Event(t, "exhausted", detail=detail))
                continue
            if age % 8 == 0:
                clock.events.append(
                    Event(t, "retry", detail=f"{detail} round {age // 8 + 1}")
                )
            priority.extend(group[1:] + group[:1])
            if age >= 8:
                horizon = 32
            if age >= 16:
                occupied = {r.cell for r in robots.values()}
                targets = {r.target for r in robots.values()}
                # Prefer an idle blocker, then an off-aisle neighbor.
                for i in sorted(group, key=lambda i: (robots[i].task is not None, i)):
                    if i not in blockers.values():
                        continue
                    cells = [
                        p
                        for p in clock.scenario.neighbors(robots[i].cell)
                        if p not in occupied | targets
                    ]
                    if cells:
                        yields[i] = min(
                            cells, key=lambda p: len(list(clock.scenario.neighbors(p)))
                        )
                        priority.insert(0, i)
                        break
        return priority, yields, horizon
