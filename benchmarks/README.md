# Phase 2 experiment | Empty travel and order throughput

**Question.** Does assigning the least costly combination of available pickups reduce empty travel and increase throughput on the default warehouse floor?

**Result.** On this floor, batch dispatch finished sooner than both alternatives in every fleet-size and seed combination. At eight robots it reduced mean empty moves from 277.7 to 161.3 relative to FIFO, about 42%. Mean time to finish all orders fell from 92.7 to 75.7 ticks, about 18%. Mean waiting across the fleet stayed at 6.3 robot-ticks. Lower utilization accompanied earlier completion because the robots spent fewer ticks traveling empty.

## Design

The 20 × 20 floor has 96 shelf cells. Each seed (7, 42, 101) sets a roster and 20 orders released in groups of five at ticks 0, 10, 20 and 30. Smaller fleets use the first one or four of the same eight starts. Compare each policy against identical orders, starts and a 1,000-tick limit. Each scenario ran twice, once generated and once reconstructed from serialized inputs. All 27 pairs matched in every logical field, including events, paths and metrics. Repeats check reproducibility and are not additional independent samples.

Each row below averages three runs. Throughput is the mean of per-run delivered orders per elapsed tick. P95 is the mean of the three nearest-rank percentiles. Latencies run from release through delivery. Travel and waits are fleet totals per run.

| Robots | Policy | Finish tick | Orders/tick | Mean latency | P95 | Utilization | Moves | Empty moves | Wait ticks |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | FIFO | 568.0 | 0.0354 | 283.0 | 510.3 | 96.6% | 549.0 | 269.3 | 0 |
| 1 | Nearest | 568.0 | 0.0354 | 283.0 | 510.3 | 96.6% | 549.0 | 269.3 | 0 |
| 1 | Batch | 436.0 | 0.0460 | 206.9 | 384.0 | 95.6% | 417.0 | 137.3 | 0 |
| 4 | FIFO | 156.7 | 0.1291 | 68.5 | 116.3 | 88.1% | 547.7 | 265.3 | 1.7 |
| 4 | Nearest | 160.0 | 0.1258 | 67.5 | 115.3 | 86.1% | 548.3 | 264.0 | 2.7 |
| 4 | Batch | 131.3 | 0.1523 | 48.2 | 95.0 | 82.0% | 429.0 | 148.7 | 2.0 |
| 8 | FIFO | 92.7 | 0.2162 | 37.8 | 61.3 | 76.6% | 560.0 | 277.7 | 6.3 |
| 8 | Nearest | 88.0 | 0.2274 | 33.9 | 52.3 | 75.2% | 521.0 | 232.0 | 9.3 |
| 8 | Batch | 75.7 | 0.2666 | 28.8 | 46.0 | 74.5% | 443.7 | 161.3 | 6.3 |

All 540 orders across the first runs completed. The independent trace check found zero vertex conflicts, edge swaps, shelf entries or illegal jumps. Three temporary stalls occurred at eight robots. All resolved. No detected deadlock cycles, exhausted recoveries or safety stops occurred. See the [corridor tests](../backend/tests/fleet/test_engine.py) for forced blocking and recovery examples.

The one-robot comparison illustrates a policy difference. FIFO and nearest both take the oldest job when only one robot is available. Batch may choose any released job, so some of its advantage comes from reordering the queue. It can defer distant orders under sustained demand. With four robots nearest slightly improved average order latency over FIFO while finishing the full batch later.

## Reproduction and limits

From backend run `python3.12 -S benchmark.py` with assertions enabled. This regenerates [runs.csv](runs.csv) and the realized inputs for [7](seed-7.json), [42](seed-42.json) and [101](seed-101.json). To inspect a specific run, paste its input into the fleet configuration JSON editor, choose the policy in JSON and truncate the robot list to the desired size.

With Python 3.12.13, first-run simulation and report generation took 49–174 ms on this machine. Compact JSON response estimates including CSV were 85,524–271,642 bytes. Timings exclude setup, verification, transport and rendering and may fluctuate. The tick limit was raised from the interactive default of 300 to 1,000 so the one-robot baseline could finish.

This is one layout, three demand samples and a finite backlog. It cannot establish sustained capacity, a globally optimal fleet size or a general policy ranking. The model excludes turning, acceleration, service duration, battery constraints and physical clearance.
