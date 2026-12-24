# Phase 9 | Verified local decision support and owner handoff

Reference 7fb0a42. Keep existing modes, original results, braking, collision checks and independent audit. No hosted compute or new operating services. Local research release only.

1. 9.1 Add opt-in shared-zone admission around actual finite trajectories, reject blocked exits, age waiting requests and bound occupancy permissions. Test crossing, opposing, failure and egress against archived control.
2. 9.2 Screen short stochastic cases before shifts. Budget at most 60 pilots and 24 full shifts, four processes, 300 wall seconds per run. Preserve failures and backlog. Use independent seeds and matched archived workloads.
3. 9.3 Separate capital and operating components, observed input provenance, break-even thresholds, sensitivity and previously untouched confirmation seeds for frozen Phase 8 recommendations.
4. 9.4 Connect the workflow with shared navigation, a measured executive view, accessible controls, comparison and exports.
5. 9.5 Audit dependencies and boundaries, restrict workloads, validate errors, interruption and recovery, add reproducible local setup, browser checks and CI.
6. 9.6 Publish three reproducible business cases with raw results, diagrams, screenshots, uncertainties and a timed demo.
7. 9.7 Teach the actual implementation in an owner guide with evidence-led debugging and tiered interview questions, with answers separately.
8. 9.8 Verify the full suite, repeat studies, check browser journeys and evidence, publish limitations, push commits and tag v1.0.0 after verification. Freeze major feature development.

## Phase 9 disposition

9.1–9.8 delivered for the local v1.0.0 release. Major feature development is frozen. The operational study did **not** establish sustainable shift capacity. See [release results](docs/RELEASE.md), [runbook](docs/DEPLOYMENT.md) and [owner curriculum](docs/MASTERY.md). Historical plans and acceptance checklists below preserve their original context.

# Phase 8 | Automated optimization and decision support

Implemented and evaluated. See the [engineering report](docs/OPTIMIZATION.md), including the limits of paired-row traffic and validation under uncertainty.

Preserve 4f96006 as the Phase 7 control. Continue using physical timed reservations, footprint and braking checks and independent audits. No default policy changes.

1. Measure apron egress, corridor stalls and actual parallel work. Compare controlled dispatch limits, placement and capacity. Test bounded regional admission on distributed work.
2. Define discrete domains, objective directions, mandatory constraints and validation over the lab design.
3. Derive hypothetical hourly component costs, period and delivery costs with unit tests.
4. Reuse the isolated runner for budgeted enumeration, random sampling and adaptive search. Validate cache identity, cancellation, resume and replay.
5. Filter undefined outcomes and violations before computing the evaluated Pareto frontier.
6. Reserve independent seeds for demand, fault, charger and speed stress. Report uncertainty and violations.
7. Rank and explain eligible designs and alternatives including explicit no-solution outcomes.
8. Expose searches, charts, economics and physical replay through a local workspace.
9. Publish matched sizing, dispatch, layout, charging and robust cases and compare search methods.
10. Run regression, API, frontend and safety checks. Publish reproducible results, assumptions and limits.

Keep search sequential at decision boundaries and parallel within replications. Retain failed trials. Verify each stage and commit independently.

# Phase 7 | Large-scale simulation and operational scalability

Implemented and evaluated. See the [engineering report](docs/SCALABILITY.md) and [experiment guide](docs/EXPERIMENTS.md). The original dense case remains operationally constrained.

Preserve 5fd4d53 and historical data. Keep physical motion, braking, geometric admission and independent audit intact. Existing physical replay and other modes remain defaults.

