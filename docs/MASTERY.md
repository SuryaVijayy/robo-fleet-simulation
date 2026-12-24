# Owning RoboFleet as an Industrial Engineer

Start with a decision. A manager has money for three additional robots. Would buying them reduce late orders when the dock approach is blocked? Your job is to specify what success means, design a comparison and explain which assumptions could change the decision. Learn the flow before the code.

| Role | Evidence to bring to a review |
|---|---|
| Technical Program Management | Draw the interfaces below. Set release gates for deterministic replay, failure recovery, independent audits and repeatable installation. Assign owners to gaps. |
| Product Management | Demonstrate a saved comparison, expose its denominator, then show a rejected configuration. Ask whether the user values clearing a batch or sustaining a shift. |
| Fleet Operations | Read a trace from the first stalled delivery. Identify physical blockers, resource grants and reserve energy before requesting another vehicle. |
| Business Operations | Reconcile capital, cash operating costs and unit economics. Explain why an extra completion during observation can disappear after drain. |

## Trace the request

```mermaid
sequenceDiagram
  participant O as Overview
  participant A as FastAPI
  participant E as Physical editor
  participant K as Python engine
  O->>A: POST /api/release/design
  A-->>O: Layout with explicit jobs
  O->>E: Same-tab layout in sessionStorage
  E->>A: POST /api/physical/validate
  A->>K: Build floor, profiles and station checks
  A-->>E: Validated layout and clearance overlay
  E->>A: POST /api/physical/simulate
  A->>K: Step through all intervals and measure
  K-->>A: Frames, events, metrics and audit
  A-->>E: JSON and CSV data
  E->>E: Seek or play recorded frames
```

The browser sends JSON through Vite's /api proxy. Pydantic checks the input contract. A 422 means the server received a request it could not accept. A connection refusal occurs before scenario validation. A normal simulation returns a complete run. Playback speed changes the presentation clock. A search instead returns a key, runs trials in background processes and exposes progress by polling. A displayed recommendation opens a generated layout using the first holdout seed. Replaying one trial cannot reproduce a confidence interval.

## Read the map one row at a time

Frontend paths are under [frontend/src](../frontend/src). Python module paths below are relative to [backend/warehouse](../backend/warehouse). Follow the names while using the [five-minute demo](../README.md).

| Question | Entry points | Responsibility and trade-off |
|---|---|---|
| Which view? | main.tsx, Overview.tsx Generator and Comparison, App.tsx, fleet/Fleet.tsx, operations/Operations.tsx | URL selects a mode. Recorded comparisons are versioned files. Local layout handoff avoids a user database but is tab-specific. |
| Where do inputs go? | api.py local_limits, release_api.py generate and evidence, lab/design.py Design and build | Input bounds and deterministic construction. A standard generator controls comparisons while the physical editor supports custom geometry. |
| How does the floor appear? | physical/Editor.tsx send, physical/model.ts request, physical/Canvas.tsx, Telemetry.tsx, Decisions.tsx | The canvas draws the returned pose, path and station overlays. Check raw frames when pixels disagree. |
| How does one robot navigate? | model.py Scenario, pathfinding.py search, simulation.py simulate | A* expands by g + h. Four unit moves make Manhattan distance a lower bound. Diagonal or variable-cost movement needs a different argument. |
| What changes with multiple robots? | fleet_api.py, fleet/engine.py Clock and Engine.step, fleet/allocation.py fifo, nearest and batch, fleet/matching.py match, fleet/routing.py route, fleet/reservations.py Table, fleet/recovery.py | Search across cell and tick. Wait is a move. Reserve vertices and directed edges to avoid shared cells and swaps. Prioritized plans scale better than joint enumeration but can miss solutions. |
| Where does operational time come from? | operations/api.py simulate, operations/model.py Profile, operations/demand.py orders and stream, operations/engine.py Engine.step, operations/resources.py Pool, operations/results.py metric_frames | One-second decisions, named random streams and explicit service queues. Reuse the same operations lifecycle for physical experiments. |
| Which motion model runs? | physical/api.py validate and simulate, physical/results.py run, physical/layout.py Layout, physical/engine.py Engine | Ideal-only layouts use PhysicalEngine. A finite drive selects KineticEngine. Width and heading now affect feasible movement. |
| What makes a route feasible? | physical/geometry.py Floor and Shape, physical/planning.py AnyAngle, physical/lattice.py Lattice.plan, physical/motion.py, physical/trajectory.py Ramp.build and leg | Static clearance, sampled connectors, drive-dependent turning, speed and payload limits. Sampling can miss continuous alternatives. |
| Who receives access? | physical/kinetic.py dispatch, physical/allocation.py allocate, physical/access.py Access.admit, approach and park, physical/budget.py Budget.estimate, physical/charging.py choose | Active roster and task filters, scheduled service and energy feasibility. Local forecasts do not know future queues. |
| Who prevents contact? | physical/crossings.py Crossings.request and grant, physical/timed.py envelope, separated and TimedTraffic.commit, physical/spatial.py, physical/kinetic.py inspect | Spatial filtering narrows comparisons. Conservative swept checks protect execution. A second interval check can catch a planner defect but shares geometry assumptions. |
| What happens during disruption? | operations/engine.py breakdown, physical/kinetic.py interrupt and disrupt, physical/coordination.py Coordinator.observe and recover | Invalidate affected trajectories, maintain physical occupancy and try bounded yielding. No proof of eventual progress. |
| How do we run many trials? | Lab.tsx, lab/api.py launch, lab/runner.py jobs and execute, lab/record.py measure, physical/capacity.py analyze | Controller owns files and worker slots. Process separation costs startup time but isolates trials and allows cancellation. Metrics-only saves storage while losing detailed replay. |
| How do we select a design? | Decision.tsx, decision/api.py launch, decision/problem.py Problem.candidates and score, decision/search.py explore, decision/ranking.py assess and rank, decision/validation.py validate, decision/report.py recommend, decision/economics.py Prices.evaluate | Explicit eligibility before ranking, then a holdout veto. Exhaustive evaluation is limited to specified levels. A local search can overlook good interactions. |

