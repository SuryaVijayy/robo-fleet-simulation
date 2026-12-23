from math import pi

from warehouse.physical.geometry import Floor, Shape

from .test_layout import layout


def test_oriented_narrow_aisle():
    g = Floor(layout(aisles=[{"start": [2, 4], "end": [8, 4], "width": 1.2}]))
    flat = Shape("rectangle", 0.8, 1.8, 0.1, "test")
    large = Shape("circle", 1.4, 1.4, 0.1, "test")
    assert g.segment(flat, (3, 4), (7, 4), 0)
    assert not g.free(flat.footprint((4, 4), pi / 2), "test")
    assert not g.segment(flat, (3, 4), (7, 4), 0, pi / 2)
    assert not g.segment(large, (3, 4), (7, 4), 0)


def test_corner_and_distance():
    g = Floor(layout(obstacles=[{"id": "box", "rectangle": [4, 4, 2, 2]}]))
    shape = Shape("circle", 1, 1, 0.1, "test")
    assert not g.segment(shape, (2, 5.5), (5.5, 2), -pi / 4)
    assert g.segment(shape, (2, 5), (5, 2), -pi / 4)
    rectangle = Shape("rectangle", 1, 2, 0.1, "test")
    assert rectangle.sweep((1, 2), (7, 2), 0).intersects(shape.footprint((4, 2), 0))


def test_zone_direction_and_access():
    g = Floor(
        layout(
            zones=[
                {
                    "vertices": [[3, 2], [7, 2], [7, 6], [3, 6]],
                    "direction": [1, 0],
                    "allowed_models": ["A"],
                }
            ]
        )
    )
    a = Shape("circle", 0.4, 0.4, 0, "A")
    b = Shape("circle", 0.4, 0.4, 0, "B")
    assert g.segment(a, (2, 4), (8, 4), 0)
    assert not g.segment(a, (8, 4), (2, 4), pi)
    assert not g.segment(b, (2, 4), (8, 4), 0)
