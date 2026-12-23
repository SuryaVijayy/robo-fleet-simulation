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
