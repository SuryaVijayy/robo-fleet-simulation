# Phase 1 | Single-robot warehouse navigation

**Status — Approved and implemented locally.** See [README.md](README.md) for setup and the initial route preview.

## Engineering question

Given a fixed shelf layout and two cells, can one robot reach the goal, and how many cell moves does a shortest route require? A run should be reproducible from its input alone. The same scenario should yield the same path and expansion count. Elapsed computation time will vary.

The model treats the robot as occupying one cell. Each move takes one simulation tick. Turns have no penalty. Distance is measured in cell moves. The model makes no claim about physical travel time, turning clearance or throughput. Fleet coordination, assignment, congestion, charging and optimization are outside Phase 1.

## Proposed architecture

1. **Python domain model** validates a scenario and represents shelving as a set of blocked cells. The default grid is 20 × 20. Width and height are editable positive integers, provisionally capped at 100 each to bound work per request. Coordinates are zero-based (x, y) from the upper left. Increasing x goes right and increasing y goes down.
2. **Pathfinding** accepts the validated grid and endpoints and returns an ordered path or an unreachable result plus search statistics. It knows nothing about HTTP, animation or the robot clock.
3. **Simulation** calls the planner once, then produces a sequence of positions from tick zero through arrival. A Python caller can run it directly and inspect each tick without a browser, server or real-time delays.
4. **FastAPI** converts JSON to and from domain values. One stateless request returns the entire run. No server-side session, database, background worker or streaming connection is needed.
5. **React and TypeScript** own scenario editing, request status and playback controls. A small playback module advances through the returned ticks. A separate Canvas renderer draws the floor, shelves, route, endpoints and robot. Rendering has no authority over route selection or metrics.

### Proposed directory structure

```text
PLAN.md
README.md                         Local setup, model assumptions and example run
backend/
  pyproject.toml                  Python dependencies and pytest configuration
  warehouse/
    __init__.py
    model.py                      Scenario, coordinates, bounds and validation
    pathfinding.py                A* search, reconstruction and statistics
    simulation.py                 Run orchestration and discrete tick sequence
    api.py                        FastAPI endpoint and request/response schemas
  tests/
    test_pathfinding.py
    test_simulation.py
    test_api.py
frontend/
  package.json
  vite.config.ts                  Local /api proxy
  tsconfig.json
  index.html
  src/
    main.tsx
    App.tsx                       Scenario editor, controls, status and metrics
    api.ts                        Typed HTTP boundary
    playback.ts                   Playhead, pause, resume and reset
    WarehouseCanvas.tsx           Canvas lifecycle and cell selection
    draw.ts                       Drawing functions
    styles.css
```

Use Python's standard library for the core, FastAPI and Uvicorn for HTTP, pytest for tests and HTTPX for FastAPI test requests. Use React, TypeScript, Vite and their standard build tooling in the browser. Keep dependencies directed inward so importing the simulation never starts or imports the web app.

## Run contract

**POST /api/simulate** takes width, height, obstacles, start and goal. Coordinates are integer pairs. Example input for a forced detour follows.

```json
{
  "width": 5,
  "height": 3,
  "obstacles": [[2, 1]],
  "start": [0, 1],
  "goal": [4, 1]
}
```

The response contains status, path, path_length, expanded_nodes and computation_ms. Each path index is a simulation tick, so only one position array is transmitted. The example requires six moves and seven positions. Either open row permits a shortest detour.

| Outcome | HTTP | Meaning |
| --- | --- | --- |
| found | 200 | Path includes both endpoints. Length equals position count minus one. |
| found, already at goal | 200 | One position, zero moves, zero expansions. |
| unreachable | 200 | Empty path, null length, measured search statistics. Robot stays at start. |
| Invalid scenario | 422 | Explain invalid dimensions, malformed or out-of-bounds cells, or blocked endpoints. No search runs. |

Duplicate shelves collapse to one blocked cell. Return network failures separately from an unreachable result so a service outage cannot be mistaken for a layout problem.

## Algorithm and measurement decisions