1. Reproduce 64/100 dense cases before intervention. Inspect blocking edges, connectivity proxies, idle occupancy, queues, recovery and lease churn. Compare matched counterfactuals. A failed bounded search is inconclusive.
2. Generate validated layouts, separate total and working populations and control distances, service capacity and streams. Check actual starting envelopes before admitting 200 units.
3. Choose a bounded coordination intervention from observed contention. Test active limits, progress, failure behavior and audit alongside unchanged policies.
4. Build a process-isolated runner with deterministic factorial expansion, paired arms, bounded workers, atomic checkpoints, failures, cancellation and resume.
5. Profile the physical pipeline on archived and current implementations. Accept behavior-preserving optimizations only after equivalence checks.
6. Separate recording from execution and auditing. Compare full, sampled, event and metrics modes. Track version, seed, configuration, time, memory and bytes.
7. Run multi-seed operational and computational scaling families. Preserve unsuccessful trials and report paired uncertainty, completion and censoring.
8. Connect a local experiment workspace to the runner with progress, charts and exports.
9. Validate isolation, interruption, recording equality, safety and earlier modes. Run backend tests, frontend build and browser workflow.
10. Publish commands, raw data, findings, limitations and Phase 8 priorities. Commit stages independently and verify GitHub.

# Phase 6 | Advanced fleet intelligence

Control 96cbb6c. [Decisions, trade-offs, risks and validation gates](docs/INTELLIGENCE.md). Implement and test separately in dependency order.

1. 6.1 Access leases over resource pools, independent of physical reservations.
2. 6.2 Parking and activation over access and checked connectors.
3. 6.3 Route scoring over lattice, traffic and station state.
4. 6.4 Assignment over scoring, energy and existing flow solver.
5. 6.5 Charging over resource grants and task ownership.
6. 6.6 Coordination over leases and priority ordering.
7. 6.7 Objective configuration over policy estimates.
8. 6.8 UI and diagnostic exports over physical results.
9. 6.9 Matched independent experiments over archived and current engines.
10. 6.10 Release validation and [engineering report](docs/INTELLIGENCE_RESULTS.md). All ten stages implemented. Keep experimental policies opt-in.

# Operational capacity and congestion validation before Phase 6

**C1–C4 validated.** See the [490-run report](benchmarks/capacity/README.md) and [operational guide](docs/CAPACITY.md). A supplementary safety gate rejected floating-point contact found by longer runs. Sparse 100-robot regressions and zero-delivery dense runs remain unresolved. No Phase 6 changes.

Preserve b6d7a17 as the historical control. No changes to drive physics, stopping bounds or collision tolerances. Retain the legacy access policy by default. Validate and commit each gate independently.

1. **C1 — Diagnosis and measurement.** Reproduce the original 0.85 m and 2.4 m aisles. Measure arrivals, actual service, capacity utilization, station access and mutually exclusive delay categories. Define warm-up, observation and censored drain statistics. Check job conservation and boundary conventions on hand-computed traces.
2. **C2 — Resource access.** Add deterministic admission before travel, explicit staging and idle clearance. Preserve exact order coordinates, shared station capacities, energy reserves and all trajectory checks. Verify zero-service endpoints, contention, leases, faults and legitimate waits. Compare admission alone, parking alone and combined controls.
3. **C3 — Compute.** Profile planner, geometry, budget, reservations, audit and trace costs. Optimize repeated pure work only after measuring it. Compare traces and safety results to the archived control.
4. **C4 — Experiments and report.** Compare identical order streams across revisions. Sweep offered load below and above the observed throughput plateau with independent seeds, a warm-up and an arrival-free drain. Report paired effects, intervals, censoring and queue histories. Vary capacity and placement separately. Test 6, 16, 32, 64 and 100 finite robots under two densities. Publish reproducible curves and raw measurements. Short scale trials describe computational feasibility only.

Initial control reproduced the wide-aisle regression. Both layouts have shared endpoints but no service pools or handling time. Loaded R0 yielded at 12 s and returning R1 entered a cycle at 20 s. A profile of the wide case attributed 0.162 of 0.248 s inclusive time to sweep envelopes. Do not infer general capacity from one trace.

---

# Phase 5 | Robot kinematics and trajectory planning

