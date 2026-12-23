import asyncio

import httpx

from warehouse.api import app

from .test_layout import layout


def test_physical_endpoints_and_clearance_failure():
    async def call():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            body = layout(ticks=2).model_dump(mode="json")
            resp = await client.post("/api/physical/validate?robot=0", json=body)
            assert resp.status_code == 200 and resp.json()["layout"] == body
            assert resp.json()["clearance"]["robot"] == "A"
            resp = await client.post("/api/physical/simulate", json=body)
            assert resp.status_code == 200 and len(resp.json()["frames"]) == 2
            assert "ticks" in resp.json()["csv"]
            resp = await client.post(
                "/api/physical/batch",
                json={"scenarios": {"first": body}, "seeds": [1, 2]},
            )
            assert resp.status_code == 200 and len(resp.json()["runs"]) == 2
            body["chargers"] = [{"cells": [[0.05, 0.05]]}]
            resp = await client.post("/api/physical/validate", json=body)
            assert resp.status_code == 422

    asyncio.run(call())
