# Phase 7 engineering report

**Decision.** Separate parked inventory from dispatch capacity. Hold the number of robots entering a shared process near its useful concurrency. On this study’s 28 × 40 m floor with two dispatch slots, going from 16 to 200 bodies bought no extra deliveries. The larger population consumed substantially more idle energy and computation. The original dense floor remains a poor operating design.

[Workspace and runner](EXPERIMENTS.md) · [Raw trials](../benchmarks/scale7/runs.json) · [Per-case estimates](../benchmarks/scale7/summary.json) · [Paired changes](../benchmarks/scale7/paired.json) · [Longer follow-up](../benchmarks/scale7/followup.json)

## 1. Why the dense floor stalled

The [archived probe](../benchmarks/scale7/probe.json) ran 42 trials with the actual 5fd4d53 engine. The historical dense pattern packs a subset of a 10 × 10 grid at 1.15 m pitch in a 16 m square. Two pickup and two delivery points sit at opposite edges. The reference holds scheduled access, clear parking and nearest dispatch. All starts passed padded geometry checks. Geometric legality at rest leaves little room to pass once safety padding, turning and braking are considered.

- **Stationary obstruction dominated.** In six reference runs (64 and 100 robots, seeds 7, 42, 101), 2,513 of 3,105 recorded blocker edges ended at idle robots, 547 at stationary task holders and 45 at moving robots. These are repeated observations of conflicts. They are neither unique robots nor an additive decomposition of lost throughput. Keeping just the first four starts yielded 14 deliveries across those same streams. This removal control also changed dispatch opportunities.
- **Space and path choice interacted.** Occupancy at spawn was about 14% and 22% of total area. Subtracting stationary footprints buffered by a rotating-body radius from the boundary inset left five connected pieces at 64 and one at 100. A connected exterior can surround inaccessible interior starts. This static disk approximation ignores cooperative movement and heading-specific passage. It cannot certify infeasibility. The probe saves five-second snapshots of serving demand, active population, permits, queues, edge IDs, last-tick travel and delivery progress. A static plan to the target often existed even when its first sweep was blocked.
- **Local relief was insufficient.** Only six recovery successes were logged for 32 reference attempts. Allowing arrival access, doubling station capacity, shifting alternating jobs to extra endpoints, changing timed to whole sweeps, or applying the Phase 6 bundle each yielded zero deliveries in the same six runs per arm. No trial disabled clearance, enlarged braking tolerance or bypassed the collision table. The experiment cannot isolate every conservative rejection. The small share of moving blockers gives little support for prioritizing shorter timed reservations.
- **Expiry was a poor first intervention.** The [prior controlled study](INTELLIGENCE_RESULTS.md) recorded 86.1 fixed expirations per moderate run, 41 ownership changes and productive service falling from 187.2 to 125.9 berth-seconds despite fewer empty permits. Expiration cannot clear a committed physical approach. Progress renewal cut churn but still lost throughput. This release preserves those opt-in policies and uses scheduled permits in reference experiments. No lease setting was tuned on the new outcomes.

### Same-floor intervention

The [2 × 2 placement test](../benchmarks/scale7/dense_parking.json) retained the original endpoints, orders, profiles, area, audit and 75-second window. Ten seeds per arm at each size produced the same averages for 64 and 100. Keeping the original starts gave zero with either full eligibility or a two-slot roster. Reserving two clear vertical spines and cross aisles by relocating starts yielded **0.6 deliveries with full eligibility and 0.5 with two slots**. Placement also changes approach distances.

Diagonal direct routes can still intersect parked rows. The optional orthogonal strategy considers two additional right-angle connectors alongside the base route, ranks using travel and predicted reservation pressure, and subjects each actual movement to the existing energy, dynamics, braking and swept checks. Pending choices persist until the planning state changes. It adds at most two two-segment candidate evaluations per planning decision. It can miss multibend solutions or choose a stale forecast. Joint continuous search and regional locks were deferred because static blockers dominated and added locks can create new queues.

[Matched routing trials](../benchmarks/scale7/routes.json) with the parked two-slot roster increased the short mean from 0.5 to 1.7, a difference of 1.2 orders [0.75, 1.65] at both sizes. Observed completion rose from 2.7% to 10.6%. With 60 seconds warm-up, 300 observation and 120 drain across six seeds, 100 bodies delivered at 92/h versus 4/h, yet completed **only 1.9%** of the observation release cohort. At 64 the respective figures were 104/h versus 4/h and 3.8% completion. Departures can include earlier releases. With a large warm-up backlog the earlier cohort and measured cohort differ sharply. No large-fleet coordination guarantee follows.

## 2. Operational scaling

The [main design](../benchmarks/scale7/design.json) ran 37 cases × six independent seeds (7, 42, 101, 137, 211, 307), with 60/300/120 seconds warm-up, observation and drain. Of 222 attempts, 216 ran and six intentionally failed the insufficient-apron check. A failed pattern is retained with its reason. A valid zero remains in means.