**Implemented and validated through 5.7.** See the [motion architecture](docs/KINEMATICS.md) and [63-run report](benchmarks/kinematics/README.md). Wide-aisle contention, backlog and finite-search limitations remain open.

Preserve 10c701941dda3517721207d544ab8746b3e74b14 as the coordination control and 24478ce as the physical control. Keep the existing all-ideal execution path and layout imports. Use explicit profile selection to opt into finite dynamics. No external solver or rendering physics. Validate and commit in this order.

1. **5.1 Motion** — SI state and limits, payload derating, independent translation and yaw for omni, signed longitudinal differential travel and zero-radius pivots. Reject unsupported positive steering radii. Verify validation, projection and braking.
2. **5.2 Timing** — Piecewise analytical rest-to-rest profiles, coalesce compatible legs, stop at direction changes, evaluate at fractional times and generate emergency stops. Test distances, limits, turns, continuity and convergence.
3. **5.3 Planning** — Reuse cached geometry and extend with bounded heading-state search and time or Wh scoring. Test reverse, posture-sensitive passage, start and goal yaw and turning clearance. Geometric reachability alone is insufficient.
4. **5.4 Safety** — Index future sweeps, refine overlapping pairs in time using conservative interval bounds including stopping distances, hold endpoints, retain whole-sweep fallback. Invalidate dependent reservations on interruption. Test crossings, following, exceptions, failure and braking between samples.
5. **5.5 Operations** — Connect to dispatch, charging, seeded variability, fractional disruptions, energy estimates and the existing wait graph, bounded recovery and leases. Test deterministic replay, actual stop occupancy, feasible escapes, demand, resources and previous modes.
6. **5.6 Replay** — Edit models and limits in the physical editor, render server samples, timing, executed history and stop envelopes. Test frontend and build.
7. **5.7 Evidence** — Compare the two historical revisions with matched scenarios and longer independent replications. Publish inputs, driver, operational, safety and compute metrics, model equations, risks, regressions and next steps. Re-run all suites before release.

Risks include conservative false blocks, missed paths at finite search budgets, larger traces, delayed service at decision boundaries and uncalibrated power coefficients. Require collision-free validation fixtures, deterministic non-timing results and explicit undefined statistics for empty samples. Neither optimal routing, universal recovery nor certified robot safety is assumed.

---

# Phase 4 coordination reliability

The pre-Phase-5 control milestone adds [progress-based recovery, reservation diagnostics and matched benchmarking](benchmarks/coordination/README.md). The physical motion model remains holonomic.

# Phase 4 | Physical geometry and continuous-space navigation

**Implemented.** See [physical architecture](docs/PHYSICAL.md) and [benchmark and validation results](benchmarks/PHYSICAL.md).

Baseline 62d67ae passes all 62 backend tests. Phase 3 measures integer cells, reserves endpoints and uses tick-quantized travel. Phase 4 adds a separate physical layout, planner, geometric reservation table and operations engine adapter. Retain the earlier API routes and screens and reuse policy, demand, reliability, resource and reporting logic. Use meters, radians and seconds with the renderer applying a separate viewport transform.

1. Validate versioned physical JSON, simple polygons, station berths, aisle widths and directional and access rules.
2. Implement circle and oriented rectangle collision queries and swept clearance. Use a single geometry dependency for polygon predicates. Reject touching safety envelopes and audit committed motion.
3. Implement direct visibility and sampled any-angle A* with Euclidean costs, bounded expansions and collision-checked shortcuts. Cache static paths and geometry by footprint. Expose the existing grid planner through the comparison interface. Report resolution-dependent failures without claiming global optimality.
4. Plug physical motion into the stochastic clock, including continuous advancement at tick boundaries, true travel duration, fractional energy debit, active trajectory reservations, stops at failure positions, and safe retry or rerouting. Continue to report deadlocks and outstanding work.
5. Add a separate physical layout editor with validation, JSON round trips, physical scale, view navigation and replay. Keep configuration and rendering in separate modules.
6. Run targeted and prior regression tests. Benchmark matched grid and physical workloads plus narrow and wide aisles and resolution controls. Document algorithms, design alternatives, timing and memory methodology, and verified limitations.

