import json
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[2] / "benchmarks" / "release"


@pytest.mark.parametrize(
    "name,n,arms", [("pilot", 4, 8), ("shift", 5, 4), ("dock_probe", 4, 2)]
)
def test_release_evidence(name, n, arms):
    data = json.loads((DATA / f"{name}.json").read_text())
    assert len(data["groups"]) == arms
    assert len({(r["seed"], r["case"]) for r in data["runs"]}) == n * arms
    for group in data["groups"]:
        assert group["completed"] == n and not group["failed"]
        if group["case"] != "regional":
            assert group["same_orders"]
    for row in data["runs"]:
        m = row["metrics"]
        warm, end, final = row["series"][0], *row["series"][-2:]
        assert end["t"] - warm["t"] == (600 if name == "pilot" else 28800)
        assert end["released"] == final["released"]
        assert end["backlog"] - warm["backlog"] == m["arrivals"] - m["departures"]
        assert m["collisions"] == 0
        assert 0 <= m["on_time"] <= m["completion"] <= 1
        assert m["peak_loaded"] <= row["config"]["active"]
