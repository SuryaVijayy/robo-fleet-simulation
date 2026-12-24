# Operational validation and release report

**Decision.** Keep the three-unit proposal for a short, paired-row pilot. Defer shift procurement. None of the tested long-shift policies met demand. A positive mean throughput difference with an interval spanning zero is inconclusive. No observed collisions in these trials establishes neither a field safety rating nor freedom from deadlock.

## Reproduction and controls

From the repository root install with `make setup`. Keep Git history through 7fb0a42. For a non-destructive reproduction run the following.

```sh
cd backend
.venv/bin/python verify_release.py
.venv/bin/python release_trials.py inspect
```

The first command writes temporary results and compares per-seed operational metrics, schedules by digest, hourly series, state counts and confirmation decisions. Machine measurements, job IDs and revision metadata can differ. The second regenerates the two [diagnostic snapshots](../benchmarks/release/snapshots.json). To deliberately refresh the published files run `release_trials.py pilot`, then `shift`, `docks`, `inspect` with the same interpreter, followed by `confirmation.py`. The dock file reuses four gate controls. Preserve original files when exploring.

[Trial driver](../backend/release_trials.py) · [Confirmation](../backend/confirmation.py) · [Comparison checks](../backend/verify_release.py) · [Archived recommendations](../benchmarks/phase8)

The discovery budget was 60 short runs and 24 shifts, four concurrent processes and 300 seconds per attempt. Used 32 pilots, 20 main shifts and four follow-up shifts. Fixed-design economic confirmation used 120 separate short trials. Replays and diagnostic prefixes add no independent evidence. Controls use an isolated Git archive of Phase 8. Pilot seeds 8101–8104, shift seeds 9211 through 9251 by tens. Named streams pair demand and payload. Engagement-dependent failures and trajectories may diverge. Regional runs deliberately change delivery positions. The pilot used more frequent faults and much shorter demand epochs, so comparisons across durations are warnings about transfer, not isolated horizon effects.

Estimates average independent runs. Intervals use sample standard deviation times a two-sided Student critical value divided by √n. Changes use within-seed differences. Small samples, skew, selection, multiple comparisons and conditional metrics limit inference. Intervals can extend beyond physical bounds. No clipping, pooling of individual orders as independent samples or multiple-testing adjustment. Missing values are excluded from their own estimates. Inspect n. Optimizer eligibility separately rejects undefined required metrics, unfinished work and observed collisions.

## A · Fleet capacity planning

**Question.** Can a short operation clear every release with three purchased units instead of six? The hypothesis was that inactive reserves add cost while three dispatch slots constrain service. Keep four paired lanes, two workstation slots per end, two chargers and 3 orders/min. Use 40 s warm-up, 180 s observation, 140 s drain. Require complete fulfillment by drain and no collisions. Inspect 120 s attainment separately. Three is the smallest tested total compatible with this fixed cap. This experiment cannot determine the smallest feasible active limit.

Freeze the [sizing selection](../benchmarks/phase8/sizing.json) before checking seeds 19001–19006. All case A and short stress values are in [confirmation.json](../benchmarks/release/confirmation.json), keys sizing-1 and sizing-1.5. Both fleets cleared all six nominal trials and every cohort order met 120 s. Both averaged 146.67 departures/h in observation with mean run P95 of 48 s. Paired differences were zero throughout. At 4.5/min both still cleared all work, averaging 203.33/h. The smaller fleet's P95 difference was −2.67 s [−9.52, 4.19].

Capital fell from $197,000 to $122,000 and hourly cost from $58.07 to $51.99. Mean full-cycle cost per order fell from $0.622 to $0.557, paired change −$0.065 [−0.075, −0.055]. With stressed costs the gap was −$0.086. Retain three for this controlled demonstration. No downtime resilience or long-run capacity is established. A spare would need to offset at least its ownership, idle and maintenance costs through avoided disruption.

## B · Congestion and infrastructure