For conservative coordination hold the swept envelope over the overlap of motion intervals and reserve the destination afterward. Include enough protection for a robot that can stop anywhere on its committed edge. Rotation has no simulated duration. Check the entire rotation envelope before translating. This can prevent feasible turns or traffic combinations.

---

# Phase 3 | Stochastic operational modeling

**Implemented.** See [operational model](docs/OPERATIONS.md), [decision log](docs/DECISIONS.md) and [validation results](benchmarks/OPERATIONS.md). Browser QA remains unverified.

## Engineering plan

Baseline e68862d has a deterministic tick engine with simultaneous one-cell actions, one task per robot, fixed order waves, no resource dwell and a precomputed browser trace. Phase 2 space-time A* pads tentative routes with stationary holds and rebuilds them every tick. Discarding those holds during a multi-tick move would let another robot claim its destination. The phase 2 metrics assume a single action per tick and no downtime. Its policy inputs omit payload, service and energy. The prior 16-robot validation cap was removed in the scaling study. Verify actual throughput and memory again for the new model.

Keep both earlier modes and HTTP contracts. Add warehouse/operations modules for validated experiment inputs, demand, routing and reservations, resource and energy management, reliability, execution, statistics and batch reporting. Reuse the existing matching solver and frontend floor renderer. A single Python coordinator owns state. Physics and random draws are independent of the browser. Use explicit units, stable ID ordering, per-purpose random streams and an immutable snapshot of each recorded tick. Separate wall time from comparable results.

## Implementation and validation gates

1. Define heterogeneous robot profiles and scenario validation. Generate seeded piecewise Poisson orders and service durations or accept explicit orders. Check statistical sanity, stream independence and input bounds.
2. Model directed aisles, temporary closures and duration-aware edge reservations. Reserve both endpoints until completion. Test opposing and intersecting moves, closures, cancellation and variable speeds.
3. Add charging berths, service queues, energy feasibility and failure and repair clocks. Verify charging arithmetic, resource capacity, energy reserves and repair distributions.
4. Integrate deterministic dispatch, motion, service, failure recovery and event logs. Test busy resources, stranded-load prevention, failed robots holding floor space, pre-pickup release and loaded retention. Disallow unsafe steps. Bound all runs.
5. Compute operational metrics and serial Monte Carlo comparisons with JSON and CSV export. Verify hand-calculated examples, sample statistics, fixed workloads and API regression.
6. Add an operations view and batch controls while preserving existing design and navigation. Validate builds, representative requests and replay.
7. Benchmark 16, 32, 64 and 100 robots on matched scenarios, independently check collisions, document assumptions, limitations, decisions and reproducibility. Run all regressions.

## Decisions and risks

Use one-second ticks and one-meter cells as defaults. Quantize travel and service upward. Dimensions are metadata only. Use conservative holds, queue ownership, bounded replanning and explicit blocked outcomes. Never present discrete safety as geometric safety or optimality. Admission requires a feasible directed route through pickup, delivery and a charger with sufficient energy. Retain a reserve at each transition. Expose incomplete work, stalls and resource starvation. Use a fixed observation window for matched comparisons. Report uncertainty across independent seeds, including sample size and undefined observations. Parameters are illustrative until calibrated.

---

# Phase 2 | Multi-robot fleet orchestration

**Approved and implemented.** See the [run guide](README.md) and [validation results](benchmarks/README.md). The original design and Phase 1 plan are retained below.

## Decision to review

Use a centralized Python simulator with one integer clock. Assign released pickup and delivery orders to idle robots, plan safe movements against shared reservations, then commit every robot's next action simultaneously. Compare policies on identical workloads. A run can end with unfinished work and must explain why.

