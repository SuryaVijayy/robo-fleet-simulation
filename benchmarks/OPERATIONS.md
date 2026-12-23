# Phase 3 validation and fleet experiment

The new model runs up to 100 robots. The old 16-robot guard had already been removed from the form, generator, domain and API before Phase 3. The [earlier investigation](SCALING.md) found 304 connected open cells on this floor and a real planning budget constraint. Phase 3 uses different movement and reservation rules, so its results should be compared within this experiment.

## Matched workload

Run `python operations_benchmark.py` from backend in the project environment. The [script](../backend/operations_benchmark.py) uses the same 20 × 20 grid, first N starts from one seeded permutation, and four charger berths. Robots alternate nominal speeds of 1 and 1.35 m/s with 10% variation. Every tenth robot begins at 22% charge, others at 80%. MTBF is 150 operating seconds and mean repair time is eight seconds before rounding. The directed graph is bidirectional in this example. One cell closes from second 20 until second 55.

FIFO receives 60 orders per minute, doubled during seconds 30–60. Each run lasts 120 simulated seconds. Seeds 7, 42 and 101 produced 142, 142 and 162 orders respectively at each fleet size. These are intentionally stressful rates. Each run was repeated with full logical equality checks excluding wall time. A separate trace pass checked continuity, unit steps, shelves, simultaneous occupancy of both move endpoints, and nonnegative charge.

| Robots | Mean deliveries | Outstanding | Orders/h | Mean P95 s | Mean blocked robot-s | Mean cycles | Wall ms/tick | Peak RSS MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 29.00 | 119.67 | 870 | 84.33 | 29.67 | 0.00 | 0.52 | 37.06 |
| 32 | 47.00 | 101.67 | 1,410 | 86.33 | 262.67 | 1.33 | 1.06 | 38.26 |
| 64 | 44.33 | 104.33 | 1,330 | 74.00 | 2,531.00 | 20.33 | 2.09 | 40.68 |
| 100 | 21.33 | 127.33 | 640 | 77.00 | 6,071.67 | 28.33 | 2.28 | 43.40 |

Entries are means across three seeds. Peak RSS includes the interpreter and first run in each clean process. Runtime is machine dependent. The hourly rate extrapolates from two minutes. No occupancy conflicts were observed in any of the 12 cases. Repeat executions are reproducibility checks and do not increase statistical sample size.

**Interpretation.** The 32-robot group had the highest observed average throughput. The 64-robot group completed more work on one of the three seeds. At 100 robots, long blocked intervals and a queue for chargers coincided with fewer deliveries. Lower observed fulfillment times for the largest fleets exclude many unfinished orders. No fleet-size optimum or causal attribution follows from these short samples.

## Checks and artifacts

- [Per-run observations](operations.csv) and [means, sample deviations and 95% intervals](operations_summary.csv).
- [Single scenario](operations_example.json) and [small batch configuration](operations_batch.json).
- The backend suite passed 62 tests including 44 earlier regression tests. Coverage includes seeded demand, resource limits, interrupted reservations, failed obstacles, service and battery calculations, return-route eligibility, loaded recovery, metrics, CLI-compatible exports and API validation.
- The TypeScript build and two Node tests passed. The local proxy returned a valid Phase 3 response. Browser permission was declined, so interactive playback, form layout and browser downloads were not visually checked for Phase 3.