**Question.** Should a manager expand dispatch, protect crossings or change parking first? Hypotheses were that clearer egress would reduce blocking and more simultaneous work would raise output. Use the same demand and physical checks within each screen. The primary controls have six mixed drives, three dispatch slots, three routes, two service slots, one charger and dedicated apron. Keep waiting bodies in the collision model.

[Screening records](../benchmarks/release/pilot.json) cover 60 s warm-up, 600 s observation and 180 s drain. Mean time between failures was 260 s. The table compares each arm to the archived control. Only gate changes admission alone. Other arms also use gates.

| Arm | Deliveries/h | Paired change, 95% CI | Completion |
|---|---:|---:|---:|
| Phase 8 |52.5|reference|92.3%|
| Gate |52.5|0 [0, 0]|92.3%|
| Corridor starts |13.5|−39 [−61.72, −16.28]|25.7%|
| One service slot |51|−1.5 [−6.27, 3.27]|90.4%|
| Eight units, four slots active |51|−1.5 [−21.18, 18.18]|93.2%|
| Four units, two slots active |58.5|6 [−13.09, 25.09]|100%|
| Paired destinations |58.5|6 [−13.09, 25.09]|100%|
| Second charger |52.5|0 [0, 0]|92.3%|

At second 500 of road seed 8101 idle R004 occupies (14,6) inside zone 1. Loaded R001 waits at (9,6). Corridor starts accumulated 834.25 gate robot-seconds versus 7.75 with the apron. The [dense egress probe](OPTIMIZATION.md) found 7 of 12 apron connectors blocked, versus 6 with wider spacing and 8 in the corridor. First-connector visibility does not prove a complete route. Keep parking off through routes and check reserve exits. Aging cannot dislodge a stationary owner. Dropping service capacity raised station delay from 25 to 67 robot-seconds. Four active slots did not deliver sustained parallel progress here.

The separate layout-1 confirmation combines open topology and apron parking. Throughput rose from 20 to 146.67/h, paired +126.67 [67.79, 185.55]. Capital stayed $197,000 under assumptions that omit relocation costs. The failing layout cleared only 10.4%, with defined cost/order in just two trials. Avoid a savings claim. Use the isolated placement evidence above before considering a rebuild.

The dispatch-1 confirmation increased active slots 2→3 and service capacity 1→2 at 4.5/min. Mean throughput gained 13.33/h [−12.09, 38.76]. P95 changed −17.83 s [−41.55, 5.88]. All orders cleared in both arms, leaving no additional full-cycle volume to repay $16,000 of extra slots. Mean cost/order increased $0.005 [0.004, 0.007]. At 6.75/min the proposal failed clearance in three of six runs and the baseline failed in four. Do not purchase on the observation-rate gain alone.

## C · Resilience over a shift

**Question.** Can a pilot winner survive surges, repairs and shared charging? Expect charge access to matter after batteries cycle. Require complete clearance and no net backlog accumulation. Compare the original, gate, smaller roster and paired routes. Use 900 s warm-up, eight observed hours, 900 s drain, Poisson 1.1/min with hours 2, 4 and 7 at 2×, zero and 1.5×. Set 180 Wh batteries, mixed differential and omni drives, payloads 5/15/35 kg, mean failure interval 3,600 s and exponential repairs averaging 45 s. No actual warehouse calibration.

[Shift records](../benchmarks/release/shift.json) · Five replications per arm. Throughput counts departures inside observation, including warm work. Completion and SLA use releases in observation with delivery through drain. Latencies condition on delivery. Backlog growth is arrivals less departures per observed hour. Loaded concurrency samples positive translational speed once per second. The cost denominator here uses observation departures only.