The first experiment asks whether reducing empty travel to pickup improves throughput or instead creates queues at shared aisles. Compare all three policies across the same fleet sizes, layouts, realized orders, seeds and time limits. Report unfinished orders alongside latency to avoid favoring policies that complete only easy jobs.

## Repository baseline

Inspected main at fb2ed92. All 18 existing pytest cases passed before planning.

- In backend/warehouse, model.py binds one start and goal to a grid. pathfinding.py closes cells by position and returns one spatial route. simulation.py times that search. api.py exposes POST /api/simulate. None represents concurrent occupancy.
- In frontend/src, App.tsx owns one layout, run and playhead. playback.ts interpolates between indexed positions. WarehouseCanvas.tsx and draw.ts render one robot. Keep this mode, its default preview, controls, metrics and API contract intact.
- Retain Python, FastAPI, pytest, React, TypeScript, Vite and Canvas. Add no required dependency or persistent service. Keep the Phase 1 search as a regression reference. Share only tested grid bounds and static neighbor helpers where useful.

## Proposed boundaries

| Proposed location | Responsibility |
| --- | --- |
| backend/warehouse/fleet/model.py | Immutable scenario, stable robot and order IDs, task stages, runtime state and events |
| fleet/workload.py | Validate explicit orders or generate a repeatable workload with a run-local seeded generator |
| fleet/allocation.py | Common strategy interface, queue ordering, static distance cache and feasible pairs |
| fleet/matching.py | Minimum-cost matching on a bipartite graph, independent of grid and clock |
| fleet/reservations.py | Vertex and edge ownership, tentative holds, replacement and conflict checks |
| fleet/routing.py | Space-time A* for one active waypoint against a reservation snapshot |
| fleet/recovery.py | Track blockers and stalls, choose bounded retry and yielding actions |
| fleet/engine.py | Own the clock, release work, apply assignments, validate joint moves and emit immutable tick records |
| fleet/metrics.py and fleet/export.py | Derive cumulative metrics from events and serialize experiments for headless and browser use |
| backend/warehouse/api.py and fleet_api.py | Register a separate fleet router, validate HTTP input and serialize results |
| frontend/src/fleet/ | Fleet configuration, typed API client, replay, Canvas layers, roster and metric panel |
| backend/tests/fleet/ | Policy fixtures, independent trace checks, headless scenarios, API and export tests |

The engine depends on policies and records. Policies return proposals without moving robots. HTTP and Canvas are consumers. A Python caller can step one tick, iterate a run, or collect a complete experiment without importing FastAPI or starting a browser.

## Clock, workload and state

- Use Phase 1 coordinates, static shelving and four orthogonal directions. Each robot occupies one cell, carries one order and spends one tick per move or wait. Pickup and delivery are instantaneous at the waypoint. Acceleration, turning, charging, battery limits and physical clearance remain out of scope.
- Accept explicit unique robot IDs and distinct open starts, or a fleet size with deterministic placement from sorted open cells using a dedicated seeded random stream. Reject overcapacity, duplicate IDs, malformed cells, blocked endpoints and negative release ticks. Permit shared workstations across orders.
- An order has a unique ID, release tick, pickup and delivery. Use a central queue ordered by release tick then ID. Track queued, assigned, picked up, delivered and failed outcomes. Preserve unfinished stage and reason on termination. Never silently discard a job or transfer a carried load.
- For generated experiments, use independent random streams for orders and placement so changing fleet size does not change the orders. Save the realized workload and starting positions. Use stable IDs, sorted iteration and fixed action order for ties. Record the seed and versions. Exclude wall-clock timings from deterministic comparisons.

### One tick from t to t + 1

