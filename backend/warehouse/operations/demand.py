import itertools
from math import ceil
from random import Random

from .model import Order


def stream(seed, *names):
    return Random(repr((seed, *names)))


def orders(s, *, locations=None, order_type=Order):
    if s.orders is not None:
        return sorted(s.orders, key=lambda o: (o.release, o.id))
    d = s.demand
    arrivals = stream(s.seed, "arrivals")
    endpoints = stream(s.seed, "locations")
    priority = stream(s.seed, "priority")
    service = stream(s.seed, "service")
    floor = locations if locations is not None else [
        (x, y)
        for y in range(s.height)
        for x in range(s.width)
        if (x, y) not in s.obstacles
    ]
    result = []
    boundaries = sorted(
        {0, s.ticks} | {t for w in d.spikes for t in (w.start, w.end) if t < s.ticks}
    )
    for start, end in itertools.pairwise(boundaries):
        rate = d.per_minute / 60
        for w in d.spikes:
            if w.start <= start < w.end:
                rate *= w.multiplier
        if not rate:
            continue
        t = start
        while (t := t + arrivals.expovariate(rate)) < end:
            if len(result) >= 1000:
                raise ValueError(
                    "More than 1,000 generated orders. Reduce rate or horizon."
                )
            result.append(
                order_type(
                    id=f"O{len(result) + 1:04}",
                    release=int(t),
                    pickup=endpoints.choice(d.pickups or floor),
                    delivery=endpoints.choice(d.deliveries or floor),
                    priority=int(priority.random() < d.rush_probability),
                    load=service.randint(*d.load),
                    unload=service.randint(*d.unload),
                    kg=d.kg,
                )
            )
    return result


def duration(s, r, rng):
    p = r.profile
    return max(
        1,
        ceil(
            s.cell_m / (p.speed_m_s * (1 + rng.uniform(-p.variability, p.variability)))
        ),
    )
