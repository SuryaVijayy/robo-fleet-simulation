# Phase 5 engineering report

**The mixed fleet delivered 42 of 432 orders across the longer trials.** The coordination baseline delivered 37. Mixed-fleet mean fulfillment time increased from 65.5 to 80.6 seconds and mean compute cost from 2.86 to 8.42 ms per tick. At seed 101 the mixed fleet delivered eight orders against the baseline's 19. These overloaded experiments provide no evidence of universal throughput improvement. Completion times exclude unfinished orders, so a low P95 with a large backlog can be misleading.

[Raw results for all 63 runs](results.csv) · [Reproduction driver](../../backend/kinematics_benchmark.py) · [Example layout](example.json) · [Architecture and equations](../../docs/KINEMATICS.md)

## Experimental design

Run `cd backend && .venv/bin/python kinematics_benchmark.py` from a checkout with both controls available locally. The driver archives the original physical engine at 24478ce and the improved coordination engine at 10c7019 into temporary directories and checks which module was imported. Each measurement uses a fresh Python process, a shared base scenario and the same seed. No historical simulation code is edited. The original engine's move calls are counted because each performs a fresh plan. The driver uses the same offline recurrence test for all versions. All reported figures use the final exclusive recovery policy for finite drives.

Controls retain their native dispatch, speed draws, energy accounting and stride lengths. Phase 5 runs apply the named motion type to all robots, or alternate differential and omni starting with differential in input order. Physical dimensions, positions, tasks, arrivals and shared profile settings are held fixed. Same seeds do not force identical fault times when operating hours differ. The model change includes routing and scoring, so differences cannot be attributed to acceleration alone.

* The short and long cases use one 1 m/s robot, 10 kg payload, zero handling time and no random faults over 65 seconds. The 12 m route is the reference for acceleration, braking, speed uncertainty and an injected failure at 5 s with four seconds of repair. The two low-limit variants apply only to the finite models. A straight and a square route both have four 3 m deliveries.
* The aisle cases use the Phase 4 generator with three 0.55 m circular robots, six orders sharing pickup and delivery, 30 seconds, 0.85 or 2.4 m width. The reconstructed seed-371 [cluster](../coordination/open_cluster.json) uses 42 seconds. It is a regression fixture, not the original unavailable user export.
* The 16-robot case reuses the Phase 4 0.75 m spacing, 45 seconds and seed 42. Longer trials use the same warehouse generator, six robots, 36 arrivals per minute, 240 seconds and independent seeds 7, 42 and 101. Each engine sees 432 released orders across the three trials. Three seeds are insufficient for a stable fleet ranking.

## Longer trials

Throughput divides combined completions by 720 simulated seconds and scales to an hour. Mean fulfillment is weighted by completions. P95 entries are individual nearest-rank values in seed order. Wh/order divides total fleet consumption by total deliveries and includes work on unfinished jobs.

| Engine | Delivered by seed | Outstanding | Orders/h | Mean s | P95 s by seed | Wh/order | Travel m | Motion robot-s |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Physical | 3 / 2 / 3 | 424 | 40 | 31.8 | 49 / 19 / 55 | 39.70 | 454.2 | 403.1 |
| Coordination | 15 / 3 / 19 | 395 | 185 | 65.5 | 124 / 202 / 150 | 11.38 | 728.5 | 671.6 |
| Omni | 6 / 3 / 9 | 414 | 90 | 68.9 | 126 / 62 / 128 | 17.54 | 396.7 | 638.0 |
| Differential | 17 / 7 / 10 | 398 | 170 | 85.1 | 203 / 104 / 155 | 11.39 | 562.6 | 1018.0 |
| Mixed | 16 / 18 / 8 | 390 | 210 | 80.6 | 149 / 127 / 157 | 10.93 | 756.8 | 1247.8 |

| Engine | Replans | Congestion robot-s | Deadlocks | Online livelocks | Offline recurrence | Successful / attempts | Timeout / no escape / pending |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Physical | 3765 | 3278 | 14 | — | 14 | — | — |
| Coordination | 341 | 2716 | 45 | 17 | 7 | 37 / 100 | 31 / 31 / 1 |
| Omni | 178 | 3150 | 37 | 16 | 9 | 22 / 86 | 32 / 31 / 1 |
| Differential | 207 | 2595 | 19 | 8 | 7 | 30 / 130 | 22 / 78 / 0 |
| Mixed | 263 | 2371 | 32 | 9 | 6 | 41 / 124 | 20 / 62 / 1 |

Recovery success means the leader changed goals or gained over 0.75 m before invalidation or lease expiry. It does not imply task completion. The original cycle detector followed one blocker, while later detectors use persistent dependency groups. The offline comparison counts a return to one of 20 recent 0.18 m position bins after six ticks without 0.12 m improvement on the same task stage. It can count a legitimate detour. Replans count route requests for movement, including the first. Retries of cached plans do not count. Congestion includes blocked travel, blocked charging and yield holds.

