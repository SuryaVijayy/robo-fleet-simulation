# Phase 6 engineering report

**Recommendation.** Use designated forecast parking when idle vehicles obstruct through routes and safe off-route bays exist. Retain scheduled access with clear parking as the experimental reference. Keep the new policies opt-in. The combined policy reduced throughput at moderate and overloaded demand. No tested policy solved dense fleet gridlock.

## Paired operational outcomes

Throughput is deliveries per simulated hour during observation. Intervals cover the mean within-seed change. Completion includes drain for orders released during observation.

| Scenario and change | Reference | Policy | Difference with 95% interval | Completion, reference → policy |
| --- | ---: | ---: | ---: | ---: |
| Low, combined | 68.25 | 68.25 | 0 [0, 0] | 100% → 100% |
| Moderate, combined | 232.50 | 221.25 | −11.25 [−16.46, −6.04] | 100% → 100% |
| Moderate, fixed expiry | 232.50 | 158.25 | −74.25 [−97.35, −51.15] | 100% → 84.5% |
| Moderate, ETA | 232.50 | 203.25 | −29.25 [−66.11, 7.61] | 100% → 94.1% |
| Moderate, progress | 232.50 | 219.75 | −12.75 [−20.36, −5.14] | 100% → 100% |
| Overload, combined | 261.75 | 227.25 | −34.50 [−49.29, −19.71] | 40.3% → 37.9% |
| Idle interference, parking alone | 126.00 | 212.25 | +86.25 [23.62, 148.88] | 49.6% → 100% |
| Idle interference, combined | 126.00 | 209.25 | +83.25 [20.41, 146.09] | 49.6% → 100% |
| Mixed stress, combined | 167.25 | 185.25 | +18.00 [−15.57, 51.57] | 64.0% → 87.0% |

### What changed

**Idle interference.** With three additional robots starting across the transport corridor, forecast parking reduced routing delay from 241.7 to 40.0 robot-seconds and starvation events from 10.8 to 2.5 per run. All ten parking runs cleared by the cutoff, up from three. Energy per delivery fell from 22.83 to 16.16 Wh on average. The cost was more planning and motion. Replans rose from 50.3 to 84.4, time per tick from 0.70 to 1.01 ms. Recovery attempts fell from 13.7 to 3.6 but the mean fraction succeeding fell from 67% to 6%. Residual obstructions remain difficult. Activation alone gained 42 deliveries/h with interval [−32.52, 116.52]. The stronger evidence favors moving obstructions.

**Access.** Fixed eight-second leases reduced empty grant time from 662.7 to 542.4 berth-seconds, yet expired 86.1 times and changed owners 41 times per run. Productive service fell from 187.2 to 125.9 berth-seconds. A lease can end on an occupied approach while the physical sweep must remain protected. Short leases create repeated competition. Progress renewal limited expirations to 1.6 and retained full completion, but workstation delay still increased from 164.8 to 271.7 robot-seconds. These variants include aging and exit holds, so their individual contributions remain uncertain.

**Dispatch and routing.** Weighted matching alone preserved moderate throughput on average. Rotation also averaged 232.5 and urgency 231.75. Both traffic and reservation routing averaged 197.25, with wide difference intervals [−89.49, 18.99]. Traffic raised routing delay from 12.3 to 73.3 robot-seconds. The simple sweep forecast can overprice a path that clears in time. Combining these policies gave mean fulfillment of 92.8 s versus 74.3 s, P95 of 176.4 s versus 110.4 s and on-time completion of 82.1% versus 92.1%. Matching search averaged 0.75 ms total per combined run, excluding eligibility and cost evaluation. No benchmark timeout occurred. A forced zero budget exercises fallback in tests.

**Demand and charging.** Low-demand combined P95 rose from 37.4 to 42.0 s even at equal throughput. Neither overloaded arm cleared. Backlog grew at 478.5 and 513 orders/h respectively. The lower combined mean for finished orders (375 vs 414 s) excludes more unfinished orders. In mixed stress, predictive charging alone averaged 169.5 deliveries/h, a change of +2.25 [−3.97, 8.47]. The combined policy raised on-time completion from 9.8% to 19.4%, but only two runs per arm cleared. The mixed intervention cannot isolate the effects of drive type, fault and spike. Test forecast calibration and separate these stresses before deploying.

