# RoboFleet Simulation

An Industrial Engineering project for studying robot navigation in a warehouse. Phase 1 asks how many moves a single robot needs to reach a destination with fixed shelving. A Python simulation computes the route. React and HTML Canvas replay it.

## Run locally

Use Python 3.11+ and Node 22.12+ with npm. The following commands assume a POSIX shell and start in the repository root. In the first terminal, install the backend and start FastAPI.

```sh
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest -q
python -m uvicorn warehouse.api:app --port 8000
```

Substitute your Python executable for python3.12 if needed. In a second terminal, start Vite.

```sh
cd frontend
npm ci
npm run build
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [RoboFleet](http://127.0.0.1:5173/) or [FastAPI's interactive API](http://127.0.0.1:8000/docs). Vite proxies /api to FastAPI on port 8000. A hosted frontend would need a corresponding proxy to a running Python backend. The static build alone cannot compute routes.

## Try an experiment

The default 20 × 20 floor has 96 shelf cells. From (1, 17) to (18, 2), the robot must move at least 17 columns and 15 rows. The preview achieves this lower bound of **32 moves** and expands **64 nodes**. Several shortest paths exist.

1. Press Start. The solid blue line shows progress along the dashed route. Pause and resume, or use Reset to return to the start and clear the metrics.
2. Select Shelves and click a cell on the route. Press Start again. A changed route can have the same length if a different shortest path remains open.
3. To force a detour, clear the shelves, set start to (0, 1) and goal to (4, 1), then set width to 5 and height to 3. Place a shelf at (2, 1). Expect six moves.
4. Add shelves at (2, 0) and (2, 2). The wall now separates the endpoints. Expect an unreachable result with six expanded nodes and no path length.

Coordinates are zero-based from the upper left. Each dimension supports 1–100 cells. Move endpoints and clear any outlying shelves before shrinking the floor. Edits clear the previous result. Reloading restores the default scenario. Start after an edit requests a new run. Start on the initial preview reuses the computed route.

## Reproduce the detour without a server

Run this from backend with the virtual environment active. The model, planner and simulation use only the Python standard library.

```python
from warehouse.model import Scenario
from warehouse.simulation import simulate

layout = Scenario(5, 3, (0, 1), (4, 1), frozenset({(2, 1)}))
run = simulate(layout)
assert run.path_length == 6
for tick, cell in enumerate(run.path):
    print(tick, cell)
```

The equivalent POST to /api/simulate accepts JSON with width, height, start, goal and obstacles. See [PLAN.md](PLAN.md) for the contract and original design.

## Interpreting results

- A* uses unit-cost moves up, right, down and left. The Manhattan estimate is a lower bound because each move reduces the remaining coordinate distance by at most one. Ties prefer smaller estimated distance remaining, then earlier insertion.
- Path length counts moves. Seven positions represent six moves. An unreachable goal has an empty path and null length. A blocked endpoint is invalid input (HTTP 422).
- Expanded nodes count cells whose neighbors were examined, excluding the goal and stale heap entries. The tests independently compare A* with breadth-first search on all 128 fixed-corner layouts of a 3 × 3 grid.
- Computation time includes Python search and route reconstruction. It excludes HTTP, validation and animation. Timings fluctuate, especially on small grids. Compare repeated trials under consistent conditions.
- At 1× the display takes 250 ms per move. This is an animation setting. The model does not represent physical travel time, turn costs, clearance, charging or interactions between robots.