Default design has two work lanes and a separate parking apron, 1.32 m parking pitch, two service pools with one slot each, two distributed charging docks, 10 m longitudinal pickup-to-delivery distance, two seconds at each service and five arrivals/minute. Endpoint rows vary independently. Differential drives have 0.55 × 0.75 m bodies and large 1,000 Wh batteries to reduce charging interference. All bodies remain present, draw idle power and participate in safety audits.

The roster keeps existing jobs including cargo owners and fills vacancies in launch order. A faulty or charging free robot can yield a slot. A roster slot is permission to dispatch. Full eligibility never implies all robots simultaneously received work. Recovery can move bodies outside the roster. This simple O(N) scan favors the launch group, concentrates wear and does not guarantee fair utilization. Existing dynamic and other policies remain available.

| Intervention | Mean deliveries/h | Observation cohort complete | Interpretation |
| --- | ---: | ---: | --- |
| 100, apron, two slots | 200 | 81.6% | Reference |
| 100, apron, all eligible | 78 | 15.2% | −122/h [−158, −86] |
| 100, corridor starts, two slots | 2 | 0% | −198/h [−215.4, −180.6] |
| 16, apron, two slots | 200 | 81.6% | Same service constraints |
| 16, double capacity only | 214 | 88.7% | +14/h [8.9, 19.1] |
| 16, narrow / wide wall aisles | 118 / 94 | 41.3% / 26.8% | Both impaired the open-floor reference |
| 16, directional return bands | 166 | 65.6% | −34/h [−48.7, −19.3] |
| 16, alternating omni and differential | 202 | 82.4% | +2/h [−7.5, 11.5] |
| 16, forced equipment failure | 198 | 80.5% | −2/h [−14.4, 10.4] |

At 100, moving from full eligibility to two slots lowered routing delay from 314.5 to 14.5 robot-seconds and workstation delay from 2,606.3 to 10.7. Full eligibility had only 6.7% observed service utilization. The approach queue and occupied approaches can starve otherwise available service. The wide-aisle case also lost throughput. A wider channel changes wall positions and feasible connectors. Six seeds do not establish a monotonic width effect.

The area series keeps width 28 m and height max(12, N/2) m, approximately constant density for N ≥ 32. Floor growth adds mostly parking, preserving route lengths. Throughput remained 200/h. In the 10/min combined series, at 32 and above two service slots per pool and four roster slots delivered 320/h with 58.2% completion versus 198/h and 29.1% below 32 with one service and two roster slots. This series changes multiple factors. Use capacity-only for the isolated effect.

### Saturation and censoring

| Demand/min at 16 | Deliveries/h | Completion | Backlog growth/h | Runs clearing by cutoff |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 70 | 100% | 8 | 6/6 |
| 3 | 170 | 99.2% | 24 | 5/6 |
| 5 | 200 | 81.6% | 98 | 0/6 |
| 8 | 202 | 41.7% | 262 | 0/6 |
| 12 | 198 | 22.0% | 476 | 0/6 |

A [1,000-second replication](../benchmarks/scale7/followup.json) used 100 warm-up, 720 observation and 180 drain, adding seeds 401, 503, 601 and 709. At 16, 100 and 200 total robots the two-slot system averaged 179.5/h at three arrivals/minute. All ten runs per size cleared. At five arrivals/minute it averaged 201/h (+21.5 [8.33, 34.67]), backlog grew by 91.5 orders/h and no run cleared. At 100 bodies, completion fell from 100% to 77.9%, on-time delivery from 87.8% to 24.0%, P95 rose from 129.8 to 385.4 seconds. This brackets stress for this model only. Three arrivals/minute still showed 7 orders/h mean observed growth before drain.

## 3. Computational scaling

[Isolated profiling](../benchmarks/scale7/profile.json) compares 5fd4d53 with a bounded turn-envelope cache alone and both optimizations. Seed 7 was profiled separately. At 100 dense robots the archived inclusive times in ms were recovery 706, energy feasibility 453, static lattice planning 394, reservation commit 232, dynamic conflicts 67, spatial queries 15, primitive generation 94, dispatch 194, audit 285, pose sampling 21, accounting 26 and encoding 78. Calls overlap. Do not add them. The existing spatial index was comparatively cheap.

- Turn geometry uses immutable shape and exact pose keys with 4,096 entries. Rotation construction fell from 197 to 23 ms. The cache trades bounded memory for repeated geometry work.
- A stationary audit reuses only the last result when there are no movements and every ordered polygon is the identical immutable object. Every moving interval runs the original independent audit. A replaced polygon forces a fresh check. Audit time fell from 285 to 77 ms. Moving fleets will see less benefit.
- Unprofiled seeds 42, 101 and 137 averaged 135.55 → 114.80 → 108.39 ms at 16 and 840.76 → 729.60 → 581.25 ms at 100 for the 75-second simulation excluding final reporting. SHA-256 digests of serialized events, frames, operational metrics and capacity analyses matched all eight reference cases across the three engine variants. Timing evidence is local and small-sample. Repeated escape planning remains expensive.
- The [runner](EXPERIMENTS.md) streams ticks through shared counters and discards frames after accounting and any requested trace write. Event history and per-second aggregates still grow. Independent execution has process launch cost but isolates state, memory peaks, solver timing and failures.