| Arm | Total / mean active / peak loaded | Orders/h [95% CI] | Complete / ≤120s | Mean / median / P95 s | Backlog growth/h | USD/order |
|---|---|---|---|---|---:|---:|
| Archive |6 / 2.65 / 2|9.85 [1.60,18.10]|13.7 / 12.7%|52.6 / 38 / 131|61.1|7.75|
| Gate |6 / 2.85 / 2|13.15 [5.22,21.09]|18.1 / 16.3%|62.5 / 42 / 196|57.8|5.58|
| Smaller |4 / 1.87 / 2|16.45 [8.03,24.88]|23.2 / 19.5%|401 / 53.5 / 1245|54.5|4.05|
| Paired |6 / 2.14 / 2|14.73 [3.96,25.49]|19.9 / 16.7%|230 / 78.3 / 781|56.23|5.15|

Gate alone changed output by +3.30/h [−7.81, 14.41]. The smaller arm changed it by +6.60 [−1.88, 15.08] and left 437.2 orders after drain. Low baseline P95 excludes stranded orders. In row order, mean task-holding fractions were 40%, 42%, 42%, 29%, mechanical availability 99.64%, 99.56%, 99.61%, 99.66%, and consumption 2.10, 2.48, 2.53, 2.58 kWh. Holding an order includes blocked time. Battery accounting floors idle draw at the modeled reserve, so a plateau cannot be interpreted as physically free waiting.

| Arm | Charging / queue / blocked approach, robot-s | Intersection / route blocked, robot-s | Failures / deadlocks / starvation events |
|---|---|---|---|
| Archive |478 / 42970 / 24419|0 / 34895|18.2 / 0.4 / 53.4|
| Gate |604 / 28742 / 24556|233 / 34975|20.4 / 0 / 73|
| Smaller |715 / 7885 / 21422|312 / 25814|13.6 / 0.6 / 51|
| Paired |634 / 70742 / 24011|43 / 45647|14.6 / 3.4 / 45.6|

At second 6,000 of gate seed 9231, R000 has waited 2,845 seconds and cannot reach (1,1) through R004. R004 is blocked by R002, queued for the charger. R001 also depends on R000. The movement graph excludes ordinary resource waiting. Zero logged movement cycles can coexist with operational standstill. This trace supports a resource dependency diagnosis, without proving every halt shares the same cause.

[Exploratory dock probe](../benchmarks/release/dock_probe.json) uses the first four gate seeds. One to two docks increased mean output from 13.69 to 20.25/h, +6.56 [−20.77, 33.90]. Completion was 27.7% with two docks. Charger queue time rose from 23,642 to 31,822 robot-s and deadlocks from 0 to 5.25. Mean cost/order changed from $5.65 to $5.38 for $3,500 extra capital. Defer expansion. Inspect approaches, retained grants and queue positions before retesting. Neither a sustainable capacity nor an independent effect of failures was identified.

Short confirmation charging-1 saved $0.35/h going from three docks to one with a policy change and 44 Wh batteries. Both delivered 86.67/h. Robust-1 changing two active units to three yielded +3.33/h [−5.24, 11.90]. Neither short result supports a shift recommendation.

## Crossing admission and its limits

For finite motion, define `intersections` as a list of polygons in the physical layout JSON. The three release zones span x=13–15 and y within 0.8 m of 4, 6 and 8. The generator puts work on rows 2, 6 and 10. These gates regulate the center route and diagonal crossings. They cannot regulate every conflicting pair. The open demo and historical optimizer layouts keep the feature off by default.

1. KineticEngine.attempt builds a leg using heading, mass and speed limits. After reserve checks, Crossings.request intersects the safety footprint's motion and stopping envelope with each gate. A new entrant must clear the polygon completely at its planned stop. An existing occupant can turn and exit.
2. Other registered bodies or sweeps intersecting the polygon block entry. A grant follows successful TimedTraffic.commit. Timing and exit occupancy still pass the ordinary physical check. New ownership ends by leg due time or 60 s, whichever comes first, or earlier at a dispatch check when clear. Expiry cannot remove physical protection. Failure can still strand a vehicle.
3. Older continuously denied requests go first with the underlying order breaking ties. A denied attempt stays out of local yielding. This avoids repeated detours but can prolong starvation. A necessary intermediate stop inside a zone can make a feasible multi-leg itinerary inadmissible. Spatial exclusivity can reject non-overlapping traversal times. No arbitrary network progress guarantee.

