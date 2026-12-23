# Fleet size and warehouse congestion

**The 16-robot cutoff was a provisional configuration safeguard.** At revision f912357 a 17-robot request failed before search. The React number input, generated workload validation, explicit API roster length and Python scenario validation each imposed 16. The roster palette had only 16 colors. Neither the 16-tick planning horizon nor the 16× playback speed limits fleet size.

The 20 × 20 example has 96 blocked cells. A breadth-first traversal from a start reached all 304 open cells. Generated robots draw distinct starts from a shuffled list, without a fixed set of spawn points. A custom floor must have at least as many free cells as robots. Space to spawn does not guarantee space to pass, access to every workstation or freedom from deadlocks.

## Measurements

[Raw runs and controls](scale.csv) · [Benchmark program](../backend/scale_benchmark.py)

The UI and API now accept 1–100 robots, with 100 as the upper end tested here. Keep the original 10,000-expansion per-search limit through 16 robots for compatibility. Larger fleets use 300 expansions per search. Every fleet retains the two-million-expansion run limit and the original reservation checks. A 60-tick run with 100 agents has at most 6,000 search calls. At 300 expansions each this permits at most 1.8 million expansions, leaving headroom under the shared limit. Longer runs can still exhaust it.

| Robots | Mean ms/tick | Orders/tick | Mean peak RSS (MiB) | Collisions | Failed searches / attempts | Safe holds | Mean deliveries per run |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 8.61 | 0.389 | 22.92 | 0 | 0 / 2,812 | 15 | 23.3 |
| 32 | 14.26 | 0.656 | 23.75 | 0 | 78 / 5,636 | 69 | 39.3 |
| 64 | 47.91 | 0.722 | 25.32 | 0 | 713 / 11,332 | 982 | 43.3 |
| 100 | 62.22 | 0.350 | 25.50 | 0 | 2,046 / 15,719 | 5,583 | 21.0 |

Collision, search and hold counts sum three default runs per size. Other columns are means. All twelve runs reached the 60-tick observation boundary. Unfinished tasks remained in the trace. None was classified statically unreachable.

**Practical choice.** For this burst, 32 robots achieved 91% of the throughput of 64 at about 30% of the computation per tick. The 64-robot case delivered the most orders in every seed. At 100 robots, throughput dropped 51.5% relative to 64. Total assigned waiting rose from 822 to 3,041 robot-ticks per run on average. The 100-robot runs averaged 14.3 detected blocking cycles and 9.7 exhausted recovery groups. A safe trace can still contain significant gridlock. These results concern this dispatch rule, demand pattern and layout. They do not identify a universal optimum.

## Controls and trade-offs

- With only fleet validation relaxed in a scratch copy, the original seed-42 planner exhausted the two-million-expansion budget after 48 ticks at 64 robots and 43 ticks at 100. The high-budget control rows reproduce those stops. Measured time includes the last interrupted planning round for truncated controls. Do not compare their throughput as if they ran for 60 ticks.
- For the same seed, 32 robots with 10,000 expansions delivered 38 orders at 41.87 ms/tick. With the new allowance they delivered 37 at 13.82 ms/tick. Limiting work can cost deliveries.
- To compare all four sizes at a common per-search budget of 300, use the 16-robot control rows and the other default rows. The 16-robot mean becomes 4.32 ms/tick, 22.64 MiB and 12 failures across 2,812 attempts. Throughput and collisions were unchanged.
- A pilot using a 300-expansion cutoff without partial paths produced 9 deliveries and 1,754 unsuccessful searches for 100 robots on seed 42. Retaining a prefix that reduces static distance and can safely hold its endpoint through the window produced 21 deliveries and 640 failures. Reservations are checked before commit. Only the first step is executed. A prefix does not promise eventual arrival.

## Reproduce and interpret

From backend run `python3.12 -S scale_benchmark.py` on macOS or Linux. This regenerates the CSV in individual fresh Python processes. The recorded measurements used Python 3.12.13 on macOS. Use `python3.12 -S scale_benchmark.py 100 42 0` for one default case. The last argument optionally overrides the per-search allowance.

1. Use the standard shelf layout and FIFO. Generate 100 orders for each seed (7, 42, 101), then release them all at tick zero. This deliberately stresses concurrent demand. The normal UI generator releases five at a time. Within each seed every size sees the same orders and a prefix of the same shuffled spawn list.
2. Time Engine.run with a monotonic wall clock, including planning, dispatch, movement and trace capture. Divide by elapsed simulated ticks. Exclude scenario creation, report generation, HTTP, Canvas and playback delay. Timing is machine and load dependent. This is a run average, not a worst-case tick guarantee.
3. Measure Python process peak resident memory through simulation, including interpreter, inputs and retained frames. Separately record peak after export and compact JSON response size. These figures exclude the browser and FastAPI server. Memory for recorded frames grows with robot count times elapsed ticks.
4. Scan committed positions independently. Count every same-cell pair per tick and every opposite edge swap once. Avoided conflicts and waits are not collisions.
5. A failed attempt is a search returning blocked, disconnected, no usable candidate at the local budget, or interruption by the global work limit. All default failures here came from the local budget. Retries count separately. A horizon result ending at its original cell causes a safe hold, recorded separately as no_progress. Horizon candidates and usable partial prefixes are not failures. A failed search does not necessarily fail an order.
