# Phase 6 policy design before implementation

All policies use the existing single writer, finite motion profiles, static floor, swept admission, braking constraints and audit. Retain historical defaults. Each row identifies the decision, objective, constraints, algorithm, alternative and validation risk.

| Gate and problem | Decision and score | Constraints, alternative and test |
| --- | --- | --- |
| 6.1 Empty reserved stations | Rank approach requests by predicted travel less waiting credit. Compare fixed, ETA and progress leases with cooldown. | Preserve exact berth, capacity, active service and physical exit reservations. Permanent grants can starve a queue. Test blocked expiry and slow progress. Aging cannot guarantee service through an obstruction. |
| 6.2 Idle interference | Activate a bounded number from outstanding demand. Rank candidate bays by demand proximity, occupied approaches and travel. | Use feasible direct primitives and charger reserve. A full parking assignment costs more per tick. Check parked occupancy and wake-up. Bays can be unreachable. |
| 6.3 Repeated congestion | Compare cached connectors with bounded lateral detours using length, time, energy, current sweeps, queues and decayed historical blockage. | Require feasible headings, rescore only at decision points and commit a bypass. Exhaustive space-time search is more expensive. Test a blocked straight segment. Local predictions can be stale. |
| 6.4 Assignment | Binary robot–order pairs, maximum cardinality then minimum weighted estimated cost across queued priorities. | One eligible edge per robot and job. Reuse integral min-cost flow instead of a general MIP. Bound work and elapsed time, test feasible greedy fallback. Exact only for the cost matrix. |
| 6.5 Charging | Choose charger by travel plus predicted backlog. Stagger discretionary requests against minimum availability and released demand. | Emergency charging overrides availability. Never transfer cargo. Test low energy, simultaneous requests and requeue. Future orders and repairs remain uncertain. |
| 6.6 Coordination | Compare existing aged priority with loaded/deadline priority and rotating priority for contention. | Preserve recovery commitments and all validation. Continuous heterogeneous motion makes discrete CBS and velocity corrections poor direct fits. Test deterministic ordering. Priority may move delays elsewhere. |
| 6.7 Objectives | Normalize nonnegative weights for completion, latency, tail risk, deadlines, energy, congestion, availability and fairness. | Soft proxies cannot override feasibility. Test scaling and zero weights. Tail risk is a surrogate for P95. |
| 6.8–10 Evidence | Expose decisions in physical operations, replay and compare matched streams against 96cbb6c. | Verify build, deterministic tests, censored completion, confidence intervals and safety audit. Short density tests cannot prove capacity. |

## Operating the policies

