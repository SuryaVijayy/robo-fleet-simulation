# Phase 3 engineering decisions

| Decision | Reason and consequence |
| --- | --- |
| Separate operational engine and API | Phase 2 closes a one-tick move immediately. Reusing that clock for a slower robot would release a destination too soon. Preserve prior endpoints, datasets and policy benchmarks. Reuse minimum-cost matching, CSV handling and Canvas drawing. |
| Discrete seconds and conservative two-cell holds | Easy to audit motion even during repairs. A long move consumes corridor capacity and may exaggerate blocking. Variable durations do not model continuous physics. |
| Reverse BFS plus bounded detours | Repeated pickup estimates are inexpensive on small grids. Each uncached map costs O(V+E). Cache up to 256 maps. A detour is local and cannot establish infeasibility. Reconsider waits after changes instead of executing stale future steps. |
| Serial event processing | Stable timestamps, explicit global ownership and deterministic ties simplify replay. No threads mutate the same simulation. Independent trials run sequentially. |
| Feasibility before dispatch | Prevent overloads and protect static charger access. Cost estimates may reject feasible work. Exhaustive charging station scheduling and physical battery behavior are deferred. |
| Reserve service grants separately from occupancy | A station capacity of two requires two physical berths. Charging grants include travel to avoid dispatching excess robots. This can leave an empty berth reserved and temporarily unused. |
| Separate priority classes and seed streams | High-priority work can delay older tasks. Keep the same orders for each scenario comparison. Stable robot IDs anchor speed and failure draws. |
| Replication statistics in Python | A single implementation serves CLI and UI. Report sample counts and uncertainty. The browser never samples arrivals or calculates headline experiment results. |
| Retain the tested 100-robot boundary | The historical 16 limit was configuration, confirmed by the [scaling study](../benchmarks/SCALING.md). Phase 3 also checks physical start availability, endpoint ownership and return energy. The largest accepted fleet may still congest. |

See [model assumptions and formulas](OPERATIONS.md) and [observations](../benchmarks/OPERATIONS.md).

# Phase 4 engineering decisions

| Decision | Alternatives and consequences |
| --- | --- |
| Separate physical mode with shared operations clock | Replacing Phase 3 coordinates would invalidate existing layouts and metrics. A movement adapter shares dispatch and resource rules and preserves reproducible grid baselines. |
| Shapely polygon predicates and swept polygons | A handwritten intersection kernel would increase testing and precision risk for concave shapes. Raster inflation alone can miss corners and between-tick conflicts. |
| Oriented translation with a conservative turn disk | An all-circular body model would reject feasible straight rectangular transits. An exact angular sweep would admit more turns but complicate the first geometry baseline. |
| Bounded visibility and sampled any-angle search | A full configuration-space graph over rotations is larger and difficult to reuse across profiles. Sampled fallback and aisle portals accept exact endpoints with predictable search bounds. |
| Sweep ownership through each active leg | Relative-motion windows could admit more crossing combinations. The conservative envelope permits arbitrary failure stops and excludes crossings when safe temporal separation cannot be established. |
| Local random streams and serial replications | Every decision remains traceable to one clock. More throughput from parallel trials would add infrastructure without improving simulation behavior. |

# Phase 5 engineering decisions

| Decision | Consequence |
| --- | --- |
| Retain the all-ideal engine and archive controls by Git revision | Old layouts retain their clock and routing behavior. Finite and ideal results differ in dispatch, segment length, speed distribution and energy as well as acceleration. |
| Analytical ramps with a common fractional event clock | Results avoid Euler drift. The model assumes instantaneous acceleration changes and waits until an integer tick for new work. |
| Direction-constrained connectors before bounded lattice search | Most short legs avoid a full search. Pivot disks, discrete headings and first feasible geometry can exclude better routes. Positive steering radii require additional primitives. |
| Time subdivision with braking reach and a conservative fallback | Time-separated traffic may share space. A stopped robot can trigger multiple dependent stops. Exact observation and immediate braking are assumptions. |
| Exclusive recovery commitments for finite drives | A blocker outside a dependency cycle can still be under lease. Protecting it from a second group prevents overwriting the first outcome. Recovery remains bounded. |
| Motion-aware assignment and energy reserves | Dispatch considers job duration or Wh and static charger access. Costs exclude future traffic. Coefficients require calibration. |
| Backend sample replay and charts | The trace supports standalone analysis. Finer sampling increases memory, serialization cost and rendering work. |

See [equations and limitations](KINEMATICS.md) and the [controlled study](../benchmarks/kinematics/README.md).

# Operational validation before Phase 6

* Retain exact job locations and the original access policy by default. Scheduled admission limits concurrent approaches but can leave servers empty while robots travel.
* Reject dynamic padded-envelope gaps at or below 10⁻⁸ m. Long-run tests exposed numerical contact during a 0.75 m retreat. The guard-only experiment isolates its operational effect from admission changes.
* Reuse immutable polygons and static route budget estimates. All grants and trajectory intersections are checked against current state. The serial comparison checks event and motion parity on a fixed fixture.
* Count releases and departures separately and censor uncleared drains. Compare policies on matched order streams and report the number of independent seeds. See the [report](../benchmarks/capacity/README.md) for scaling regressions.

# Release architecture and operating decisions

The [policy analysis](INTELLIGENCE.md), [experiment design](EXPERIMENTS.md) and [optimization report](OPTIMIZATION.md) describe Phases 6–8. The [Phase 9 report](RELEASE.md) and [owner map](MASTERY.md) describe the release.

| Decision | Rationale and residual risk |
|---|---|
| Gate selected physical crossings | Guard an exit with an already planned stopped leg. Keep timed reservations authoritative, including after a 60 s lease expires. The rule can inhibit a valid multi-step turn. |
| Keep the control executable | Run 7fb0a42 in a separate interpreter from a Git archive. Reuse common demand. Changes to row pairing still change destinations. |
| Separate scheduled waits from failed moves | Prevent recovery from repeatedly reversing service or crossing decisions. Resource cycles can remain hidden. Read queue ownership with movement dependencies. |
| Validate through drain and report unfinished work | Arrival cohorts and observation departures answer different questions. Do not purchase against a conditional P95 alone. |
| Preserve historical decisions | Confirm frozen candidates on six fresh seeds at two rates. Stress prices without training on confirmation outcomes. |
| Use a local process gate and portable build commands | Keep private data and computation local. No multi-tenant guarantees. Shared browser checks in CI guard the interface. |
| Freeze major development | Track reproducible defects, owner questions and external evidence. Reopen an engineering decision only with an explicit scope and acceptance criteria. |