## Follow one order

Use a concrete teaching example. Order O0001 is released at time 12 for a 15 kg pickup at (9,2) and delivery at (19,6). Its required delivery time is 132. These are example values. Find the actual jobs in an exported layout before citing a result.

1. **Release.** At each decision the engine adds newly released jobs to a dictionary keyed by order ID. Explicit orders replay directly. For generated demand the mean arrival interval at 3/min is 20 seconds. Exponential samples are mapped to integer release seconds. Separate streams govern endpoints, priorities and service. Many orders can share a tick.
2. **Availability.** Process failure and repair first. Vehicle records include pose, heading, remaining Wh, job pointer, loaded flag, service, charging pool and down-until time. An activated vehicle may already be busy. A spare still occupies floor space. The roster retains committed work before filling vacancies.
3. **Assignment.** Check payload and energy for the route including service and reaching a charger. FIFO emphasizes release order. Nearest reduces empty pickup travel. Batch matching uses a bipartite graph with robot and job nodes, unit capacities and forbidden pairs. Successive shortest augmenting paths seek maximum feasible cardinality at minimum matrix cost within the batch. Congestion later can change those costs. The optional weighted allocator considers time and pressure. No rule solves the entire future shift.
4. **Approach.** A job points first to pickup. Service pools store request order and grants. A slot authorizes service while a valid trajectory authorizes movement. Scheduled admission can stage the vehicle. A request can wait even with geometric clearance.
5. **Navigate.** The planner searches feasible connectors. A route is a proposal. The engine tries the first leg with current yaw and sampled speed. An idealized finite drive accelerates, cruises if there is room and decelerates. Starting and ending at rest gives a triangular speed profile on a short leg. At 1.2 m/s and braking 0.8 m/s², the simple stopping term v²/(2b) is 0.9 m. The actual check also covers shape, safety margins, turning and simultaneous motion.
6. **Reserve and execute.** For a marked crossing, the stopped exit must clear the polygon. A successful timed commit precedes the grant. Occupancy is indexed by robot with a moving trajectory or stationary region. The table compares time intervals and subdivides ambiguous overlaps. Commit failure leaves the body in place. After all decisions, the engine clears idle conflicts, observes dependencies and executes the interval in substeps. The auditor independently inspects swept intervals. The engine appends an event-indexed frame and increments its clock.
7. **Load and deliver.** On service completion the loaded flag changes the goal to delivery and affects motion allowances. An unloaded failure can return work to the queue. A loaded failure retains cargo, brakes or locks according to the profile and can invalidate neighbors' plans. After repair the carrier can try again. A successful unload records a delivery timestamp. Delivery at 100 gives 88 s fulfillment and 32 s slack. A pickup alone earns no completion.
8. **Recharge.** A robot can request charging before its next assignment. The pool queues IDs and maps grants to berths. Waiting for a grant, moving to the charger, being blocked on approach and actually charging are different states. A grant holder unable to travel can prevent another robot from leaving an active route. Idle consumption is bounded by the modeled reserve. This simplification matters during long stalls.

