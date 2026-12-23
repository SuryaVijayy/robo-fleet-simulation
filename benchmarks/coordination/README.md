# Phase 4 coordination reliability

[Scaling, resolution and longer-run CSV](comparison.csv) · [Aisle controls CSV](aisles_comparison.csv) · [Three-robot input](open_cluster.json)

## Reproduction and root cause

The original user export was unavailable. The fixture reconstructs the open-floor failure with three rectangular robots, no barriers, fixed task endpoints and seed 371. Nearest dispatch assigns each robot its local pickup. C delivers on second 2 and parks between A and B's approaches. The other two keep trying to pass. A alternates between (7.50, 2.25) and (8.25, 2.25) for the last 30 seconds. B revisits five positions. A and B make 77 motion-planning requests. All 108 conflicting movement proposals from those robots identify C as a blocker. Static path searches succeed throughout. The observed blocker in this reproduction is parked after completing a delivery. Its status in the original report remains unverified.

The previous controller recomputed a static route for nearly every move and selected a new local detour after three blocked ticks. Taking a detour reset the wait counter without proving progress toward the waypoint. An idle robot yielded only when close to a task endpoint. C occupied both approaches without waiting for anyone, leaving no cycle for the detector. For moving obstacles the old graph picked one blocker from every attempted direction and ignored reservation expiration. This could report a cycle during motion that would clear on its own. Every candidate also compared its conservative sweep against every robot's region.

## Changes

- Remember a robot's waypoint list until it reaches the waypoint, changes target, sidesteps or fails. Use shorter forward strides and progress-making local detours. Back off after a static planning failure. The trigger follows task progress and recurring physical positions, so stepping away and back does not clear the episode.
- Build dependencies from rejected preferred motion and retain all its conflicting owners. Keep naturally expiring sweeps separate when the destination footprint will clear the proposed path. Detect strongly connected persistent groups and track starvation independently. A completed robot can therefore still trigger recovery as an obstruction.
- Age waiting priorities and give the recovery leader temporary precedence. Commit one escape trajectory for a stationary blocker with enough energy, then have it hold the escape pose while the leader advances. Retain unaffected plans. Leave moving and failed robots in their existing reservations. Limit each robot, goal and task stage to three attempts with a five-second cooldown and a 14-second lease. A recovery path takes at most eight simulated seconds. An attempt succeeds when the leader advances by more than 0.75 m toward its goal or changes its task waypoint after making progress. Failures, timeouts and pending attempts are accounted for separately.
- Allow holonomic backward travel and heading-preserving translation when an otherwise necessary rotation blocks the move. Check the swept polygon of the orientation actually used. Shorter moves reserve shorter sweeps. The mutable spatial index screens out distant shapes before exact intersection. Every accepted move still checks walls, zones, closures, footprints, turn envelope if applicable, and all nearby active sweeps. Failed robots retain the stopped footprint. A committed escape cannot be replaced by an overlapping move.

A joint full-horizon plan could find coordinated exchanges in tighter spaces. This implementation uses sequential, atomic reservation updates and one yielding robot per disjoint group. It reserves the escape sweep and parked pose for the lease rather than reserving an entire aisle. It can miss coordinated retreats that require several robots to move. Conservative full sweeps can still serialize safely time-separated motions. This also protects a robot that stops partway along an edge. Alternating priorities alone cannot clear a stationary blocker and a retry alone cannot resolve repeated geometry.

## Matched benchmark

The before revision is 23dd0bc, whose diagnostic changes leave Phase 4 planning decisions intact. The 45-second cases use the published Phase 4 layouts, first N robot starts, speed and reliability profiles, demand pools, seed 42 and the same station placement. The resolution pair repeats 0.50 m and 1.25 m at 16 robots. The longer cases reuse the layouts for 180 seconds with seeds 7, 42 and 101 at 16 and 32 robots. The aisle CSV repeats all 12 original aisle configurations. Each measurement runs in a fresh process with the independent geometric sweep audit enabled.