| Fixed floor, two slots | ms/tick | Planning ms/tick | Simulated seconds/wall second | Peak MiB/worker | Wh/delivery |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 1.15 | 0.04 | 898 | 51.1 | 13.12 |
| 16 | 1.11 | 0.04 | 903 | 51.5 | 20.66 |
| 32 | 1.88 | 0.06 | 533 | 52.2 | 32.71 |
| 64 | 3.31 | 0.09 | 302 | 53.4 | 56.86 |
| 100 | 4.82 | 0.12 | 208 | 54.7 | 84.01 |
| 200 | 10.04 | 0.21 | 100 | 58.2 | 159.46 |

Simulation time includes layout, initialization, independent audit, accounting and trace work, excluding interpreter launch. Planning covers instrumented path queries. Speed and time are averaged separately. Inactive robots remain powered. At 200 only 0.9% of aggregate robot time was busy. Fast simulation of a mostly parked population does not demonstrate productive 200-robot operation.

[Worker and trace experiment](../benchmarks/scale7/compute.json) used six 180-second trials per cell at 64 robots. Metrics mode completed 65.5, 131.5 and 192.9 experiments/minute with one, two and four workers including startup. At two workers metrics, event, sampled and full recording averaged 3.30, 3.31, 3.45 and 4.53 ms/tick and 0, 3,773, 57,695 and 516,597 compressed trace bytes respectively. All shared operational values matched per seed. Full recording reduced throughput to 102.6 experiments/minute. Memory peaked near 51 MiB per process in all four modes, so no large memory reduction was demonstrated in this workload. Host load and one timed batch per worker count limit precision.

## 4. Evidence and scope

The main, follow-up, compute, archived probe, same-floor and route studies contain 216 + 60 + 36 + 42 + 80 + 64 = 498 completed simulations, including repeated controls. No audited collisions were detected. The smallest measured main-study envelope gap was 0.000898 m. This is a gap between padded swept envelopes. No collision-free guarantee follows. The six failed designs are recorded separately from completed simulations.

Throughput counts all observation departures. Completion follows observation releases through drain. Mean and nearest-rank P95 include completed cohort orders only. Undefined metrics stay null. Missing deliveries count against the deadline fraction. Backlog includes warm-up work. Time to clear is censored if unfinished at the cutoff. Service utilization and congestion use observation time. Fleet and charger utilization, energy, events, audit and computation cover the entire run. Disabled random failures and large batteries isolate traffic effects and limit charging conclusions. The current runner reports full-run charging seconds divided by charger slot-seconds. A quick simulation can be a stalled fleet.

Each case uses named seeded streams. The same workload is matched for unchanged demand and endpoints. Changing rate changes arrivals. The main seeds are 7, 42, 101, 137, 211 and 307. Paired intervals use Student t on within-seed differences, jointly defined observations only, without multiplicity correction. The main paired file uses the same-size fixed case when available or fixed-16 for other families. The workspace shows the specific reference. Comparisons changing several interventions are descriptive. The studies model finite motion with two substeps per second and existing continuous swept admission. Open-floor geometry, horizontal lane assumptions, simple incident timing and a 1,000-second horizon limit external validity. The 100/200-body runs do not show simultaneous large-scale dispatch.

## 5. Reproduce

Use Python 3.12, a full checkout including commit 5fd4d53 and the existing project environment. From backend, run the following separately. Scripts write the corresponding files under benchmarks/scale7 and update host-specific timing values. Use fresh checkpoint directories for independent time measurements.

```sh
python dense_probe.py
python scale7_profile.py
python scale7_benchmark.py .experiments-cli/main
python dense_parking.py
python dense_routes.py
python scale7_followup.py .experiments-cli/long
python -m pytest -q
cd ../frontend
npm run build
node --experimental-strip-types --test tests/*.mjs
```

The [probe](../backend/dense_probe.py) and [profile](../backend/scale7_profile.py) import the archived backend in fresh interpreters. The [main study](../backend/scale7_benchmark.py) records engine revision ff1b580. The [long follow-up](../backend/scale7_followup.py) records b1f72f0. Later release commits add presentation, matched reporting and validation. For the same-floor experiments see [placement](../backend/dense_parking.py) and [routing](../backend/dense_routes.py). The frontend reproduces comparisons from measured records without loading full trajectories.

## 6. Phase 8 priorities

1. Instrument origin-to-berth reachability for each parking bay under actual neighboring occupancy. Compare explicit egress slots, an open cross aisle and assigned return routes on the original floor.
2. Test small coordinated movement groups only for persistent blocker dependencies. Retain fail-safe braking, existing swept checks and independent audit. Track task-level starvation and clearance after each intervention.
3. Match throughput targets while raising simultaneous active slots, service capacity and charging demand independently. Add duty cycling and measured idle power before valuing standby fleets. Validate over longer shifts with explicit battery depletion, repairs and paired replications.
4. Profile failed escape candidates before increasing search budgets. Keep full diagnostics for selected failures and use metrics-only runs for sweeps. Compare end-to-end speed and operational outcomes separately.