1. At t, retire the previous tick's completed state to idle. Release eligible orders, reject statically impossible work, then allocate once from the same snapshot. Emit assigned events. A robot already at pickup collects immediately. If already at both endpoints, complete once at t and defer reassignment until the next tick.
2. Target pickup until collection and delivery afterward. Plan in deterministic priority order. A waiting robot retains its assignment. Idle and completed robots remain physical occupants.
3. Validate every proposed transition together before mutating state. Apply one action per robot simultaneously. Record moving for a changed cell, waiting for a held active order, and idle for unassigned stationary time. Recovery moves carry an explicit reason. Assignment is visible as a dispatch event even if movement follows immediately.
4. At t + 1 process arrivals, pickup before delivery, mark completed for the arrival snapshot, update counters and emit events. Record interval actions separately from the arrival state so the last move counts. Stop when all tasks are terminal, a safety or work limit is reached, or recovery is exhausted. With only future releases, advance time without declaring deadlock.

## Routing and reservation contract

Use prioritized space-time A* with a rolling horizon. Search states are (x, y, absolute tick). Successors are up, right, down, left and wait, each costing one. Manhattan distance to the current waypoint remains a lower bound. Order by estimated total cost, remaining distance and insertion order. Reaching the same cell later can be essential, so close time-stamped states only.

- Reserve each occupied (cell, t) and each directed (from, to, t) for the interval ending at t + 1. A move requires an open destination free at t + 1 and no opposite traversal in that interval. Following a robot into a vacated cell is allowed. Waiting reserves the same cell again. A moving robot cannot enter a parked robot's cell.
- Begin each planning round with safe stationary holds for every robot through the horizon. Replace only the current robot's future holds, atomically, after validating its candidate. Pad short paths with waits through the horizon. Keep holds on failure. Commit only the first joint step, then rebuild from actual positions. This conservative approach can miss coordinated moves but prevents a later planning failure from invalidating earlier moves.
- Start with a 16-tick horizon. If the waypoint is farther away, choose a safe horizon frontier by smallest remaining static grid distance, then stable search order. A shorter path must permit a safe hold. If no safe candidate is found within budget, retain the wait and report the reason. A horizon cutoff does not prove infeasibility.
- Default priority favors longer blocked time, then older assignment and robot ID. Use static connected components to identify disconnected legs. An unreachable pickup from every robot or disconnected delivery fails explicitly. Continue independent feasible orders. If joint validation ever fails, commit no conflicting move and return a diagnostic trace.

### Deadlock handling and termination

Track owners of rejected moves. A cycle of robots blocked by one another for three consecutive ticks is a deadlock signal. Also flag a stall after eight active ticks without pickup, delivery or improvement in the best static distance to an active waypoint. Track this per blocked group so movement elsewhere cannot hide starvation. Distinguish suspected stalls from observed cycles and log one event per episode.

Try at most three deterministic recovery rounds per episode. Rotate priority within the group, then try a wider 32-tick horizon, then route a selected blocker, including an idle one, to a reachable free side cell off the contested route. Apply the same reservation checks throughout. Give each round at most eight ticks to restore progress. If exhausted, safely hold the group and allow independent work to finish. End as stalled once no independent work remains. Return involved IDs, failed attempts and unfinished orders. The global tick and search budgets also bound repeated episodes and livelock.

**Guarantee and limits.** The proposed safety property is collision-free committed discrete steps under the stated model. Prioritized planning is incomplete and has no global route-cost or makespan guarantee. Conservative holds, narrow aisles, parked robots and short windows can prevent otherwise feasible solutions. A stall detector can mistake a long detour for deadlock. A joint optimal solver would increase search cost and complicate the first comparison of dispatch policies.

## Allocation policies

Each policy receives the same ordered queue, idle robot snapshot and feasible static distances. It returns distinct robot–order pairs. The engine verifies uniqueness and eligibility before committing. Reconsider skipped orders at the next dispatch. Cache breadth-first distance maps from pickups on the undirected floor, invalidating on layout changes. Unlike Manhattan distance, these costs include shelf detours.