| Scenario | Deliveries before → after | Orders/hour | P95 seconds | Replans | Blocked robot-seconds | Wall ms/tick |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Open cluster | 1 → 3 | 85.7 → 257.1 | 2 → 25 | 78 → 4 | 54 → 27 | 0.85 → 0.53 |
| 16 robots, 0.75 m | 3 → 5 | 240 → 400 | 26 → 34 | 432 → 51 | 309 → 317 | 6.48 → 8.17 |
| 32 robots, 0.75 m | 3 → 4 | 240 → 320 | 19 → 26 | 574 → 67 | 458 → 423 | 12.46 → 10.62 |
| 64 robots, 0.75 m | 1 → 1 | 80 → 80 | 25 → 21 | 651 → 66 | 544 → 600 | 16.57 → 15.53 |
| 100 robots, 0.75 m | 0 → 0 | 0 → 0 | — | 691 → 72 | 655 → 646 | 24.22 → 20.06 |

P95 covers delivered orders only. The cluster's baseline percentile is C's two-second order. The two recovered orders take 16 and 25 seconds, explaining the increased observed P95. Blocked robot-seconds now include periods spent holding an escape pose. Hours normalize an observed finite window, and CPU times include geometry checks and audit overhead.

| 180-second runs | Deliveries | Livelock episodes | Replans | Blocked robot-seconds | Mean ms/tick | Successful recovery attempts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 robots × 3 seeds | 10 → 23 | 27 → 5 | 7,095 → 478 | 6,419 → 6,336 | 15.87 → 13.38 | 34 / 210 |
| 32 robots × 3 seeds | 5 → 20 | 36 → 18 | 13,590 → 656 | 12,679 → 12,356 | 33.90 → 29.22 | 68 / 447 |

There were zero observed collisions in all 50 before/after runs and aisle controls. Online detected cycles fell in the longer samples (66 → 51 and 164 → 106) but rose at 100 robots (3 → 10). The detector changed, so these counts are reported as identified episodes under each revision's rules. Livelock uses the same offline recurrence rule on both traces. It counts a return to a previously visited quantized position after six seconds without at least 0.12 m of net approach, once per period of stalled progress. Baseline recovery rates are blank because the Phase 4 implementation did not record bounded maneuvers. The new success denominator includes failed and pending attempts. Short aisle results include both wins and regressions. Three small robots in the narrowest aisle deliver 1 → 2, while one small robot in the widest aisle delivers 2 → 1. The 100-robot case and physically impassable aisle configurations remain unresolved.

## Run the tools

From the repository root, extract the baseline outside the working checkout. From backend, run the paired benchmark using that extracted backend and a scratch directory. Add the aisle switch to regenerate the second CSV.

```sh
mkdir -p /tmp/robo-coord-baseline /tmp/robo-coord-inputs
git archive 23dd0bc backend | tar -xf - -C /tmp/robo-coord-baseline
cd backend
python coordination_benchmark.py /tmp/robo-coord-baseline/backend /tmp/robo-coord-inputs
python coordination_benchmark.py /tmp/robo-coord-baseline/backend /tmp/robo-coord-inputs --aisles
python -m warehouse.physical ../benchmarks/coordination/open_cluster.json /tmp/robo-coord-diagnostics --diagnostics
```

The diagnostic JSON includes positions and headings, desired approaches, cached and newly planned routes, blocking owners with overlap and expiration times, consecutive waits, task status, classifications, repeated-position indicators, and creation, expiration, invalidation and recovery events. The API enables the same journal with POST /api/physical/simulate?diagnostics=true. A budget cutoff and a sampled route failure are separate outcomes. A failed sampled search does not establish that the true continuous configuration space is disconnected.

The automated suite includes failure invalidation and actual stopped poses, legitimate extended waits, three-robot recovery and deterministic replay, inward-facing impassable corridors, idle corridor blockers, oscillation, multiple dependencies and broad-phase equivalence against exhaustive pair checks.
