The following describes the all-ideal control. See [Phase 5 architecture](KINEMATICS.md) for finite motion, timed reservations and recovery.

# Phase 4 | Physical navigation model

Open the [physical warehouse editor](http://127.0.0.1:5173/?mode=physical) with the local frontend and API running. Use Rectangle or Polygon to create obstacles. Select an obstacle to move, resize a rectangle or delete it. Use the Aisle tool from entrance to exit and configure the width in meters. The two long sides are physical barriers and both ends are open. Workstation and Charger place single-server berths. Use JSON for exact polygon vertices, temporary closures, access zones, grouped station capacities and order endpoints. A layout import is validated before it replaces the current design.

Select Validate to see sampled forbidden centers for the selected robot's starting heading. This overlay approximates placement feasibility at that orientation. The simulator checks the actual footprint and sweep on every accepted movement. Amber indicates a blocked robot. Dashed lines indicate the planned route, which may be revised before another leg starts. Pan and zoom alter the viewport only.

## Coordinates and geometric contracts

The origin is the upper left. Warehouse width is the span on x and length is the span on y. Both are in meters. Headings use radians, zero along +x, increasing toward +y (clockwise on the screen). Points in the input are floating-point world coordinates. The runtime trace retains legacy field names such as cell and end to share the reporting contract. Canvas maps meters to pixels with one uniform scale and a translation.

A circle has radius half the larger configured body dimension. The padded circle adds the robot's safety clearance, then uses a circumscribed 48-sided approximation. A rectangle rotates its half-length and half-width about its center. Padding adds clearance to each half-extent, so padded corners are conservative. Clearance is per robot. Two moving robots must keep both padded envelopes disjoint. Touching is treated as a conflict. Each straight segment translates a constant orientation polygon. The convex hull of its endpoint polygons is the exact swept volume for that polygon under straight translation. Rectangular turns use a circumscribed disk around the diagonal of the padded rectangle. This covers every orientation during an instantaneous turn. It may reject a turn whose actual angular sector would clear.

For a fixed orientation θ, the center is forbidden by obstacle O when it lies in the Minkowski sum O ⊕ (−Fθ), where Fθ is the clearance-expanded footprint centered at the origin. Boundary insets are the equivalent containment condition. Instead of constructing a separate expanded polygon union for every orientation, the implementation evaluates the equivalent polygon intersection predicate for placement and for swept paths. It indexes static structures with an STRtree and caches segment feasibility and plans by footprint, coordinates and heading. A circumscribed turn disk approximates the union over orientations. Neither an occupancy pixel nor the sampled editor overlay establishes route safety.

One-way regions reject motion with a negative dot product against the configured direction whenever a swept envelope touches the zone. Motion perpendicular to that vector is permitted. Restricted regions can name allowed models. Time windows forbid new swept segments overlapping a closure. The reservation may hold a robot outside an affected region until it reopens. A robot already inside a closure is conservatively held if its outbound sweep still intersects the region. Stronger rules such as emergency evacuation are outside this model. Structural validation rejects invalid polygons and overlapping solids but permits structures that share an edge. A berth needs a statically reachable route from at least one fleet start at the selected planning resolution.

## Routing and orchestration

The planner interface exposes both the original grid A* adapter and physical planning. The physical planner tries a direct visibility query, then bounded shortcuts through aisle portals and waypoints outside obstacle corners. Its fallback searches sampled centers with eight neighbors, keeps incoming headings in the state and tests visibility from expanded states to the exact goal. Costs and heuristics use Euclidean distance. Shortcuts require both the new sweep and subsequent turn to clear. Planner queries may finish with no route or exhaust their expansion budget. Sampling, turn envelopes and early visibility exits permit shorter or feasible routes to be missed.

The Phase 3 coordinator still owns order release, priority, dispatch, queues and repairs. Operations uses integer decision and service boundaries. A physical edge moves at constant sampled speed and ends at a fractional time. Each one-second interval advances actual position along the trajectory; energy debits use the elapsed moving fraction, including interrupted traversals. Dispatch and every move check the route energy plus a return-to-charger estimate using worst-case profile speed. This is a static feasibility check. Queues, temporal closures and routing bounds may still prevent charging progress. Idle reserve, loading, queue policies and failure draws reuse Phase 3 logic.

An accepted trajectory reserves its swept polygon against all stationary bodies and active sweeps. Active sweeps extend through the remaining movement interval and shrink at the next clock boundary. A robot's arrived body stays reserved. Keeping the remaining sweep intact across the overlap of reservations means a robot can stop anywhere on the edge when a failure occurs. Intersecting swept routes are serialized even when finer time separation could be safe. Turns contribute their disk to the reservation at departure. Failures cancel the future sweep and hold the actual stopped pose before other robots plan. The controller retries blocked motion each tick, tries nearby detours after three blocked ticks, tracks persistent dependency cycles and logs stalled work. A route shown in the editor is provisional beyond the committed segment. Local rerouting can leave gridlock unresolved.

Speed variation is seeded by robot ID. Arrival, priority, service, failure and repair streams retain Phase 3 semantics. Use explicit pickup and delivery pools for matched comparisons across heterogeneous fleets. With empty pools, suitable sample points are derived from the layout and fleet footprint mix, so changing that mix can change realized order coordinates. A fixed configuration, seed, model version and library environment reproduce the logical trace; wall time varies.

## Complexity and scope

For V sampled positions and H possible approach headings, the fallback search has up to O(VH) states and bounded degree. A conventional heap bound is O(VH log(VH)) plus segment geometry tests, with an interactive limit of 400 expansions per query. The initial visibility stage examines at most 16 candidate waypoints and at most quadratic candidate connections. Polygon tests first query the static index. Dynamic checks use cached bounding boxes before testing intersection against up to R active or stationary robot envelopes per proposal. Dense traffic, repeated blocked attempts and high-resolution graph searches can dominate cost. Replay storage grows with time, fleet size and recorded waypoint data.

Acceleration, braking, turning time, rolling resistance, slip and nonholonomic constraints are deferred. The local engine and benchmarks need no server. Shapely is the added geometry dependency and its native GEOS kernels handle polygon validity, robust predicates and spatial indexing. The browser runs entirely against the local API during development.

## Coordination reliability follow-up

The [coordination report](../benchmarks/coordination/README.md) documents the post-Phase-4 dependency graph, yielding, retained routes and opt-in diagnostics. It contains matched results for the original physical benchmark and longer stochastic runs.

## Run and reproduce

Install updated backend dependencies with `python -m pip install -e '.[test]'` from backend. The [sample physical layout](../benchmarks/physical_example.json) loads in the editor and from the CLI. From backend with the virtual environment active:

```sh
python -m warehouse.physical ../benchmarks/physical_example.json results/physical
python -m warehouse.physical ../benchmarks/physical_batch.json results/physical-batch --batch
python physical_benchmark.py
```

POST /api/physical/validate supports a zero-based robot query index for clearance samples. POST /api/physical/simulate returns frames, events, metrics and CSVs. POST /api/physical/batch accepts named scenarios and a seed list. The browser editor exports a single layout or run. Monte Carlo comparison is available through the API and CLI. See the [verified benchmark](../benchmarks/PHYSICAL.md).
