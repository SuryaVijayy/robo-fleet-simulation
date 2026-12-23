# Phase 3 | Operating model and architecture

## Running an experiment

Follow the [project setup](../README.md) and open [Operations](http://127.0.0.1:5173/?mode=operations). The existing fleet and single-robot views remain separate. Select a robot and edit its profile to set battery, payload, motion, reliability and dimensional metadata. Configure sets demand, fleet size, scenario seed, duration, charge threshold and policy. The JSON editor exposes the complete scenario including manual orders, closures and service bays. Paste the [benchmark example](../benchmarks/operations_example.json) there. Manual orders take precedence over the generator. Set orders to null for stochastic demand.

The browser loads a complete simulation. Start, pause and scrub control playback. Each display interval shows the state during that second and metrics through its end, including the first second at the start. Select Batch for a comparison across fleet sizes and policies on the same seeds. Reducing the fleet keeps the first robots. Additional robots receive the first model and full charge on deterministic free floor cells. For more controlled placement specify explicit rosters through the API or CLI.

From backend with the virtual environment active, run a saved input without HTTP, React or a browser.

```sh
python -m warehouse.operations ../benchmarks/operations_example.json results/example
python -m warehouse.operations ../benchmarks/operations_batch.json results/comparison --batch
python operations_benchmark.py
```

The first two commands write results.json and CSV files. Single runs include metrics, ticks and events. Batches include rows per seed and summary rows per metric. Choose a new folder to retain previous files. The last command regenerates the benchmark files. To rerun a downloaded result, save its inputs object as the new input document.

POST /api/operations/simulate accepts a Scenario. POST /api/operations/batch takes a scenarios object keyed by experiment name and a list of distinct integer seeds. The interactive batch limit is 500,000 robot-seconds. Python batch execution is serial. Schema limits are 1–100 robots, 1–1,000 seconds, 1–100 cells per axis, up to 1,000 orders, 12 scenarios and 100 seeds. An excessive generated workload produces an error rather than a silently truncated stream. See the local [API schema](http://127.0.0.1:8000/docs).

## Architecture

The headless modules under backend/warehouse/operations use Pydantic for input validation and the Python standard library for simulation. FastAPI is imported only by the API layer.

| Module | Contract |
| --- | --- |
| model | Units, profiles, resources, windows and validated scenarios |
| demand | Deterministic stream factory, arrivals, order attributes and move durations |
| routing | Directed graph, cached reverse distance maps, interval reservations and detour search |
| resources | Exclusive server grants, energy reserve calculations and operating-life clocks |
| engine | Owns mutable robots, orders, event order, assignments and trace |
| results | Computes metrics, runs serial replications and exports results |
| api and __main__ | HTTP and local file adapters |
| frontend/src/operations | Scenario editing, playback, Canvas layers, battery status and comparison tables |

All event times are integer simulated seconds. In interval [t,t+1), release scheduled work, repair due robots and process failures, perform dispatch, allocate chargers, then select actions in descending blocked-time order with stable robot ID ties. Parked robots may yield contested cells. Detect dependency cycles before advancing. Commit timed arrivals, energy changes and service completions at the interval boundary. Jobs completing instantaneously carry their actual dispatch tick. A recorded event cursor prevents future completions from appearing in earlier intervals. The run always ends at the specified horizon, including low-demand periods.

## Mathematical models

### Demand and paired random inputs

Within each segment the rate λ equals per_minute divided by 60 times every active spike multiplier. Draw exponential gaps with survival probability exp(−λt). Counts over a constant-rate interval of length h have Poisson mean and variance λh. Segment boundaries restart the exponential clock. A zero-rate interval generates no orders. Arrival times are binned into their containing seconds. Sample endpoints uniformly with replacement from configured lists or all open cells. Same-cell service is allowed. Priority is Bernoulli with rush_probability. Load and unload times use independent draws from inclusive integer ranges. Manual orders can specify arbitrary integer priority, release, payload and dwell times.

Streams are derived from the seed, purpose and, for robot processes, stable robot ID. Arrivals, locations, priorities, service, speed, operating life and repair have separate streams. A policy can change exposure and the number of draws consumed per robot. Identical seeds preserve the demand workload if demand and floor configuration are held fixed. Preserve the realized orders and Python version for long-term comparisons.

### Movement and collision model

For nominal speed v, variability a and length L per cell, draw a speed v times a uniform factor in [1−a,1+a] at each move attempt. Duration is max(1, ceil(L/speed)) seconds. This discretization caps movement at one cell per second. Width and length in meters are stored only. No physical turning radius, acceleration, continuous footprint, cross-aisle clearance or load-dependent motion is simulated.

A one_way pair [a,b] removes the reverse arc. Closures forbid new entries overlapping the configured interval, including arrival at its start. A robot already inside can leave. Static distances use reverse breadth-first search on the directed floor. A free distance-decreasing neighbor is preferred. Otherwise a local breadth-first detour searches up to approximately 512 cells. Only the first move is committed. Both endpoints remain exclusively reserved for the move duration. Reconsider blocked requests each tick. A failed robot releases its uncompleted destination and stays at the last committed origin. Other robots plan around the updated occupancy immediately.

This conservative model disallows same-interval following into vacated cells. A blocking cycle is identified using one stable distance-reducing blocker per waiting robot when each member has waited three seconds or more. Eight consecutive blocked seconds also trigger a stall event. Detours, waiting priority and idle yielding help but cannot guarantee progress. Resource dependencies can cause unrecognized gridlock. There is no global optimality guarantee.

### Assignment and resources

Process higher priorities first. Within priority, FIFO takes the longest-idle eligible robot for each request in release order. Nearest minimizes directed pickup distance per request. Batch applies Phase 2 minimum-cost maximum matching to the eligible pairs within that priority. The objective excludes future traffic, energy cost and service times. Orders retain their original release time after requeue. Ineligible pairs are logged once. Unassignable work remains outstanding.

Each service pool has distinct cells and simultaneous capacity at most the cell count. A robot must reach its designated cell, then wait for a shared service slot. Unlisted endpoints have only the physical occupancy restriction. A charging station grants a specific berth before travel. Capacity includes travel and charging. Waiting robots queue in place. Requests use arrival order with stable processing order for ties. Nearest reachable station distance, then queue and grant count, determines station choice. A berth can be physically blocked despite a grant.

### Energy, failures and repair

Energy units are Wh, with rates in Wh per simulated second. Multiply a power in watts by 1/3600 to convert. Dispatch checks payload and a conservative energy requirement. Add directed distances to pickup, delivery and the nearest reachable charger. Multiply by the worst-case quantized step duration and movement rate, then add load and unload dwell at the idle rate. Recheck the remaining route before every move. Each robot must initially be able to reach a charger. Completed moves debit the full interval cost at arrival. Interrupted and unfinished edges have no movement debit. Waiting and idle drain stop at the remaining feasibility reserve, an idealized low-power mode. Charging adds a fixed net rate up to capacity. Downtime draws no modeled energy.

Fixed charging requests a berth at or below threshold. Opportunity charging also uses unassigned time below the opportunity fraction. Both may seek a charge if a full pack makes queued work feasible. A static return reserve cannot ensure access through indefinite congestion. This is a simplified safeguard, not a battery management controller.

Operating life uses exponential draws of mean MTBF, rounded up to integer seconds. Zero disables random failure. Exposure includes assigned time and travel, excluding charging, unassigned idle and repair. Optional explicit failure ticks support fault injection. Repair takes at least one second and follows fixed MTTR, exponential mean MTTR or uniform [0.5,1.5] × MTTR before rounding up. No shared technicians or spare parts are modeled. Pre-pickup failure releases the task and resets partial loading. A loaded robot keeps custody, pauses any unloading and resumes after repair. Maintenance does not teleport cargo. Failed robots hold their committed location.

## Metric dictionary

All cumulative values are through elapsed simulated seconds T for R robots. Counts of time across a fleet are robot-seconds unless indicated. Empty samples and undefined ratios return null.

| Output | Definition |
| --- | --- |
| seconds, generated, completed | Elapsed simulated intervals, released orders, successful deliveries |
| outstanding, queued | Released minus delivered, and the unassigned subset |
| orders_per_hour | 3,600 × completed / T, a scaled observed rate |
| mean_s, median_s, p95_s | Delivery minus release among delivered jobs only. P95 uses sorted rank ceil(0.95n), starting at one |
| utilization | Assigned, operational robot-seconds divided by RT, including assigned waits |
| distance_m | Completed edges multiplied by cell length |
| energy_wh, wh_per_order | Positive battery debits across all robots, and this total divided by deliveries. Includes work in progress and idle consumption. Recharging is excluded |
| charge_queue, mean_charge_queue, peak_charge_queue | Current, time-average and peak counts waiting for charger grants |
| charge_wait_s, charging_s, service_wait_s | Intervals queued for a charger, actively charging or waiting for service capacity |
| failures, failures_per_operating_hour | Failure starts including injected faults, and starts × 3,600 divided by operating robot-seconds |
| downtime_s, availability | Failed robot-seconds including censored repairs, and 1 − downtime/(RT) |
| congestion_s | Blocked move and charger travel robot-seconds, including closures and energy-gated delays |
| collisions | Sum of overlapping robot pairs per reserved cell per interval. Reverse-edge swaps would overlap both cells |
| deadlocks, stalls | New detected cycle episodes and eight-second blockage events |
| wall_ms | Wall time from engine initialization through simulation, aggregation and input serialization. Excludes HTTP, CSV rendering and playback |

### Monte Carlo interpretation

Within each named scenario and metric, compute the arithmetic mean, sample standard deviation with denominator n−1 and two-sided 95% Student t interval mean ± critical value × SD / sqrt(n). Critical values use a rounded table through 30 degrees of freedom, capped at the conservative 30-df value thereafter. Only defined samples contribute. Fewer than two observations yield no interval. Intervals describe the mean across independent seeds under approximate normality. Comparisons reuse seeds but report marginal intervals, not paired significance tests. Completion-only latency can improve when hard orders never finish. Inspect backlog and availability alongside it.

## Known limitations and calibration

All numerical defaults are synthetic. Estimate rates from observed order histories, fit travel and service distributions by model and payload, and validate power, uptime and repair data before interpreting the output operationally. A homogeneous rate within windows ignores correlated arrivals. Reliability ignores wear and common-cause outages. Charging ignores efficiency, taper and degradation. Replay is precomputed, with no interactive mid-run control. Dense queues may starve. Very large maps and high arrival rates increase cached search work and memory. The trace scales with robots × duration. Future geometry work should replace the routing occupancy and duration interfaces while preserving the event and experiment contracts.