For a visible stall, first inspect the attempted move, reservation conflict expiry, other robot's task and resource ownership. Expiring moves can be ordinary waiting. Persistent non-expiring dependencies form a directed graph. Mutual reachability after the persistence filter indicates a movement cycle. Repeated poses without goal progress can indicate livelock. A single long denial can indicate starvation. A planner budget exhaustion is not proof that no physical path exists. Scheduled waits are intentionally excluded from local recovery. Follow resource edges manually when the movement graph is quiet.

## Use the numbers correctly

- Flow conservation gives end backlog = start backlog + releases − departures. At 71 arrivals/h and 16 completions/h, approximately 440 orders accumulate over eight hours. Little's law requires a consistent, stable population. Applying it to a rapidly growing queue is misleading.
- Completion is the share of observation releases delivered by drain. On-time share includes undelivered releases in its denominator. A fast P95 among the few completed orders can mask failure. Utilization counts task-holding time, availability excludes failure time and productive concurrency samples loaded translation. Ask for all three.
- For an experiment specify scenario, seed list, version, deadlines, warm-up, observation and drain before inspecting outcomes. Match the seed in each pair. Average the per-seed changes, then form mean ± t × sample SD / √n. Five shifts supply five independent observations per arm. Thousands of autocorrelated ticks do not create thousands of independent shifts.
- A design must clear required work and pass hard checks in each tested replication. Score eligible means using Σ(weight × metric / signed scale) / Σweights. Negative scales reward larger throughput and service. A design dominates another if it is no worse on all selected objectives and strictly better on at least one. Only evaluated feasible alternatives enter this comparison. Adaptive search favors neighbors differing in few decisions, with periodic random exploration. A shortlist is tested on fresh seeds. A veto can leave no recommendation.
- Separate initial investment from recurring cost. With 20,000 useful hours, a $25,000 robot adds $1.25/h capital and $0.75/h maintenance before energy. At $2 incremental contribution per order, one extra full-cycle order/h would just cover those two allocations. Verify demand exists. The [report](RELEASE.md) distinguishes incremental cash payback from accounting cost/order.

## Evidence exercises

Investigate before opening the [answer guide](ANSWERS.md). For each case write the symptom, two hypotheses, one discriminating observation, a proposed decision and a condition that would reverse it.

1. **Paused shift.** Open [snapshots](../benchmarks/release/snapshots.json), gate at 6,000 s, and the matching gate row for seed 9231 in [shifts](../benchmarks/release/shift.json). The movement deadlock count is zero. Read the grant destination, blocker IDs and queue state. Draw the edges.
2. **Waiting after permission expiry.** Read the road snapshot and run `cd backend && .venv/bin/python -m pytest -q tests/physical/test_crossings.py`. R001 has a crossing wait, ordinary wait zero and no forward progress. Mark all centers on paper. Which telemetry would you check before shortening the timeout?
3. **A winner loses.** In [confirmation](../benchmarks/release/confirmation.json) compare dispatch-1 and dispatch-1.5, result.manual and result.selected. At the higher rate the throughput difference interval excludes zero. Would you sign off against the original requirement?
4. **Impossible savings.** Compare layout-1 samples, stats.cost_order.n and completion. One manager wants to use the difference of overall mean costs as the matched saving. Reconstruct which pairs have defined costs.
5. **Interrupted study.** In Experiments run a small batch, cancel and resume. Compare the history key and completed rows. Read lab/runner.py execute. Predict the outcome if someone revises the code before resuming. Test the timeout case with `tests/test_release.py::test_timeout_checkpoint_and_retry`.

## Interview practice

**Foundation**

1. Sketch the path from Generate to Play. Which component owns time?
2. Why can six robots, three active slots and two loaded movers all be true?
3. Why does Manhattan distance work for the original grid? Give a counterexample if the movement rules change.

**Applied**

4. A service queue is empty and a robot cannot move. Give three checks in order.
5. A planner suggests reducing safety margins to get throughput back. What experiment would you approve instead?
6. Your simulated system completes 160 of 200 releases by drain, 140 within deadline. Calculate completion and on-time share. Can you infer observation throughput?
7. Explain why a selected design can have higher hourly cost yet lower cost/order.

**Review panel**

8. Defend a choice between FIFO, nearest and batch matching when jobs have different deadlines.
9. A procurement lead wants to extrapolate the second-dock result across 250 shifts. Present an evidence-based response.
10. Design release gates for a real facility pilot and assign ownership across operations, engineering, safety and finance.
11. Explain the difference between independent replication, a matched seed and a holdout. What would leak information?
12. What should the product show when every design fails? Describe how you would measure whether operators understand it.
