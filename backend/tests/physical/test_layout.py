import pytest

from warehouse.physical.layout import Layout


def layout(**fields):
    return Layout.model_validate(
        {
            "width": 10,
            "height": 8,
            "robots": [{"id": "A", "cell": [1.25, 1.5]}],
            "chargers": [{"cells": [[1, 1]]}],
            "orders": [],
        }
        | fields
    )


def test_layout_roundtrip():
    original = layout(
        obstacles=[{"id": "s", "rectangle": [3, 1, 1, 2]}],
        aisles=[{"start": [3, 5], "end": [8, 5], "width": 2}],
    )
    assert Layout.model_validate_json(original.model_dump_json()) == original


@pytest.mark.parametrize(
    "fields",
    [
        {"obstacles": [{"id": "s", "rectangle": [0, 0, 2, 2]}]},
        {
            "obstacles": [
                {"id": "s", "rectangle": [3, 1, 2, 2]},
                {"id": "t", "rectangle": [4, 1, 2, 2]},
            ]
        },
        {"obstacles": [{"id": "s", "vertices": [[3, 3], [5, 5], [3, 5], [5, 3]]}]},
        {"zones": [{"vertices": [[2, 2], [3, 2], [3, 3]], "direction": [0, 0]}]},
    ],
)
def test_invalid_layout(fields):
    with pytest.raises(ValueError):
        layout(**fields)
