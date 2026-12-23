# Phase 4 benchmark | Geometry and fleet size

[Run data](physical.csv) · [Aisle controls](physical_aisles.csv) · [Benchmark driver](../backend/physical_benchmark.py)

## Matched grid and physical experiments

The comparison uses 45 simulated seconds, seed 42, nearest dispatch, a 20 × 14 m floor, identical ordered starts, heterogeneous speed and reliability profiles, the same three pickup and delivery pools, and two charging berths. The grid assigns a one-meter cell pitch and blocks the equivalent cells occupied by the physical wall. All runs released 26 orders. Physical runs use 0.75 m navigation spacing unless indicated.

| Fleet | Grid deliveries | Physical deliveries | Grid orders/h | Physical orders/h | Grid ms/tick | Physical ms/tick | Grid/physical peak RSS MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 7 | 3 | 560 | 240 | 1.01 | 6.33 | 46.31 / 47.64 |
| 32 | 8 | 3 | 640 | 240 | 1.19 | 12.00 | 46.86 / 48.53 |
| 64 | 7 | 1 | 560 | 80 | 1.55 | 15.93 | 48.16 / 49.86 |
| 100 | 2 | 0 | 160 | 0 | 1.21 | 23.68 | 49.53 / 51.36 |

No committed collisions occurred. The 100-robot physical run reached the time horizon with 26 outstanding orders, 656 blocked move attempts and three detected cycles. Its fulfillment statistics are undefined. Less total travel in the dense physical runs coincided with less completed work. On a separate set of three isolated route queries the continuous paths totaled 29.67 m versus 38 grid meters. Shorter isolated paths did not translate into higher fleet throughput for this workload.

| Robots | Grid/physical total planning ms | Grid/physical distance m | Grid/physical mean fulfillment s | Grid/physical P95 s | Grid/physical detected cycles | Physical min clearance m |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 37.91 / 67.65 | 212.0 / 126.9 | 20.7 / 18.7 | 28 / 26 | 1 / 6 | 0.0020 |
| 32 | 41.51 / 88.61 | 258.0 / 114.5 | 21.5 / 17.3 | 39 / 19 | 2 / 7 | 0.0017 |
| 64 | 50.01 / 99.98 | 210.0 / 90.6 | 17.4 / 25.0 | 24 / 25 | 2 / 11 | 0.0183 |
| 100 | 23.21 / 109.99 | 69.0 / 28.6 | 23.5 / — | 29 / — | 4 / 3 | 0.0250 |

Physical clearance is the minimum Euclidean separation of simultaneous padded reservation envelopes, including conservative turn and translation sweeps. This is a lower bound on separation of the actual bodies in the model. The grid reports occupancy and does not measure geometric clearance. The physical trace is audited with a spatial-index intersection pass. The grid trace is checked for exclusive occupancy.

Planning instrumentation in the grid covers directed-distance lookups and per-robot route options. In the physical runs it covers static geometric planner calls, including cache lookups and rejected path queries. Swept coordination and the clearance audit contribute to total tick time, outside the physical planning timer. Grid failed plans count option searches that return no step. The physical failed-plan column counts no-route and bounded query results, including feasibility estimates and repeated calls. Failed geometric reservations are counted separately as blocked steps. The raw data preserve both definitions. Wall time includes engine construction, simulation and metrics and excludes HTTP, file export and rendering. Peak RSS is the process high-water mark, including Python and dependencies, on this macOS machine with Python 3.12. Time is hardware and load dependent.

## Spacing, aisle width and fleet density

At 16 robots the 0.5, 0.75 and 1.25 m spacings completed 2, 3 and 3 orders at 8.66, 6.33 and 4.68 ms/tick respectively. The three isolated route queries used the same shortcut paths at each spacing. The operational runs still differed because spacing changes candidate moves and local detours. The finer spacing cost more computation and did not increase throughput here.

The aisle controls use a 30-second horizon with identical pickup and delivery coordinates in the corridor. Circle diameters are 0.55 m and 1.00 m, with 0.05 m of clearance on each side. Two orders per robot are released at zero. With three 0.55 m robots the 0.85, 1.60 and 2.40 m aisles completed 1, 2 and 3 orders respectively. The 1.00 m robot with its 1.10 m padded diameter completed zero in the 0.85 m aisle for either fleet size. It completed one with the wider aisles. Separate regression cases exercise a narrow oriented rectangle, blocked rotation and opposite movements in a corridor with space for both padded envelopes. These are short controlled runs. The hourly normalization is a rate over the observation window and does not estimate sustained capacity.

## Verification

The backend suite covers all 62 baseline tests plus 16 Phase 4 tests. The added cases cover invalid geometry and JSON, corner clipping, access direction, heading-dependent and mixed-size passage, swept crossings and turns, failure-stop positions, fractional energy, replay equality and the three HTTP routes. TypeScript and three frontend tests passed. The local API validated the editor sample, returned clearance samples, simulated a 75-second trace and served all four application entry points. Live browser interaction and rendering remain unverified.