| Strategy | Exact rule | Interpretation |
| --- | --- | --- |
| FIFO | Visit oldest released orders first. Choose the longest-idle reachable robot, then lowest robot ID. | Simple queue fairness baseline, potentially high empty travel |
| Nearest available | Visit the same order sequence. Choose the reachable idle robot with least static travel to pickup, then lowest ID. | Greedy choices can consume the best robot for a later order |
| Minimum-cost batch | Consider all released queued orders and idle robots. Maximize feasible pair count first, then minimize the sum of robot-to-pickup distances. Use stable graph traversal for equal costs. | Minimizes estimated empty travel for this dispatch. May defer distant jobs and ignores future congestion |

Use a unit-capacity minimum-cost flow network with source → robots → orders → sink. Omit infeasible edges. Repeatedly augment along a shortest residual path, including reverse edges for reassignment, until none remains. Use reduced-cost potentials and heap-based Dijkstra with initially nonnegative costs. This handles rectangular batches and forbidden pairs without artificial penalties or a new solver dependency. The cost is maintaining a small matching routine. Require comparison against exhaustive feasible matchings on tiny matrices before integration. Revisit an established solver if scale or maintenance warrants it.

## Analytics and reproducibility

Use completed simulated intervals T and fleet size R. Metrics at playback tick t include only events through t. Time is measured in ticks, distance in cell moves.

| Measure | Definition |
| --- | --- |
| Throughput | Delivered orders divided by T, with raw delivered count and elapsed ticks |
| Mean and P95 completion | Delivery tick minus release tick, including queue delay. Arithmetic mean and sorted observation at one-based rank ceil(0.95 × delivered count) |
| Utilization | Per robot, intervals with an assigned order divided by T, including waiting. Fleet utilization divides total busy intervals by R × T |
| Travel distance | Count cell changes per robot and in total. Split empty, loaded and unassigned recovery travel into disjoint categories |
| Waiting time | Stationary intervals while assigned, excluding idle time. Also report queue delay from release to assignment separately |
| Deadlocks | Distinct persistent blocking-cycle episodes, suspected stalls, recoveries attempted, resolved and exhausted, with ticks and IDs |

Use null for undefined rates and empty latency samples. Include queued, unreleased, active, failed and delivered counts so truncated runs remain interpretable. For example, two robots over ten ticks with deliveries taking two and six ticks give throughput 0.2 orders/tick, mean four and P95 six. Eight busy robot-ticks give 40% fleet utilization.

Export versioned JSON containing layout, seed, realized inputs, policy, limits, engine version, stop reason, trace and metrics. Provide CSV summaries per run, robot and task with stable column order and units. Use the same aggregation and export functions in Python and HTTP. Replaying exported inputs must reproduce logical events and metrics. Do not include machine-dependent durations in equality checks.

## API, visualization and scale

Add POST /api/fleet/simulate alongside the unchanged Phase 1 route. Return tick zero, compact per-tick robot positions, actions, state and task IDs, ordered task and recovery events, cumulative metrics and final outcomes. Reject malformed scenarios with HTTP 422. Valid runs report finished, stalled, tick limit, work limit or safety stop with explicit diagnostics. A finished run may include failed orders. Keep transport errors distinct.

Add a fleet mode with fleet size, placement, orders, seed, allocation policy, tick limit and playback speed. Reuse the existing playhead for synchronized interpolation. Show stable robot IDs and colors, state and assignment in a roster, pickup and delivery markers, actual trails and the selected robot's upcoming replay path. Label the latter as recorded future movement. Show live metrics for the displayed tick, with final results available separately. Preserve pause, resume, reset and cancellation of stale responses. Provide JSON and CSV downloads.

**Proposed scope for live metrics.** Precompute a bounded run in Python and update the dashboard during replay. This keeps the clock reproducible and avoids server sessions. Users wait for computation before playback and cannot inject orders mid-run. Streaming would be a separate decision if live observation during computation is required.