[Tests](../backend/tests/physical/test_crossings.py) exercise simultaneous conflict and aging, an opposing blocked exit and a breakdown through repair. See the broader timed-motion and coordination tests for braking and bounded recovery. A finite-drive audit checks intervals independently of grant decisions but shares the geometric model. Counts are observations under those assumptions.

## Interpreting the cost model

[Prices.evaluate and breakeven](../backend/warehouse/decision/economics.py) use illustrative USD. Default upfront investment equals 25,000 per robot, 4,000 extra per omni unit, 3,500 per charger, 8,000 per service slot per end and 2,000 per lane. No resale value, financing, taxes or ramp-up costs. Capital per hour divides each category by its useful hours, default 20,000. Infrastructure life can differ. Operating cost adds $0.75/robot-hour maintenance, $0.012/m²-hour space, $0.18/kWh modeled consumption, $30/h operations and optional labor and failed robot-hour costs, both zero by default. Avoid double-counting lost output. Multiply the combined hourly rate by the selected period for allocated period cost. Never add upfront expenditure again. A zero-delivery cost/order is undefined.

Confirmation compares full-cycle orders/h including drain for economics. For positive incremental volume, required contribution per additional order is max(0, Δallocated hourly cost / Δvolume). Simple payback hours equal incremental capital divided by (assumed contribution × Δvolume − Δoperating cost/h) when both capital and gain are positive. Missing thresholds or payback are null. The illustration assumes $2 contribution and ignores discounting. Eligibility comes first. The stress bundle increases robot prices by 50%, doubles electricity and adds $20/h labor and $5 per failed robot-hour. It is a scenario, not an isolated elasticity.

In Optimize expand Prices & inputs. Import a small JSON file like this illustrative example.

```json
{"source":{"kind":"hypothetical","reference":"Teaching example"},"base":{"rate":3},"prices":{"labor_h":20,"infrastructure_hours":25000}}
```

For measured inputs choose user with a dated measurement reference or external with a citation. Import separate files for different sources. Check sources in the problem JSON after edits and when variable levels override a base field. Provenance is user-declared. Inputs are not externally verified. Keep sensitive information out of exports. Existing Phase 8 reports retain their historical fields. Rerun to see the new breakdown.

## Product walkthrough

![Live generator replay](screens/physical.png)

![Optimizer with a hypothetical labor input](screens/decision.png)

The [local runbook](DEPLOYMENT.md) explains job recovery and access restrictions. [Owner study guide](MASTERY.md) covers the architecture. The data and assumptions support a portfolio exercise only. Major feature work is frozen.

## Release verification

The preserved control is 7fb0a42. Published milestones are separate Git commits. The release replay matched all 176 unique trials for operational outputs. The four repeated controls in dock_probe are references to earlier trials. The verification run is not a second independent sample. Tests cover timing, motion, intersections including a lease expiring mid-traversal, economic units, API validation and timeout recovery. The frontend build, Node tests and Playwright journeys cover comparison and export, generated replay, play/pause/seek, earlier mode access, interrupted experiments, assumption import, search recovery and recommendation handoff. The [first hosted Linux workflow](https://github.com/SuryaVijayy/robo-fleet-simulation/actions/runs/51689148597) verified the 9.5 build. CI also runs on subsequent pushes. See [the runbook](DEPLOYMENT.md) for reproduction.

For maintenance reports capture commit, mode, configuration, seed, earliest divergent tick, requested and observed behavior, and a redacted trace. A change to admission, queue handling or collision checks requires replaying both failed and successful cases. Revisit the resource dependency gap before treating any shift estimate as a sizing target.
