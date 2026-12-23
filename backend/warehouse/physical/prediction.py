"""Bounded alternatives over validated lattice connectors."""

from math import dist

from shapely.geometry import LineString, Point

from .budget import mass


def score(e, r, path):
    cfg = e.s.strategy
    seconds = path.cost(r.p, mass(r), "time")
    energy = path.cost(r.p, mass(r), "energy")
    points = [r.cell] + [m.end for m in path.legs]
    line = LineString(points)
    radius = e.table.shapes[r.id].radius + r.p.clearance
    blockers = [
        k
        for k in e.table.index.query(line.buffer(radius).bounds)
        if k != r.id and line.distance(e.table.regions[k]) <= radius
    ]
    wait = sum(
        min(12, e.table.moves[k].due - e.t) if k in e.table.moves else 6
        for k in blockers
    )
    queue = sum(1 for p in e.access.queue.values() if line.distance(Point(p)) < 1)
    history = sum(v for p, v in e.heat.items() if line.distance(Point(p)) < 1)
    cost = seconds + cfg.energy_price * energy
    if cfg.routing == "distance":
        cost = line.length
    elif cfg.routing in ("traffic", "reservation", "orthogonal"):
        cost += cfg.wait_price * (
            wait + queue * 2 + (history if cfg.routing == "traffic" else 0)
        )
    return cost, wait


def select(e, r, base, goal, final):
    cfg = e.s.strategy
    if not base.legs or cfg.routing == "legacy":
        return base
    choices = [base]
    a = r.cell
    d = dist(a, goal)
    if d > 2 and cfg.routing in ("traffic", "reservation", "distance", "time"):
        x, y = a
        u, v = goal
        for offset in (1.6, -1.6):
            b = ((x + u) / 2 + (y - v) * offset / d, (y + v) / 2 + (u - x) * offset / d)
            alternative = e.lattice.follow(
                (a, b, goal), r.p, e.table.headings[r.id], mass(r), final
            )
            if alternative:
                choices.append(alternative)
    if cfg.routing == "orthogonal" and a[0] != goal[0] and a[1] != goal[1]:
        for corner in ((a[0], goal[1]), (goal[0], a[1])):
            path = e.lattice.follow(
                (a, corner, goal), r.p, e.table.headings[r.id], mass(r), final
            )
            if path:
                choices.append(path)
    ranked = [score(e, r, path) for path in choices]
    best = min(range(len(choices)), key=lambda i: ranked[i][0] + (0.25 if i else 0))
    e.trace(
        r,
        "route_score",
        predicted_wait=ranked[best][1],
        alternatives=ranked,
        selected=best,
    )
    return choices[best]