## Density stress

Mean deliveries/h extrapolated from 75 seconds, reference → combined. No warm-up or drain in these short stress probes. The capacity generator holds start positions fixed across seeds using a deterministic coordinate ordering. Physical idle bodies remain present. No separate parking bays are supplied in this series.

| Robots | Sparse | Dense |
| ---: | ---: | ---: |
| 6 | 139.2 → 124.8 | 105.6 → 96.0 |
| 16 | 91.2 → 100.8 | 52.8 → 33.6 |
| 32 | 91.2 → 76.8 | 28.8 → 9.6 |
| 64 | 67.2 → 62.4 | 0 → 0 |
| 100 | 24.0 → 33.6 | 0 → 0 |

At 100 robots sparse completion was only 2.7% → 4.4%, with throughput difference interval [−4.88, 24.08]. Audited time per tick averaged 7.32 → 6.50 ms sparse and 11.21 → 12.94 ms dense. Reduced access queues in dense trials did not restore deliveries. Neither short-window rates nor a fast clock establish sustainable capacity.

## Protocol and reproducibility

From backend with the project environment active, run `python intelligence_benchmark.py` in a checkout with commit `96cbb6c` available. The [driver](../backend/intelligence_benchmark.py) uses git archive, verifies module origin in isolated interpreters, and runs six workers. Inspect [per-run measurements](../benchmarks/intelligence/runs.csv) and [paired estimates](../benchmarks/intelligence/paired.csv). Wall time includes initialization, simulation, observation hooks and independent audits. Excludes process launch and final aggregation. Concurrent load affects timing. All shared non-timing measurements reproduced on a second full run. The ten current-engine reference replays also matched archived moderate outcomes.

- 43 cells × ten independent seeds (7, 42, 101, 137, 211, 307, 401, 503, 601, 709). Each comparison shares explicit order stream, fleet, layout and seed. Different choices can consume different random draws. The control uses scheduled admission, clear parking, nearest dispatch, fixed charging and original coordination. The combined arm uses progress leases, weighted batches of eight, traffic routing, urgent coordination, predictive charging and dynamic activation (minimum two, maximum four or three for idle interference). Forecast parking is enabled where bays are provided.
- Operational cases use a 16 m square, three differential robots, two pairs of service points with one slot per pair, 1, 4 or 12 arrivals/minute, 120 s warm-up, 480 s observation and 300 s drain. Idle tests add three robots. Mixed stress moves stations centrally, adds an omni drive, limits batteries to 55 Wh, injects a fault at 240 s and adds ten rush jobs every three seconds starting at 220 s. Deadlines are release plus 120 s or 45 s for priority jobs, scored externally for the archive. Missing deliveries count against compliance.
- Completion, mean and nearest-rank P95 use the observation release cohort followed through drain. Latency is conditional on completion. Backlog includes warm-up work. Clearance is missing when censored. Access delay counts queued robot-seconds including staging. Empty grant time is sampled immediately before execution. Congestion, resource utilization and service use observation only. Fleet utilization, energy per delivery, solver time, recovery, expiration events, replans and safety cover the entire run. Recovery rate divides successes by attempts, undefined without attempts. Pending attempts can lower this measure.
- Student t intervals use paired differences and only jointly defined values per metric. Check n, especially for latency, clearance and recovery. Estimates average per-run statistics. Intervals are exploratory, unadjusted for multiple comparisons and potentially unstable for rare events. No collisions were flagged across 430 audited runs. The smallest safety-envelope gap was 0.000223 m. This measures separation between swept envelopes with existing margins, and does not certify future safety.
- Regression tests cover grant expiry during protected motion, progress renewal, simultaneous contention, aging, reallocation, service and departure, corridor parking, battery limits, loaded ownership, charger staggering, detours, deadlines, timeout, weight scaling and deterministic replay. Run `python -m pytest -q` in backend. In frontend run `npm run build` and `node --experimental-strip-types --test tests/*.mjs`. See [policy guide](INTELLIGENCE.md) for decision variables, assumptions and known failure modes.
