# Operational capacity and congestion validation

**Use scheduled access and berth clearance together for the tested three-robot cell under heavy demand.** Keep them optional. With six arrivals per minute, the combination delivered 253.5 orders/hour versus 225.75 with the numerical safety guard alone. The paired gain was **27.75 orders/hour** (95% interval 7.35 to 48.15). The unmodified Phase 5 control delivered 33.75. Most of the change relative to that historical result came from rejecting marginal recovery placements.

**Capacity remains unresolved.** Throughput flattened around 250–262 deliveries/hour. At five arrivals/minute, all ten runs cleared during drain, yet the backlog grew by 38.25 orders/hour while orders were arriving. At four, the growth interval included zero. Some lower-rate runs stalled. Longer independent trials and a policy for obstructed approaches are needed before setting a sustainable rate.

[Run the study](#reproduction) · [Policy and instrumentation](../../docs/CAPACITY.md) · [Statistical estimates and paired comparisons](estimates.csv)

## Demand sweep

![Throughput and completion curves by requested rate](demand.svg)

Each point averages ten seeds in a 16 × 16 m open workcell with three differential-drive robots and two workstations. Each station has two possible order locations and one simultaneous server. Handling takes three seconds at each end. The 900-second runs use 120 s of warm-up, 480 s of observation and 300 s with arrivals off. Completion follows orders released during observation through the end of drain. Throughput counts all deliveries during observation, including warm-up carryover. Growth uses realized arrivals. Nominal demand and actual releases differ.

| Requested/min | Phase 5 deliveries/h | Guard only | Scheduled + clear, 95% half-width | Growth/h | Backlog at cutoff | Cohort complete | Mean / P95 s | Cleared / 10 | Clear s if cleared |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5 | 29.25 | 31.50 | 31.50 ± 9.0 | 1.5 | 0.3 | 100% | 24.8 / 30.5 | 10 | 3.4 |
| 1.5 | 63.75 | 97.50 | 90.75 ± 24.6 | 11.25 | 1.9 | 89.8% | 32.5 / 49.9 | 7 | 8.1 |
| 3 | 75.00 | 166.50 | 153.00 ± 38.5 | 24.0 | 6.2 | 85.1% | 54.3 / 81.7 | 8 | 36.1 |
| 4 | 52.50 | 207.75 | 232.50 ± 19.9 | 12.0 | 6.0 | 100% | 74.3 / 110.4 | 10 | 76.8 |
| 5 | 58.50 | 220.50 | 250.50 ± 11.9 | 38.25 | 10.8 | 100% | 122.1 / 180.0 | 10 | 140.2 |
| 6 | 33.75 | 225.75 | 253.50 ± 6.6 | 94.5 | 20.0 | 97.0% | 186.3 / 271.5 | 7 | 222.4 |
| 12 | 69.00 | 222.00 | 261.75 ± 4.0 | 478.5 | 81.1 | 40.3% | 414.0 / 566.7 | 0 | — |

Columns after throughput describe the combined policy. Mean and P95 are averages of per-run statistics on completed cohort orders. Outstanding work is right-censored. Conditional clear times omit uncleared runs. A short conditional mean can accompany a poor clearance probability. At 12/min, an average 59.3 orders remained after drain. At 3/min the paired throughput change versus guard alone was −13.5/h (−39.14 to 12.14). The effect varies with congestion.

![Open-order backlog and station queue histories](history.svg)

At 6/min the combined policy had a larger visible station queue than guard alone (1.03 versus 0.59 robots). Routing blockage fell from 131.4 to 10.1 robot-seconds and recovery activity from 183.2 to 0.6. Scheduling exposed waiting before travel. It cannot remove all delay.

## What limits the workcell?

The following changes hold the six-per-minute order stream fixed. Each row uses ten paired seeds. Queue counts logical access waits including robots relocating while queued. Utilization is active handling divided by available server-seconds. A grant can consume admission capacity during travel while leaving a server physically idle.

| Configuration | Deliveries/h | Cohort complete | Busy | Mean queue | Routing s | Station s | Staging s | Charging s | Recovery s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Phase 5 | 33.75 | 4.0% | 2.8% | 1.09 | 782.9 | 524.5 | 0 | 0 | 12.8 |
| Guard only | 225.75 | 85.8% | 18.9% | 0.59 | 131.4 | 284.6 | 0 | 0 | 183.2 |
| Schedule only | 150.75 | 47.8% | 12.7% | 1.42 | 119.7 | 566.1 | 0 | 0 | 197.9 |
| Clear only | 222.75 | 86.8% | 18.7% | 0.58 | 132.9 | 277.4 | 0.3 | 0 | 180.1 |
| Schedule + clear | 253.50 | 97.0% | 21.3% | 1.03 | 10.1 | 164.1 | 14.0 | 0 | 0.6 |
| Add staging bays | 240.75 | 93.3% | 20.1% | 1.45 | 2.6 | 696.2 | 9.7 | 0 | 0.5 |
| Two servers each | 287.25 | 100% | 11.9% | 0.66 | 25.0 | 153.3 | 4.7 | 0 | 6.9 |
| Central placement | 221.25 | 83.7% | 18.5% | 1.14 | 74.3 | 255.8 | 43.6 | 0 | 40.0 |
| Small battery, one charger slot | 180.75 | 72.9% | 15.1% | 0.77 | 12.4 | 191.0 | 7.9 | 140.0 | 8.7 |
| Small battery, two slots | 213.75 | 83.5% | 17.8% | 0.75 | 10.7 | 135.1 | 9.0 | 44.0 | 3.8 |

Times are average robot-seconds per observation window in mutually exclusive state categories. Station time includes traveling to a staging bay for scheduled access. Staging contention counts failed parking/staging or blockage by a relocating or staged robot. Successful parking travel is separate. The queue can overlap those categories. See the [definitions](../../docs/CAPACITY.md).

* **Access and clearance interact.** Scheduling alone cost 75 deliveries/h versus guard only. A waiting robot can occupy an endpoint another robot needs. Clearance alone gave −3/h (−9.79 to 3.79). The combined policy allowed departures to clear the approach. In that configuration pickup and delivery averaged 102.7 and 101.8 active seconds, and 245.0 and 249.6 access-delay robot-seconds respectively.
* **Capacity and placement are separate constraints.** Doubling both server counts without moving the berths raised throughput by 33.75/h (23.56 to 43.94). Backlog still grew 60.75/h. Moving the two berth rows from y = 3 and 9 m to y = 5 and 7 m at fixed capacity cost 32.25/h (−55.57 to −8.93). Concentrating access increased route conflicts. The four designated staging locations cost 12.75/h (−18.97 to −6.53) relative to the combined policy. They add detours and delay eligibility while relocating.
* **Charging sensitivity.** Only the last two rows use 70 Wh and 1 Wh/s charging. With the same two physical charger locations, increasing available slots from one to two cut charging contention by 96 robot-seconds and gained 33/h (27.23 to 38.77). Ordinary trials use 1,000 Wh to isolate workstation congestion.

## Phase 5 wide-aisle regression

The original three circular differential-drive robots still have six zero-handling orders and 30 seconds. There are no declared service pools. Both order endpoints are shared by every task. R0 picked at 10 s, yielded to R2 at 12 s, and remained blocked at the horizon. R1 returned to the pickup and entered a cycle with R2 at 20 s. Increasing available width permitted a different arrival sequence without creating another pickup or delivery location.

| Width | Phase 5 | Guard only | Schedule only | Clear only | Combined | Recovery attempts, Phase 5 → combined |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.85 m | 2 | 2 | 1 | 2 | 2 | 3 → 0 |
| 2.40 m | 1 | 1 | 1 | 2 | 2 | 5 → 1 |

The wide-aisle improvement came from clearance. Scheduling also reduced recovery activity. Four orders still remained, and scheduling by itself made the narrow case worse. These deterministic controls have no replication interval.

## Fleet scaling

![Fleet size and throughput by floor density](fleet.svg)

Each configuration used ten paired seeds, 18 requests/min, 75 seconds and the same job geometry translated relative to the floor center. Low density uses a 32 m square and 2.6 m spawn pitch. High density uses a 16 m square and 1.15 m pitch. Starts are deterministic prefixes within each floor. The two layouts also differ in edge clearance and approach distances. They are separate stress tests. The rate column scales short counts to an hour. One delivery in one run is 48/h.

| Robots | Sparse deliveries/h, old → combined | Dense deliveries/h, old → combined | Sparse ms/tick, combined | Dense ms/tick, combined | Dense peak RSS, mean MiB |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 148.8 → 144.0 | 144.0 → 105.6 | 1.2 | 1.2 | 50.6 |
| 16 | 100.8 → 100.8 | 100.8 → 52.8 | 3.0 | 2.3 | 52.1 |
| 32 | 110.4 → 96.0 | 14.4 → 28.8 | 4.1 | 3.1 | 54.5 |
| 64 | 86.4 → 72.0 | 0 → 0 | 6.4 | 6.1 | 60.4 |
| 100 | 81.6 → 24.0 | 0 → 0 | 8.2 | 13.9 | 70.6 |

All sizes ran. At 100 on the sparse floor, the combined policy regressed by 57.6/h (−89.15 to −26.05). On the dense floor both policies delivered zero at 64 and 100. At 100 the combined run averaged 10.5 robots waiting for station access. Holding capacity through approach can serialize long blocked routes. Additional idle robots also occupy the paths. The trials do not isolate these effects from one another. Admission cannot solve the lack of passing space. A short simulation with low tick time can still make no operational progress.

## Audit and profiling

Of 490 trials, 21 of 172 archived controls flagged padded-envelope contact over 37 simulation ticks. Subdivision counts in the CSV represent overlapping time slices, not independent crashes. The driver replayed each flagged trial with separate unpadded-body audits and asserted identical events and deliveries. No unpadded overlaps were detected. All 318 current runs passed the padded audit. The minimum recorded padded gap among them was about 0.14 mm. These are simulated bounds, not certification.

The seed-7 pilot reproduced a 0.75 m recovery offset equal to the sum of two perpendicular padded half-extents. Reconstructing nominally identical headings modulo 2π changed contact into a sub-nanometer gap and back. The updated finite engine rejects separation ≤ 10⁻⁸ m at broad-phase lookup and in temporal testing. This changes retreat choices even in cases without audit flags. The guard-only arm includes cache changes, which passed the unchanged-trace check. Most of the historical throughput gap cannot be attributed to scheduling.

The [serial profile](profile.csv) uses the 16-robot Phase 5 fixture with three fresh process pairs and a separate cProfile pair. Median time fell from **13.47 to 8.61 ms/tick** (36%). Median peak RSS increased from 50.47 to 54.39 MiB. Core frames and events matched byte for byte after removing new blocker metadata. The unprofiled scale timings above ran with concurrent processes and include different policies, so use this serial profile to assess implementation cost.

| Inclusive cost over 45 simulated seconds | Phase 5 ms | Updated ms |
| --- | ---: | ---: |
| Polygon sweep construction | 472.8 | 163.6 |
| Static segment checks | 228.3 | 148.6 |
| Planner queries | 245.5 | 159.4 |
| Energy estimates | 322.3 | 190.6 |
| Reservation admission | 423.1 | 192.2 |
| Clearance audit | 143.4 | 121.6 |
| Sampling | 15.3 | 15.0 |

Inclusive costs overlap. Actual segment checks stayed at 1,790, reservations at 227 and audit calls at 225. Immutable sweeps were constructed 3,123 versus 7,826 times. Static budget reuse reduced planner calls from 8,359 to 1,315. The raw replay frames grew from 666,318 to 677,915 JSON bytes with blocker metadata. Median encoding took 11.8 versus 12.4 ms per run. Encoding is outside tick timing.

## Reproduction

From a checkout with commit b6d7a17 in its history, use the [existing Python environment](../../README.md). The scripts use the standard library and project dependencies. The full benchmark overwrites the generated data in this directory.

```sh
cd backend
.venv/bin/python -m pytest -q
.venv/bin/python capacity_profile.py
.venv/bin/python capacity_benchmark.py --workers 6
.venv/bin/python capacity_report.py
```

[Trial generator and driver](../../backend/capacity_benchmark.py) · [Profile and trace comparison](../../backend/capacity_profile.py) · [Analysis and chart code](../../backend/capacity_report.py)

| Experiment | Runs | Stations | Per-second history, gzipped CSV |
| --- | --- | --- | --- |
| Demand | [210](demand.csv) | [Resources](demand_resources.csv) | [History](demand_series.csv.gz) |
| Workstations and charging | [70](stations.csv) | [Resources](stations_resources.csv) | [History](stations_series.csv.gz) |
| Aisles | [10](aisle.csv) | [Resources](aisle_resources.csv) | [History](aisle_series.csv.gz) |
| Scale | [200](fleet.csv) | [Resources](fleet_resources.csv) | [History](fleet_series.csv.gz) |

The driver draws the explicit Poisson order list before adding drain, then feeds matched inputs to fresh processes. Seeds are 7, 42, 101, 137, 211, 307, 401, 503, 601 and 709. Seed 7 was also used to debug the pilot. Demand and scale use 0.55 × 0.75 m differential robots, maximum speed 1.3 m/s, 8% speed uncertainty, two samples/s, no mechanical failures, no rush jobs and the standard timed safety bounds. Aisles preserve the Phase 5 fixture. Clocks, speed realizations and positions may diverge after policies make different decisions.

The [estimates](estimates.csv) give n, mean, sample SD and approximate two-sided 95% Student intervals across independent seed runs. A populated minus column indicates paired within-seed differences. The same seeds recur across treatments. Demand 6 includes the policy arms from stations split1. Confidence bars are clipped to possible display ranges in the curves. CSV intervals are untruncated. Missing duration or time-to-clear values are excluded and retain their own n. Intervals are exploratory, particularly for bounded outcomes with zeros, censored data and multiple comparisons. The 4/min and 5/min arms were added after inspecting the first sweep. None of these trials proves steady state.

## Next decision

Keep scheduling optional. First test an approach grant with bounded expiry and an explicit exit reservation against the 100-robot sparse regression. Investigate idle fleet placement separately from active fleet size. Then extend replications near four arrivals/minute, track unfinished work through longer drains and validate against an independently selected seed set before recommending a capacity. Phase 6 remains out of scope.

## Release checks

124 backend tests and four frontend tests passed. The production build and a Chrome walkthrough of scheduling, clearance, playback, station totals and CSV download also passed. The 267,300 per-second rows reconcile released and delivered orders. All station delay totals reconcile with their run-level mean queues. The first 150 demand and 50 station runs repeated with identical non-performance results when the experiment matrix was expanded. The release retains the phase-5 control commit in Git history.
