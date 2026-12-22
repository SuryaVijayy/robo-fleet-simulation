def fifo(robots, orders, distances):
    available = sorted(robots, key=lambda r:(r.idle_since,r.id))
    for o in orders:
        for r in available:
            if r.cell in distances(o.pickup):
                available.remove(r)
                yield r.id, o.id
                break


POLICIES = {"fifo":fifo}