### Complexity and risk controls

Let V be open cells, H the horizon, R robots, Q released queued tasks, P distinct pickup cells, T ticks and K the number of matched pairs. Bounds assume a four-neighbor grid.

- A single space-time search costs O(VH log(VH)) time and O(VH) memory. Replanning each tick for all robots gives O(TRVH log(VH)) time before bounded retries. Sparse reservations use O(RH) memory with expected constant-time lookups. Trace storage is O(TR) plus task and diagnostic events.
- Static distance preprocessing costs O(PV) time and memory for cached maps. Greedy pair scanning costs O(RQ) after ordering. For N graph vertices and E residual arcs, batch matching costs O(K E log N) time and O(N + E) memory per dispatch. E grows with feasible pairs. Recompute only when eligibility or costs change.
- The original limits (superseded by the [scaling study](benchmarks/SCALING.md)) were 16 robots, 100 orders, 1,000 ticks, 10,000 expansions per search and two million expansions per run. Keep Phase 1 grid bounds. Charge recovery searches to the same run budget. Expose limits and termination reasons. Use deterministic work counts rather than elapsed time. Measure runtime, memory and response size before raising limits. These are provisional safeguards, not performance claims.
- Validate ownership on every tick, including recovery and terminal holds. Report starvation and unfinished orders. Do not use completion-only statistics to rank truncated runs. Prefer selecting one path over drawing every projected route on a crowded floor.

## Milestones and acceptance gates

Implement in order after approval. At each gate run the existing regression suite plus the new deterministic tests, record results and push a focused commit before proceeding. Stop and correct failures before starting the next milestone.

| Gate | Deliverable | Required evidence |
| --- | --- | --- |
| 1 | Headless clock, robot states, order lifecycle and seeded workload | Identical initial inputs and ordered events for repeated seeds. Validate unique IDs, distinct starts, simultaneous releases, zero-length legs, future releases and exactly-once completion. Phase 1 tests remain green. |
| 2 | Reservation table and single-agent space-time search | Reject same-cell arrivals and opposite edge swaps. Allow following into a vacated cell and waiting until a reservation expires. Test stationary holds, transactional rollback, expiry, disconnected targets and a route longer than H. |
| 3 | Central execution, FIFO and recovery | Independently check every trace for legal moves, open cells, unique occupancy and zero swaps. Two crossing routes must both finish. Test an aisle with a passing bay, a one-cell-wide two-robot swap with no escape, successful yielding, bounded unsuccessful recovery and an independent robot completing during blockage. |
| 4 | Nearest and batch policies | Check FIFO order, duration of idleness, deterministic ties, obstacle detours, rectangular inputs and forbidden pairs. For costs [[1,2],[2,5]] with rows as robots, greedy costs 6 and batch costs 4. Compare pair count and cost against exhaustive enumeration. No duplicate ownership or delivery before pickup. |
| 5 | Analytics, exports and fleet HTTP contract | Hand-check metric formulas, P95 rank, empty samples, partial failures and termination limits. Re-run exported inputs and compare logical results with headless and HTTP runs. Verify the original endpoint and response fields. |
| 6 | React fleet view and integrated experiments | Type-check and build. Verify desktop and phone playback, roster, selected route, metrics at intermediate ticks, reset during a request, downloads and Phase 1 controls. Changing speed must leave final metrics unchanged. |
| 7 | Reproducibility and limits report | Run each strategy on identical saved workloads at 1, 4 and 8 robots for three fixed seeds. Repeat each run and compare traces. Report failures, throughput, latency, utilization, distance, waits, deadlocks, runtime and payload size. Document limits and avoid generalizing from this small benchmark. |

**Implementation note.** Recovery tries an adjacent free yielding cell. The browser replays bounded runs. See README for runtime semantics and known limitations.

---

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
