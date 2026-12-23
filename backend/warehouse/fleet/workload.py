from random import Random

from .model import MAX_ROBOTS, Order, Scenario, Start


def generate(
    width=20,
    height=20,
    obstacles=(),
    size=4,
    count=20,
    seed=42,
    policy="fifo",
    ticks=300,
    robots=None,
    orders=None,
):
    if not (
        1 <= width <= 100
        and 1 <= height <= 100
        and type(size) is int
        and 1 <= size <= MAX_ROBOTS
        and 1 <= count <= 100
    ):
        raise ValueError("Grid, fleet or order count outside supported limits")
    shelves = frozenset(obstacles)
    floor = [
        (x, y) for y in range(height) for x in range(width) if (x, y) not in shelves
    ]
    if not floor or (robots is None and size > len(floor)):
        raise ValueError("Insufficient open floor for fleet")
    if robots is None:
        Random(f"starts/{seed}").shuffle(floor_copy := floor.copy())
        robots = [Start(f"R{i:02}", c) for i, c in enumerate(floor_copy[:size], 1)]
    if orders is None:
        rng = Random(f"orders/{seed}")
        orders = [
            Order(f"T{i + 1:03}", rng.choice(floor), rng.choice(floor), i // 5 * 10)
            for i in range(count)
        ]
    return Scenario(
        width, height, shelves, tuple(robots), tuple(orders), seed, policy, ticks
    )