| Engine | Mean ms/tick | Mean ms/query | Peak RSS MiB | Minimum padded gap m | Audit overlaps |
| --- | ---: | ---: | ---: | ---: | ---: |
| Physical | 4.53 | 0.0023 | 48.5 | 0.00070 | 0 |
| Coordination | 2.86 | 0.0061 | 49.2 | 0.00086 | 0 |
| Omni | 6.87 | 0.1015 | 62.2 | 0.00460 | 0 |
| Differential | 5.81 | 0.0174 | 54.5 | 0.00101 | 0 |
| Mixed | 8.42 | 0.1015 | 63.1 | 0.00881 | 0 |

Times include engine setup, simulation, clearance audit and metrics, excluding process launch, JSON transport and rendering. Query time is summed planner time divided by counted queries including cache hits, eligibility and charger estimates. Direct escape enumeration is outside that timer. Peak RSS is the largest process high-water mark across seeds, including interpreter and native libraries. Measurements are from Python 3.12 on Apple silicon and vary with machine load. The old audit measures whole spatial reservations. The new audit uses executed interval sweeps, refining overlaps. Gaps are conservative estimates under different bounds. A single robot has no pair gap. Blank CSV values denote unavailable metrics, including mean, P95 and Wh/order with no deliveries, and recovery rate with zero attempts. Throughput is zero for zero completions.

## Controlled observations

| Trial | Physical | Coordination | Omni | Differential | Mixed |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.6 m motion s | 0.60 | 0.60 | 1.66 | 1.66 | — |
| 12 m motion s | 12.00 | 12.00 | 13.37 | 13.37 | — |
| 12 m at 0.2 m/s² acceleration | — | — | 15.24 | 15.24 | — |
| 12 m at 0.25 m/s² braking | — | — | 14.87 | 14.87 | — |
| Straight, four stops, motion s | 12.00 | 12.00 | 16.74 | 16.74 | — |
| Square, four stops, motion s | 12.00 | 12.00 | 18.00 | 22.15 | — |
| 40% speed uncertainty, motion s | 13.92 | 13.92 | 17.72 | 17.72 | — |
| Failure, fulfillment s | 21 | 21 | 18 | 18 | — |
| Narrow aisle deliveries | 1 | 2 | 2 | 2 | 2 |
| Wide aisle deliveries | 3 | 3 | 1 | 1 | 1 |
| Cluster deliveries | 1 | 3 | 3 | 3 | 3 |
| Cluster P95 s | 2 | 25 | 15 | 33 | 33 |
| 16 robots delivered / 26 | 3 | 5 | 4 | 4 | 3 |
| 16 robots ms/tick | 6.44 | 8.47 | 33.91 | 12.86 | 27.75 |

Long straight motion takes longer under finite acceleration, yet delivery takes 14 s versus 16 s in the control. The control splits that route into eight strides and loses fractional seconds between decisions. The same effect complicates the injected failure comparison. On the square, differential pivots add about 5.4 motion seconds relative to straight stops. The wider aisle still has common endpoints. In the differential trace the second loaded robot yielded at 12 s and was still blocked at 30 s. A returning robot and a second recovery consumed the remaining window. The layout width alone did not resolve access contention.

The cluster required one successful omni recovery. Both differential and mixed runs had two successes and a timeout. All 63 runs recorded zero audited intersections. The minimum Phase 5 robot-pair bound was about 1 mm **outside** the safety envelopes. This finite sample cannot establish collision freedom in general.

## Validation, regressions and next steps

The 112 backend tests cover previous modes, analytical equations, pivots, reverse travel, passage constraints, between-sample conflicts, stopping, delayed motion, heading targets, deterministic replay, numerical convergence, recovery and resources. Four frontend tests and the production build passed. A Chrome walkthrough exercised simulation, play, pause and changing the drive model. The CLI and Vite proxy both ran the mixed example to three deliveries.

Validation exposed a linear braking debit on a zero-distance pivot and a lease overwrite when an external blocker was recruited by a second group. Finite drives now reserve recovery participants exclusively, including external blockers. The driver checks that all attempts reconcile. Final figures above include both corrections. Earlier preliminary long-run counts are superseded.

1. Prioritize contention at shared pickups and docks. Test staging bays and queue-aware access against the wide-aisle regression, keeping the same conservative safety audit.
2. Profile uncached omni posture enumeration and energy queries under 16 or more units. Separate audit cost and trace retention before scaling to 32–100 finite-drive robots. Those sizes were outside this study.
3. Sweep arrival rates below and above saturation over more seeds and include time-to-clear after arrivals stop. Compare policies with the same assignment score to isolate motion effects.
4. Calibrate limits and power against telemetry before operational use. Add reaction-delay bounds and wheel constraints before studying moving turns or positive-radius steering. The current model cannot certify robot safety or guarantee recovery.
