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
