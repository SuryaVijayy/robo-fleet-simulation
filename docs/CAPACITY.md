# Workstation access and operational measurement

[Benchmark report](../benchmarks/capacity/README.md) · [Physical motion model](KINEMATICS.md) · [Example input](../benchmarks/capacity/example.json)

## Using the controls

In [Physical warehouse](http://127.0.0.1:5173/?mode=physical), select a finite drive, set Station access to Scheduled and Idle parking to Clear berth, then simulate. The run results show open orders and queues at the playback cursor. Expand Station totals to see whole-run utilization, delays and CSV downloads. Use Edit JSON or import the example to define bays. The access object accepts these fields.

```json
{
  "access": {
    "admission": "scheduled",
    "staging": "designated",
    "waiting_positions": [[3, 1], [3, 11], [12, 1], [12, 11]],
    "parking": "designated",
    "parking_positions": [[2, 2], [13, 2], [13, 10]]
  }
}
```

The example positions are in meters and require a compatible layout. They must be distinct and away from named service points, chargers and explicitly specified order endpoints. Fitting the center in free floor does not guarantee maneuver feasibility. Each move also needs a valid connector, energy reserve, rotation, closure and dynamic sweep checks. No pose is teleported. A failed clearance attempt leaves the real robot in place and records a blocked state. Bays should be placed within line of sight of the associated approaches. Waiting and parking positions are shared by the fleet.

## Access rules

* Default arrival admission, hold staging and stay parking preserve the previous resource rules. The numerical guard applies to all finite motion. All-ideal layouts continue to use their original engine. Named policies require a finite drive.
* Scheduled requests enter a deterministic queue before approaching a pickup or delivery. Previously queued requests retain their order. Simultaneous requests prefer shorter Euclidean approach, then robot ID. Resource capacity is shared across all cells of a service group, with at most one grant per exact location. Unlisted job coordinates act as individual one-slot stations. The chosen order location stays fixed. A busy location, active relocation or committed recovery can be skipped to admit another compatible request. A grant lasts through travel and handling. Completion or failure releases it. A blocked approach can tie up a grant indefinitely.
* Hold keeps an unadmitted robot in place unless it must clear a port under the chosen parking policy. Designated staging tries the nearest waiting point to the target first, then approaches it using a feasible direct primitive. Failed staging is retried. Scheduled waiting and relocation states do not create wait-for cycles on their own. A physically obstructing robot can still be moved for a different active robot's verified conflict. Charging grants remain separate.
* Stay leaves idle units where they finish. Clear probes lateral, forward and rearward endpoints 1.25 and 2 m away. Differential drives pivot or reverse as needed. Designated parking tries supplied points by distance. Relocation is triggered when an idle robot occupies a known port, including a charger. A newly assigned departing robot may still need ordinary traffic recovery. Neither guaranteed clearance nor starvation freedom is assumed.
* Admission gates are operational controls layered above the existing station pool. They do not supersede reservations. The geometry cache keys immutable shapes, exact coordinates, headings and margin mode. The per-engine budget cache keys profile, pose, both job locations and yaw targets, payload, service durations and remainder, cargo state, objective and dock. It excludes order identifiers and timestamps. Dynamic occupancy, closures, interruption and battery checks are evaluated at execution.

## Accounting

Finite runs return a top-level capacity object with summary, stations and series. The command line saves these results in JSON plus stations.csv and series.csv when data is present. For example, from backend run the following command.

```sh
.venv/bin/python -m warehouse.physical ../benchmarks/capacity/example.json /tmp/warehouse-access --diagnostics
```

The interactive summary covers the full horizon. The benchmark uses the same read-only observer with explicit warm-up and drain boundaries. For archived runs it captures preferred blocker IDs from the engine after each decision. No planner or grant state is modified by the observer.

* Each row describes one operational interval. Released minus delivered gives the backlog including assigned work. Unassigned counts the central dispatch queue at the decision boundary. Throughput is deliveries in the observation window divided by observation hours. Growth is end backlog minus starting backlog divided by those hours. A stage finished during an interval is counted in that interval, including service completing exactly at its end.
* The release cohort uses the half-open interval from warm-up end to arrival cutoff. Completion divides its delivered orders through drain by all its releases. Fulfillment is delivery time minus release. P95 uses nearest rank. No releases gives undefined completion. No completions gives undefined mean and P95. Clear time starts at cutoff and ends at the first empty sampled backlog, with zero if already empty. Only interpret it as time-to-clear when arrivals cease. Unfinished drains are censored and stored as blank.
* Station arrivals count distinct order stages reaching on-site queue or service, including zero-duration completions. Visits count completed stages. Handling time counts loading and unloading states at one-second resolution. Utilization divides that time by station capacity times observation seconds. Travel and reserved-but-empty time do not count as busy. For a fractional failure the operational state is sampled at decision boundaries. The reliability-free benchmark avoids partial handling intervals.
* Access queue counts robots explicitly awaiting a grant, in a service queue or waiting for an occupied target. Access delay integrates that count in robot-seconds. A scheduled waiter can also be executing a relocation. Mean queue is delay divided by elapsed seconds. Peak is the maximum sampled queue. The series reports aggregate queues each second. Station rows report per-location or grouped resource totals.
* Congestion categories give one primary cause per robot-second. Charging includes grant waits, blocked charger routes or blockage by charging traffic. Staging includes denied relocations and blockage by staged or relocating traffic. Recovery counts yielding and held escapes. Workstation includes explicit waits, staged or staging robots and blockage at a requested location. Routing is residual blocked travel and can include planner or reserve failures. Mixed conflicts use the first matching category in the observer. These labels are diagnostic proxies. They are separate from the legacy congestion metric and from logical queue length.
* CSV collisions count possible overlapping padded-envelope slices, including repeated subdivisions. Flag ticks count affected seconds. Body flags are additional unpadded audit results obtained on flagged trajectories. No physical collision is inferred from a margin warning alone.
