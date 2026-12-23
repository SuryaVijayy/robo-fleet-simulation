from .matching import match


def fifo(robots, orders, distances):
    available = sorted(robots, key=lambda r: (r.idle_since, r.id))
    for o in orders:
        for r in available:
            if r.cell in distances(o.pickup):
                available.remove(r)
                yield r.id, o.id
                break


def nearest(robots, orders, distances):
    available = list(robots)
    for o in orders:
        costs = distances(o.pickup)
        r = min(
            (r for r in available if r.cell in costs),
            key=lambda r: (costs[r.cell], r.id),
            default=None,
        )
        if r:
            available.remove(r)
            yield r.id, o.id


def batch(robots, orders, distances):
    rows = sorted(robots, key=lambda r: r.id)
    costs = [[distances(o.pickup).get(r.cell) for o in orders] for r in rows]
    for i, j in match(costs):
        yield rows[i].id, orders[j].id


POLICIES = {"fifo": fifo, "nearest": nearest, "batch": batch}