- Generate legal neighbors in fixed order up, right, down, left. Exclude shelves and grid boundaries. No diagonals or wrapping.
- Use A* with priority f = g + h. The cost g counts moves from start. Manhattan distance h = |x − goal_x| + |y − goal_y| is a lower bound because a move can reduce the remaining coordinate difference by at most one. Shelves can only add distance. This also makes h consistent, so the goal is optimal when popped from the queue.
- Use a standard-library min-heap ordered by f, then smaller h, then insertion order. Keep the best known cost and predecessor per cell. Enqueue only strict improvements, skip stale entries and never expand a closed cell twice. Stop when the goal is popped and reconstruct via predecessors. An exhausted heap means unreachable.
- Count a cell as **expanded** only when its neighbors are examined. Include the start if examined. Exclude the goal, stale entries and duplicates. Count neither heap insertions nor animation frames.
- Use a monotonic high-resolution Python timer around search including path reconstruction. Return milliseconds before display rounding. Exclude validation, network, serialization and playback. Small runs can be noisy. Compare paths and expansions for reproducibility and avoid timing thresholds in tests.

## Interaction design

Open with a solvable 20 × 20 example featuring parallel shelf rows and cross aisles. Keep the grid prominent, with coordinate inputs, a shelf editing tool, controls, a legend and three labeled metrics alongside it. Use distinct shapes as well as color for the robot and endpoints. Provide text status and keyboard-accessible controls outside Canvas.

- **Edit** endpoints using coordinates or grid selection. Toggle shelves before starting. Prevent covering an endpoint. Reject a resize that would silently discard cells. Edits invalidate any previous route and metrics.
- **Start** submits a snapshot and disables repeated requests. On success, draw the route and interpolate between successive ticks using the animation frame clock. Use a proposed 250 ms per move for display only. Finish immediately for zero moves.
- **Pause** freezes the playhead, including partial movement. Start becomes Resume and continues without a new search. Lock edits while planning, running or paused.
- **Reset** cancels playback, ignores late responses, clears the route and statistics, and returns the robot to the configured start. Preserve the scenario for another run. On failure, show a useful message and allow correction or retry.

## Trade-offs to approve

| Choice | Benefit | Cost or limit |
| --- | --- | --- |
| A* with Manhattan distance | Directs exploration toward the goal and supports the requested expansion metric. | Breadth-first search is simpler on unit-cost grids and may be competitive on 400 cells. Use it as an independent test oracle. |
| Precompute in Python and replay in Canvas | Every run is inspectable without the UI. Pause and resume need no network calls. | Pause affects playback only. A changed layout requires a new run. Dynamic obstacles would require revisiting this design. |
| Uniform cell costs | Makes shortest distance precise and easy to test. | A shortest route can have more turns than another route of equal length. It need not minimize physical travel time. |
| Local development first | Vite proxies API calls to local FastAPI. Both parts can be tested without hosting infrastructure. | Sites uses a Workers runtime. A standard Uvicorn process needs a separate compatible host for a live Sites frontend. Decide hosting and allowed origins before publishing. |

## Implementation order after approval

1. Define domain types, validation and small hand-checkable fixtures. Write expected outcomes before search implementation.
2. Implement A* and validate distances against an independent breadth-first search in tests.
3. Add the headless simulation and verify tick order, repeatability and terminal states.
4. Expose the endpoint, test its response semantics and configure the Vite development proxy.
5. Build the editor, Canvas rendering, playback controls, metrics and error states.
6. Run pytest, TypeScript checks and the production build. Exercise controls in the browser and document how to repeat a run from Python and the UI.

## Acceptance criteria

- [ ] The default 20 × 20 layout loads with static shelves and one robot. Changing dimensions, shelves or endpoints changes the next run.
- [ ] Pytest verifies 38 moves from (0, 0) to (19, 19) on an empty grid, six moves for the detour above and zero for coincident endpoints.
- [ ] A full separating shelf wall produces unreachable. A blocked endpoint produces a validation error. Neither animates a fabricated route.
- [ ] Every successful path starts and ends correctly. All cells are in bounds and open. Each consecutive pair has Manhattan distance one.
- [ ] A* matches breadth-first search on a deterministic collection of small layouts, including disconnected cases. An adjacent goal requires one expansion. Repeated identical runs yield the same ordered path and expansion count.
- [ ] Python can produce the entire tick sequence without React or FastAPI running. API tests verify successful, unreachable and invalid responses.
- [ ] The UI shows move count, expanded nodes and computation time in milliseconds. Pause and resume preserve position. Reset works during a request, movement, pause and after arrival. A late response cannot restart a reset run.
- [ ] Backend tests, frontend type checking and production build pass. A browser walkthrough confirms shelf avoidance, arrival and repeatable playback.

**Approval checkpoint** — Review the model, metrics, playback semantics and local-first hosting proposal before any scaffolding, dependency installation, coding or deployment.
