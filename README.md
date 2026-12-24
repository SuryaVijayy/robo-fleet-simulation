# RoboFleet Simulation

A local Industrial Engineering decision lab. Generate a warehouse, replay physical operations and test a fleet investment against replicated demand. The release study found an expensive trap. A fleet that finished every order in short screening completed only **23.2%** across five simulated eight-hour shifts. The [engineering report](docs/RELEASE.md) explains why.

![Overview showing baseline and alternative outcomes](docs/screens/overview.png)

## Start here

Use a private macOS or Linux workstation with Python 3.12, Node 22.23.1, npm, Git and make. From the root run `make setup verify`, then keep `make api` and `make ui` open in separate terminals. Visit [Overview](http://127.0.0.1:5173/). See the [runbook](docs/DEPLOYMENT.md) for installation, resource limits and browser checks.

[Operating cases and limitations](docs/RELEASE.md) · [Raw observations](benchmarks/release) · [Owner guide](docs/MASTERY.md) · [Practice answers](docs/ANSWERS.md) · [Decision log](docs/DECISIONS.md)

## Five-minute demonstration

| Minute | Action | Question to answer |
|---|---|---|
| 1 | Compare 10-minute screening with 8-hour shifts, keeping the four-robot alternative. | Does perfect pilot completion survive a shift? |
| 2 | Generate the default short warehouse, click Simulate and Play, inspect a robot. | Which robots actually move under load? |
| 3 | Return to Overview and choose the dock test. Read the change interval and download the JSON. | Would you buy another dock on this evidence? |
| 4 | Open Optimize and choose fleet sizing. Compare holdout results, costs and alternatives. Use displayed assumptions before editing a published problem. | What is the least costly tested option meeting the short target? |
| 5 | Download Report, open the recommended design in Physical and show the confirmation data from Overview. | What additional evidence would authorize a purchase? |

The demos use simulated operations and illustrative costs. Release scope ends at local validation. Ongoing work is limited to maintenance, owner learning and external feedback.

## System map

```mermaid
flowchart LR
  UI[React and Canvas] -->|JSON| API[FastAPI on loopback]
  API --> Modes[Grid and operations engines]
  API --> Physical[Physical engine]
  API --> Search[Optimizer]
  Search --> Lab[Experiment workers]
  API --> Lab
  Lab --> Physical
  Physical --> Audit[Independent interval audit]
  Audit --> Measures[Metrics and recorded traces]
  Measures --> UI
  Measures --> Search
```

## Phase 8 optimization and decision support

Open [Fleet optimization](http://127.0.0.1:5173/?mode=optimize) after starting both services. Explore the published cases or define your own requirements and compare feasible designs. See [engineering report, assumptions and CLI](docs/OPTIMIZATION.md) and [raw study records](benchmarks/phase8). Economic inputs are illustrative.

## Phase 7 experiment workspace

Open [Experiments](http://127.0.0.1:5173/?mode=experiments) after starting both services. Configure paired trials, monitor workers, compare results and download compact records. See the [runner guide](docs/EXPERIMENTS.md), [engineering report](docs/SCALABILITY.md) and [raw studies](benchmarks/scale7). The generator accepts 200 physical robots. The strongest results use only two dispatch slots.

## Phase 6 fleet intelligence

Use physical operations with finite drives to compare dispatch, routing, workstation leases, parking and charging. The [policy guide](docs/INTELLIGENCE.md) covers configuration and limitations. The [engineering report](docs/INTELLIGENCE_RESULTS.md) compares 430 runs against commit `96cbb6c`. Policies remain opt-in.

## Run locally

Use Python 3.12 and Node 22.23.1 with npm. The following commands assume a POSIX shell and start in the repository root. In the first terminal, install the backend and start FastAPI.

```sh
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock -e '.[test]'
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

## Operational capacity and congestion

The [physical simulator](http://127.0.0.1:5173/?mode=physical) includes optional scheduled access, designated waiting bays and idle clearance. See [configuration and metric definitions](docs/CAPACITY.md), [the 490-run capacity study](benchmarks/capacity/README.md) and [a staging example](benchmarks/capacity/example.json). The study compares the preserved Phase 5 engine with numerical safety changes and operational policies separately.

## Phase 5 kinematics

Open [Physical warehouse](http://127.0.0.1:5173/?mode=physical) and choose Simulate, then Play. Select a robot to inspect measured speed, acceleration, heading, braking and the timed segment. The demo mixes differential and omnidirectional units. Set every robot to Ideal for the original constant-speed coordination mode.

See the [motion architecture and equations](docs/KINEMATICS.md), [engineering report and measurements](benchmarks/kinematics/README.md) and [mixed-fleet example](benchmarks/kinematics/example.json). The safety bounds are for simulation only.

## Phase 4 physical warehouse

Open the [physical layout editor](http://127.0.0.1:5173/?mode=physical) to draw or import layouts, check robot clearance and replay meter-based motion. See the [geometry model and headless workflow](docs/PHYSICAL.md), [engineering decisions](docs/DECISIONS.md) and [grid comparison and sensitivity results](benchmarks/PHYSICAL.md).

The [coordination reliability report](benchmarks/coordination/README.md) contains the reconstructed blocking case, diagnostics, matched reruns and remaining scaling limits.

## Phase 3 stochastic operations

Open [Operations](http://127.0.0.1:5173/?mode=operations) for heterogeneous robots, seeded arrivals, charging, downtime and replicated experiments. Select a robot to edit its model, speed, payload, battery and reliability settings. Use Configure for demand and policies or Batch to compare replications. Physical size is stored as metadata only.

- [Architecture, equations, assumptions, metrics and CLI instructions](docs/OPERATIONS.md)
- [Engineering decisions](docs/DECISIONS.md)
- [Phase 3 benchmark and validation](benchmarks/OPERATIONS.md)
- [Raw observations](benchmarks/operations.csv) and [Monte Carlo summary](benchmarks/operations_summary.csv)

## Phase 2 fleet orchestration

[Scaling study for 16, 32, 64 and 100 robots](benchmarks/SCALING.md) · [Raw measurements](benchmarks/scale.csv)

Choose **Configure → Robots** for a generated fleet, or enter a custom roster in the JSON editor. Each robot needs a distinct open cell. The default floor has 304 open cells. For stress testing, the benchmark releases 100 jobs at once. The ordinary interactive generator staggers releases.

Open [fleet mode](http://127.0.0.1:5173/?mode=fleet) after starting both servers. The default preview uses four robots, 20 orders, FIFO and seed 42. Click Configure to change them. Generated orders arrive in groups of five every ten ticks. The explicit JSON editor accepts the inputs object from an exported experiment, including shelf cells, robot starts, order IDs, release ticks and both endpoints. The generated form uses the standard layout.

Select a robot from the roster or map. The dashed line shows the selected order's recorded future route. Solid trails show recent travel. P and D mark pickup and delivery. A yellow tag indicates a loaded robot. Playback speed and scrubbing only select recorded frames. Reset rewinds. Cancel during planning discards the response. The server can still finish its bounded computation. Final results & exports provides a full JSON experiment and separate run, robot and task CSVs.

See [benchmark findings](benchmarks/README.md), [individual runs](benchmarks/runs.csv) and the [algorithm design and complexity](PLAN.md).

### Run a headless experiment

From backend, use Python 3.11 or later. The fleet engine works without the web packages.

```python
import json
from pathlib import Path
from warehouse.fleet.workload import generate
from warehouse.fleet.engine import Engine
from warehouse.fleet.export import report, replay, save

inputs = json.loads(Path("../benchmarks/seed-42.json").read_text())
inputs["robots"] = inputs["robots"][:4]
from warehouse.fleet.model import Order, Start
inputs["robots"] = [Start(r["id"], tuple(r["cell"])) for r in inputs["robots"]]
inputs["orders"] = [Order(o["id"], tuple(o["pickup"]), tuple(o["delivery"]), o["release"])
                    for o in inputs["orders"]]
inputs["obstacles"] = list(map(tuple, inputs["obstacles"]))
engine = Engine(generate(**inputs))
result = report(engine.run())
print(result["metrics"])
save(result, Path("experiment"))
assert replay(json.loads(Path("experiment/experiment.json").read_text())) == result
```

For a simpler empty-floor run use `Engine(generate(size=4, count=20, policy="batch", seed=42))`. Iterate the engine or call step() for individual frames. POST /api/fleet/simulate accepts the same generated parameters or explicit JSON arrays. Supplied robots and orders override size and count. See /docs for the schema. For frontend export checks run `node --experimental-strip-types --test tests/export.test.mjs` from frontend with Node 22.12+.

### Interpreting fleet results

- Use 1–100 robots, bounded by available floor cells, 1–100 orders and 1–1,000 simulated intervals. The clock begins at zero. Arrival marks a robot completed for one snapshot before it becomes available for reassignment. A frame's action describes the preceding interval. Its state includes dispatch at the current tick. Pickup and drop-off take no additional ticks.
- FIFO selects the longest-idle eligible robot. Nearest uses shelf-aware distance to the oldest eligible pickup. Batch uses min-cost maximum matching on all released work. Only the current static pickup cost is optimized.
- Each tick begins with stationary holds. Prioritized space-time A* replaces them with validated reservations, then the engine verifies simultaneous moves. The horizon starts at 16 and can grow to 32. Each search allows 10,000 expansions for up to 16 robots and 300 above that. The run has two million. A safe partial route can be used at the search limit. Waits count toward utilization for assigned robots. Utilization is busy robot-ticks divided by all available robot-ticks.
- The detector tracks one immediate distance-reducing blocker per waiting robot. A cycle lasting three ticks or eight ticks without progress triggers up to three eight-tick recovery rounds. The last round tries a free adjacent yielding cell. This local heuristic can miss cycles or flag long detours. Frozen robots keep occupying their cells. Prioritized planning is incomplete and offers no global optimality guarantee.
- Inspect stop reason and unfinished orders together. A disconnected order can fail even when the run finishes. Stalled or limited runs preserve unfinished work. Undefined metrics are null. Throughput counts delivered orders per tick. P95 uses nearest rank. Time and distance use logical ticks and cell moves.

## Phase 1 single-robot experiment

Open [single-robot mode](http://127.0.0.1:5173/?mode=single).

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