Open [physical operations](http://127.0.0.1:5173/?mode=physical) with a finite drive. Station access and idle parking sit above Fleet intelligence. Edit JSON accepts the following fields in a physical layout. Replace example coordinates with non-service points reachable on your floor. Use explicit orders with absolute deadline seconds to study lateness. Omitted deadlines incur no lateness.

```json
{
  "access": {
    "admission": "progress", "lease_s": 8, "cooldown_s": 3, "aging": 0.5,
    "parking": "clear", "parking_positions": [[3, 1], [3, 11]],
    "staging": "designated", "waiting_positions": [[12, 1], [12, 11]]
  },
  "strategy": {
    "smart_parking": true, "dynamic": true, "minimum": 2, "maximum": 4,
    "routing": "traffic", "wait_price": 1, "energy_price": 0,
    "optimize": true, "batch_limit": 8, "solver_ms": 100,
    "predictive": true, "coordination": "urgent",
    "weights": {
      "throughput": 1, "latency": 1, "tail": 1, "deadline": 2,
      "energy": 0.5, "congestion": 1, "availability": 0.5, "fairness": 0.5
    }
  }
}
```

The UI comparison runs the current engine again with the same layout, orders or seeded generator, scheduled access, clear parking, nearest dispatch and fixed charging. The archived comparison lives in the [study](INTELLIGENCE_RESULTS.md). Select a robot and a considered order at replay time. Weighted dispatch reports eligible costs, raw factors and exclusions for evaluated edges. An idle robot outside the active set, an order outside the batch, and busy robots have no candidate evaluation. The displayed assignment is for the whole round. A cheaper individual edge can lose to a better matching. Red heat is decayed observed blockage. Predicted wait is a route estimate. Grant rings use start-of-interval positions. Use `?decisions=true` for at most 20,000 decision records or `?diagnostics=true` for full traces on POST /api/physical/simulate.

## Algorithm and failure boundaries

- **Access.** Arrival defers to service pools. Scheduled holds a pre-travel permit. Fixed, eta and progress choose compatible requests by ascending straight-line travel seconds minus aging times elapsed queue seconds, then ID. An ETA lease adds up to 120 seconds of static travel to the current berth including terminal orientation. Progress replaces the deadline after improving best distance by more than 0.1 m. Turns and detours can exhaust it. Expiration drops only the permit and applies cooldown. A vehicle can finish its already protected approach. It needs a permit again for service. Service requires actual arrival, orientation and pool ownership. Dynamic policies hold the exact exit for up to three seconds or until displacement exceeds 0.8 m. The timed table continues to own every actual departure sweep. Neither aging nor cooldown guarantees eventual service. Sorting and scanning Q requests against R grants costs O(Q log Q + QR) per admission pass.
- **Parking.** Bay lists discretize zones. Each point needs a static route from at least one start. At runtime a vehicle needs a direct feasible connector, energy to resume work and reach a charger, and successful swept admission. A feasible multileg route can still be missed. Idle clearance checks the footprint against straight origin-to-goal corridors. Rank by travel distance plus four times nearby traffic plus distance to nearest queued pickup or configured pickup proxy. No future order stream is read. Active size clamps busy plus queued work between configured bounds, retaining commitments and favoring idle units near demand. Parked robots retain footprints. Without spare bays, activation alone cannot clear a corridor.
- **Routing.** Legacy preserves the selected physical objective. Energy uses the energy lattice. Distance and time compare the base connector with up to two lateral offsets for legs over two metres. Traffic and reservation add estimated wait from nearby swept regions, current occupancy and queued approaches. Traffic adds blocked-position history decayed by 0.85 per second. Configurable wait and energy prices convert these to an additive score. A 0.25 preference for the base and cached choice until the planning state changes damp switching. Static geometry, acceleration, turns and load enter physical primitives. Forecasts can count a robot that leaves before arrival. No exact time-dependent shortest path is claimed.
- **Allocation.** Decision variables are binary eligible robot–order pairs with row and column sums at most one. Only available robots enter. Reject overloads, static planning failure and inadequate energy including onward charging reserve. Sort pending work by priority, release and ID, then bound the candidate prefix. Maximize matched count first. Minimize the sum of normalized weighted costs rounded to thousandths secondarily. Factors in backend/warehouse/physical/allocation.py include pickup time, static service completion, age, squared duration, predicted tardiness, priority, reserve energy, queue pressure per capacity, nearby blockage, battery fraction and completed jobs. Latency, P95, fairness, availability and throughput are proxies. The bipartite flow relaxation has integral solutions, so general integer programming adds no benefit here. Successive shortest augmenting paths cost O(F E log V) for F pairs, E edges and V vertices after matrix construction. Timeout applies to the flow search, excluding matrix construction. Stable greedy fallback respects feasibility but can lose cardinality. Exact search has zero gap for the rounded matrix only. Fallback gap is unknown. A wall-time cutoff can change replay near timeout. No joint trajectory or future assignment optimum follows.
- **Charging.** Rank reachable pools by travel plus current queued and granted energy deficits divided by charge rates and capacity. Actual berth selection stays in the existing pool controller. Discretionary top-ups consider queued demand, up to ten potential job needs, state of charge and minimum availability. They can overlap above that floor. Hard low-battery requests, faults and blocked docks can reduce availability below target. Before pickup, stationary infeasible work can return to the queue. Loaded work stays with the carrier. Future failures, arrival times and travel conflicts are unknown.
- **Coordination.** Rotate cycles the preferred robot. Urgent favors earlier deadlines and loaded robots. Waiting credit and recovery leaders affect both. Existing commitments, sequential admission, timed envelopes and independent audits remain in force. A discrete conflict tree would need continuous transition and braking conflicts. Local velocity adjustments would require revalidating every committed sweep. Neither was added. Priority changes cannot solve physically blocked layouts.
