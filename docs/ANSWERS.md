# Owner answer guide

Use [the exercises and questions](MASTERY.md) first. A strong answer separates observations, inference and a decision rule.

## Investigation notes

1. **Paused shift.** At 5999 R000's attempted route to (1,1) conflicts with R004 and has no predicted blocker expiry. R004 depends on R002. R002 waits for charger admission while R000 is attempting access. R001 depends on R000. A movement-only graph omits the resource edge that can close this chain. Inspect Pool.grants and queue history to confirm ownership over time. Do not infer no standstill from zero movement cycles. Compare approaches and queue staging before buying capacity.
2. **Permission.** Zone 1 contains R004 at (14,6). R001 holds O0001 upstream. The gate checks physical occupancy even with an empty owner table. The ordinary wait counter tracks blocked movement states. Count intersection_wait robot-seconds separately. A shorter grant cannot move a parked robot. Relocate parking in a matched scenario and check audit events and deadlines.
3. **Winner.** The higher-rate proposal gains 66.67/h [21.32,112.02] but fails in three of six replications. Baseline fails in four. The hard clearance target is violated. Report both failures and withhold sign-off. A different target requires a new predeclared evaluation.
4. **Savings.** Four manual trials have no defined cost/order. Only two pairs contribute. Filter by seed with both values present, subtract within each pair and average. The resulting −$2.795 interval spans −$34.217 to +$28.627. Zero completions cannot have a zero unit cost. Present completion and investment first.
5. **Study.** The parent terminates active subprocesses and keeps published .result files. Resume reconstructs pending work from input and revision. A changed revision needs a fresh batch. Retrying failed trials is distinct from filling missing trials. A failed process is an execution outcome, not a zero-throughput simulation.

## Interview answers

1. Overview posts a Design, FastAPI builds a layout, the editor validates it and requests a simulation. Python advances time, audits and returns frames. Canvas replays them. Playback speed does not change model demand.
2. Installed capital, admitted assignments and loaded translation are different counts. An active robot can be servicing, waiting or travelling empty. Inactive units still take space.
3. Each unit cardinal move can remove at most one unit of Manhattan distance. A unit-cost diagonal from (0,0) to (1,1) would cost one while the heuristic predicts two.
4. Check the assigned goal and energy reserve. Inspect the first desired leg and blocker's expiry. Then inspect access leases, charger grants and the full physical exit. An empty station can have reserved capacity or a blocked entrance.
5. Hold geometry and safety checks fixed. Compare paired seeds with corridor parking versus a separate apron. Track throughput, blocked seconds, unfinished orders, intervention costs and independent audit hits. Stop on an audit violation.
6. 80% completed and 70% on time. Observation duration and departures within it are missing. Drain completions and warm-up orders can change the counts.
7. A $60/h design completing 120/h costs $0.50 each. A $50/h design at 80/h costs $0.625. Use the same time window, check unmet demand and confirm the added purchases generate enough incremental cash.
8. FIFO is interpretable but can delay urgent work. Nearest economizes empty travel but can starve distant work. Batch matching coordinates the current set at greater compute cost. Include urgency in the matrix or a service rule, then compare tail delay by priority, starvation and solver time. A minimum matrix cost cannot guarantee deadline attainment.
9. The paired change is +6.56/h [−20.77,33.90] over four seeds. Queue time and movement deadlocks rose. Demand was mostly unserved. Additional shifts, observed charging behavior, physical access tests and incremental contribution are needed. Multiplying the point estimate would hide uncertainty and model error.
10. Operations validates observed order traces, station timings and exception procedures. Engineering reconciles telemetry and reproduces faults. Qualified site safety personnel define independent controls and stop criteria. Finance checks actual purchases, labor, utilization and sensitivity. A program owner records dependencies, acceptance thresholds, rollback and approvals. Model checks alone cannot authorize deployment.
11. Independent seeds sample variability. Matching compares two alternatives under related realizations to reduce noise. A holdout is untouched during selection. Retuning after seeing holdouts turns them into development evidence. Freeze and evaluate on fresh data.
12. State that no tested configuration passed, name binding requirements, show failed seeds and retain baseline and rejected alternatives. Test whether an operator can identify the violated requirement, avoid recommending a failed design and export supporting evidence.
