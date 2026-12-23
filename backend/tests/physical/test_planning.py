from warehouse.physical.geometry import Shape, angle
from warehouse.physical.planning import AnyAngle, GridPlanner

from .test_layout import layout


def test_grid_and_any_angle():
    a, b = (1.2, 1.4), (8.6, 6.5)
    model = Shape("circle", 0.4, 0.4, 0.05, "m")
    empty = AnyAngle(layout())
    result = empty.plan(a, b, model)
    assert result.points == (a, b)
    assert result.distance < GridPlanner(10, 8, []).plan((1, 1), (9, 7)).distance
    planner = AnyAngle(layout(obstacles=[{"id": "wall", "rectangle": [4, 0, 1, 6]}]))
    route = planner.plan(a, b, model)
    assert route.points[0] == a and route.points[-1] == b and len(route.points) > 2
    previous = None
    for u, v in zip(route.points, route.points[1:]):
        assert planner.valid(model, u, v, previous)
        previous = angle(u, v)
    assert planner.plan(a, b, model) is route


def test_unreachable_and_bounded():
    model = Shape("circle", 0.4, 0.4, 0, "m")
    s = layout(obstacles=[{"id": "wall", "rectangle": [4, 0, 1, 8]}])
    assert AnyAngle(s, limit=0).plan((2, 4), (7, 4), model).status == "budget"
    assert AnyAngle(s).plan((2, 4), (7, 4), model).status in ("unreachable", "budget")
