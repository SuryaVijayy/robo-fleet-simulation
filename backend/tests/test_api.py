import asyncio

import httpx
import pytest

from warehouse.api import app

base = dict(width=5, height=3, start=[0, 1], goal=[4, 1], obstacles=[[2, 1], [2, 1]])


def post(layout):
    async def request():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post("/api/simulate", json=layout)
    return asyncio.run(request())


def test_detour():
    response = post(base)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "found"
    assert data["path_length"] == 6
    assert len(data["path"]) == 7
    assert [2, 1] not in data["path"]
    assert data["expanded_nodes"] > 0 and data["computation_ms"] >= 0


def test_wall_is_valid_but_unreachable():
    response = post({**base, "obstacles": [[2, y] for y in range(3)]})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "unreachable"
    assert data["path_length"] is None and data["path"] == []
    assert data["expanded_nodes"] == 6


@pytest.mark.parametrize("edit", [
    dict(width=0), dict(height=101), dict(goal=[2, 1]), dict(start=[5, 0]),
    dict(goal=[1.5, 2]), dict(obstacles=[[False, 1]]), dict(goal=[1]),
])
def test_bad_input(edit):
    assert post({**base, **edit}).status_code == 422
