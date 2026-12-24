# Phase 8 | Optimization workspace and engineering report

**Recommendation for this model.** Test a three-robot launch group serving distributed, paired pickup and delivery rows with two concurrent slots per service pool. Under the dispatch study’s 4.5 arrivals/minute it improved fulfillment on the six independent validation seeds. Retain a separate standby fleet decision. The sizing study at three arrivals/minute did not justify paying for three extra standby units under its fault-free assumptions.

[Open the local workspace](http://127.0.0.1:5173/?mode=optimize) · [Raw reports and replications](../benchmarks/phase8) · [Phase 7 control](SCALABILITY.md)

## 1. Using the tools

Start both services per the README. Choose **Optimize** from Physical warehouse or Experiments. The results selector lists published cases and local searches. A new search starts with an independent draft. **Use displayed assumptions** copies a selected report into the editor. Choose decision fields, edit levels in the JSON, set service or cost limits, select a weighting preset and review the baseline. Price controls accept illustrative USD assumptions. The first holdout seed supplies the generated orders for **Open physical simulator**. The editor validates the layout before offering Simulate. One replay will differ from the average.

The plot recomputes the two-axis nondominated set from eligible training means. Select a point or row for details. A diamond refers to all positive-weight objectives. A training frontier point can subsequently fail validation. Comparisons use the manually specified base design, even when it fails. The detail table shows nominal holdout means and paired changes for shortlisted configurations, training means for others. Download the JSON report for every tested seed, constraint failure, cost component and stress comparison. Failed designs have no ranking score. The interface supports cancellation and resumption on the same software revision.

### Example problem

From backend in the existing environment, save this as /tmp/rf8.json. Bounds are inclusive. The example evaluates at most six combinations plus baseline and validation runs.

```json
{
  "base": {
    "fleet": 6, "active": 2, "lanes": 4, "capacity": 1, "paired_lanes": true,
    "rate": 3, "warm": 40, "observe": 180, "drain": 140,
    "strategy": {"lane_admission": true}, "access": {"parking": "stay"}
  },
  "variables": {"active": {"low": 2, "high": 4, "step": 1}, "capacity": [1, 2]},
  "objectives": {"cost_h": 1, "p95_s": 1, "throughput_h": 0.25},
  "minimum": {"on_time": 0.7}, "maximum": {"cost_h": 70},
  "prices": {"electricity_kwh": 0.18, "period_hours": 2000},
  "method": "adaptive", "search_seed": 71, "budget": 6, "workers": 3,
  "seeds": [7, 42, 101], "holdout": [307, 401, 503], "shortlist": 2,
  "stress": ["demand", "speed", "charging", "fault"]
}
```

```sh
python -m warehouse.decision.report /tmp/rf8.json .decisions-cli/run1
```

Repeat with the same folder to resume. For a different objective, price or budget, use a sibling directory to reuse eligible simulation cache entries. Inspect progress.json, candidate-N.json and report.json. Create a file named cancel inside the search folder to stop. The CLI clears it at startup. The browser uses .decisions and shares the local lab worker gate. Only use the local trusted server with a single API process. CLI invocations are independent. Avoid concurrent writers to a shared cache.

### Architecture and constraints

- [Problem schema](../backend/warehouse/decision/problem.py) expands products of discrete sets and decimal ranges. Domains cover fleet, active slots, differential or alternating mixed composition, speed, battery, lanes, paired endpoints, service capacity, dock count, footprint of the facility, aisle topology and width, parking pitch and placement, dispatch, charging, strategy and access fields. Dotted strategy and access keys edit nested settings. See the schema for exact names and [design generator](../backend/warehouse/lab/design.py) for units. Set the order process, horizon and fault assumptions in base. Decisions changing endpoint pairing, lane count or geometry also change the transportation problem. Use within-problem controls for causal comparisons.
- The [search controller](../backend/warehouse/decision/search.py) delegates to the existing process runner. Candidates are sequential, seeds parallel. Up to 20,000 candidate combinations, 500 evaluated designs, 30 distinct seeds per split, ten finalists and six workers are allowed. A budget counts distinct training designs including failures and cache hits. For B training designs, R seeds, H holdouts, S stress cases and K finalists, at most BR + (K+1)(S+1)H trials are requested before cache reuse. K can shrink if training fails. Nominal validation is always included. Resume reconstructs the seeded selection order. Checkpoints require unchanged input and Git HEAD. Cached raw measurements are keyed by revision, full design and seed list. Economy, constraints and weights are applied afterward. Commit local simulation changes before using a cache. Timing can change near solver deadlines.
- **Exhaustive** traverses the submitted Cartesian order up to budget. A truncated traversal is partial. **Random** draws without replacement. **Adaptive** starts randomly, explores every fourth iteration and whenever there is no feasible incumbent, otherwise samples among remaining designs with fewest changed variables relative to the incumbent. This bounded local search works for categorical decisions. It ignores numeric distances and may miss interactions. Its straightforward scan costs O(BND) for N candidates and D variables. A probabilistic surrogate would need additional calibration on sparse, discontinuous feasible regions.
- [Scoring](../backend/warehouse/decision/ranking.py) requires every training replication to pass, and separately every requested validation replication for a recommendation. Invalid layouts, failed trials, any audited conflict, zero observation releases, unfinished work after drain, undefined required metrics or a hard-bound violation veto the design. No imputation. The mandatory full-drain rule overrides any weaker completion bound. It intentionally excludes overload studies from recommendations. Use Experiments to study partial completion. Bounds apply per seed, not just to the mean.
- Minimize the weighted sum of mean metric divided by signed scale, divided by total weight. Negative signs reward larger values. Scales are −100 for orders/h, −1 for completion and on-time fractions, 60 and 120 seconds for mean and P95, 10 Wh/order, 100 USD/h, 1 USD/order, 10,000 USD/period, 100 orders/h of backlog growth and 10 final orders. These fixed scales avoid changes to ranking when other candidates enter. They are conventions, not calibrated utility. Pairwise Pareto filtering costs O(B²D). A feasible design dominates another if no worse on every selected dimension and strictly better on one. Equal vectors remain tied. IDs resolve score ties.
- [Validation](../backend/warehouse/decision/validation.py) uses distinct seeds shared by candidate and manual baseline. Training order is frozen. Select the first shortlisted design passing all holdout tests. A rejected or untested design is never substituted. If none passes, report no qualifying design among those checked. Stress factors are applied separately to both arms. They multiply arrival rate by 1.25, force a failure one third into observation, cap batteries at 45 Wh, or multiply speed by 0.85 and add 0.12 variability capped at 0.8. Demand and speed multipliers are configurable. A battery already below the cap receives no extra restriction. Loads, service variation and motion draws remain seeded. Selection using validation vetoes can bias reported estimates. A further untouched test set would be needed for confirmatory inference.

## 2. Hypothetical economics

[Hourly component model](../backend/warehouse/decision/economics.py) uses straight-line capital recovery, full-cycle energy drawn at the robot and all physical bodies, including parked ones.

| Input | Default assumption | Hourly conversion |
| --- | ---: | --- |
| Robot acquisition | $25,000 each | Fleet × price / useful hours |
| Omni addition | $4,000 each | Mixed fleet has floor(N/2) omni units |
| Maintenance | $0.75/robot-hour | Multiply by fleet |
| Electricity | $0.18/kWh | Wh consumed × 3.6 / simulated seconds × tariff |
| Charging equipment | $3,500/dock | Docks × price / useful hours |
| Service capacity | $8,000/slot | Two pools × capacity × price / useful hours |
| Lane infrastructure | $2,000/lane | Lanes × price / useful hours |
| Warehouse space | $0.012/m²-hour | Width × height × rate |
| Operations | $30/hour | Flat labor and overhead proxy |
| Useful life and period | 20,000 and 2,000 h | Configurable independently |

Hourly cost is the sum. Period cost multiplies by operating hours. Cost per order equals hourly cost × simulated seconds / (3,600 × all deliveries), undefined at zero deliveries. This uses a consistent warm-up through drain cycle. Observation throughput uses a different window. The mean of run-level ratios can differ from the ratio of means. These estimates exclude financing, residual value, power conversion losses, nonlinear wear, downtime penalties and model-specific speed premiums. Repeating a short simulated duty cycle over a period is a scenario assumption. Prices are examples. No vendor or site measurements were supplied.

## 3. Operational experiments

[Raw regional study](../benchmarks/phase8/regions.json) · [Generator and diagnostic](../backend/scale8.py)

Phase 7 exposed two coupled problems. More dispatch slots sent multiple robots to the same service row, and a valid starting footprint did not ensure a clear path from its bay. Phase 8 tests independently operable horizontal transport rows. With paired endpoints, an order keeps its pickup y coordinate through delivery. Optional lane admission presents only the first eligible queue position per unused pickup row to dispatch, retaining each token from assignment through discharge or requeue. Loaded failures retain ownership. The filter scans queued jobs and occupied rows after existing priority sorting. This favors predictable separation at the price of idle slots, head-of-line blocking and lower flexibility. A lane is an operational token. It does not geometrically isolate turnarounds, charging, reserve movement or cross-row assignments. All actual movements still require the original physical checks.

A startup probe checks the first unladen direct connector toward the nearest pickup row against static parked envelopes. Seven of twelve reserve starts on the regular apron encountered blockers, six at wider pitch and eight in the corridor arrangement. The four launch starts were clear. This diagnostic cannot prove absence of a route or guarantee future egress. No vehicle is removed to clear a conflict. A free first connector is a weaker condition than a complete departure, service and return cycle.

Six paired seeds (7, 42, 101, 137, 211, 307), 16 physical robots, 28 × 40 m floor, 12 arrivals/minute, 60/300/120 seconds warm-up, observation and drain. The reference uses four lanes, four active slots, four concurrent service slots per pool, paired endpoints and stationary parking. Each isolated change keeps the other reference parameters fixed.

| Treatment | Departures/h | Cohort completion | Mean observation seconds with >2 loaded robots moving |
| --- | ---: | ---: | ---: |
| Four-slot reference | 458 | 78.5% | 49.5 |
| Two active | 236 | 29.0% | 0 |
| One service slot per pool | 238 | 31.3% | 0 |
| Corridor parking | 458 | 72.5% | 37.5 |
| Wider bay pitch | 458 | 78.5% | 49.5 |
| No lane admission | 380 | 62.6% | 4.7 |
| Cross-row delivery mix | 382 | 60.4% | 6.2 |
| Six lanes, active slots and capacity | 584 | 95.7% | 56.7 |

Loaded concurrency is a count of one-second boundary samples with positive translational speed. It excludes idle grants, rotation alone and empty trips. Four versus two active slots gained 222/h [195.9, 248.1]. Metering versus unrestricted row assignment gained 78/h [64.8, 91.2]. Corridor starts increased observed stationary blocker edges from 5.8 to 37.8 but the paired throughput change was zero [−26.4, 26.4]. The idle-edge proxy checks task ownership and motion after the step. The six-lane treatment combines multiple changes. Six additional runs failed the 12 m height design check and remain in the raw file. This demonstrates productive concurrency above two under paired-row assumptions. It does not establish sustainable capacity under overload, or solve arbitrary parking egress. Shared intersections and long queues remain unresolved.

## 4. Five matched decision studies

Each case uses 40 seconds warm-up, 180 seconds observation and 140 seconds drain. There are four training seeds (7, 42, 101, 137) and six holdout seeds (307, 401, 503, 601, 709, 811). Validation compares the two highest-ranked eligible designs with the manual baseline. Unless varied, use six total robots, three active, four paired rows, lane admission, two service slots per pool, two docks, open floor, apron parking and three orders/minute. Deadlines are 120 seconds after release. Battery capacity defaults to 1,000 Wh.

| Study | Manual → selected | Holdout impact |
| --- | --- | --- |
| [Minimum cost](../benchmarks/phase8/sizing.json) | 6 → 3 robots, all three launch slots retained | $58.12 → $52.04/h. Both averaged 186.7/h and 66.7 s P95. Projected 2,000-hour selected cost $104,080. Redundancy has no demonstrated value in this fault-free case. |
| [Dispatch](../benchmarks/phase8/dispatch.json) | At 4.5/min, 2 active and 1 service slot → 3 active and 2 slots per pool | 203.3 → 253.3/h. Completion 94.9% → 100%. P95 138.3 → 90.7 s. Hourly cost $57.39 → $58.18. |
| [Layout](../benchmarks/phase8/layout.json) | Walled aisle and corridor starts → open apron | 20 → 186.7/h, paired gain 166.7 [90.8, 242.5]. Completion 3.6% → 100%. Baseline latency was defined in only two paired seeds. Do not infer that the baseline was faster from its 30.5 s conditional P95. |
| [Charging](../benchmarks/phase8/charging.json) | At 2/min and 44 Wh, three docks → one, fixed charging retained | $58.25 → $57.90/h. Both 126.7/h and complete. Mean charger utilization 2.0% → 6.2%. Small savings depend on this light duty cycle. No outage resilience is priced. |
| [Robust operation](../benchmarks/phase8/robust.json) | At 2/min, two active → three with two service slots | P95 61.3 → 52.7 s, paired change −8.7 [−23.0, 5.7]. Throughput 133.3 → 130/h. Selection reflects the weighted cost/order and latency objective. The direction of the latency effect remains uncertain. |

For dispatch, the recommendation averaged $0.3465/order [0.2452, 0.4478] on the full cycle. The estimated paired hourly increase was $0.791 [0.784, 0.798]. P95 change was −47.7 s [−70.4, −24.9]. The throughput difference of +50/h [−5.9, 105.9] is inconclusive. During observation even the selected system grew its backlog by 36.7 orders/h, then drained. Four of nine dispatch designs passed training. Three were nondominated under the selected criteria.

The robust shortlist’s selected design completed all holdout cohorts under nominal demand, demand ×1.25, speed uncertainty, the 45 Wh battery cap and a forced failure, tested separately. Respective throughputs were 130, 160, 130, 130 and 130/h. P95 values were 52.7, 60.0, 67.5, 56.3 and 55.7 s. Speed uncertainty increased tail delay the most. No compound shocks were tested. Low realized demand and spare units limit the inference. Neither a single observed pass nor the small scenario set demonstrates reliability in general.

### Search and price sensitivity

[Search comparison records](../benchmarks/phase8/comparison.json) · [Random dispatch run](../benchmarks/phase8/dispatch-random.json) · [Adaptive dispatch run](../benchmarks/phase8/dispatch-adaptive.json)

At search seed 71 both budget-five dispatch runs found the same training winner as all nine evaluations. For a broader check, the [comparison script](../backend/decision_compare.py) replays both selection rules for seeds 0–99 against the complete measured training tables. Each draw sees only outcomes it selected. The target is the best eligible **training score in this measured grid**. These draws vary the search sequence, not the simulated workloads.

| Five evaluations maximum | Grid size | Random hits / 100 | Adaptive hits / 100 |
| --- | ---: | ---: | ---: |
| Sizing | 4 | 100 | 100 |
| Dispatch | 9 | 58 | 62 |
| Layout | 6 | 84 | 97 |
| Charging | 6 | 87 | 75 |
| Robust | 6 | 84 | 98 |

Both selection rules found no feasible dispatch candidate in one draw each. Adaptive search can overexploit a neighborhood, as seen in charging. Use enumeration for these small spaces. Changing the tariff, robot acquisition or service-slot price one at a time to half and twice its default did not change the leading training design in these grids. This is a local assumption check. Nonlinear labor, wear, charging efficiency and resilience could change the selection.

### Statistical and safety boundaries

Throughput counts departures during observation including warm-up carryover. Completion and on-time fractions use the observation release cohort followed through drain. Mean and nearest-rank P95 use completed cohort deliveries. Baseline summaries retain partial and failed outcomes. Intervals use Student t across per-seed values or within-seed differences with joint observations. Missing metrics are excluded from those descriptive estimates and veto feasible ranking. Check n in each estimate. Bounded proportions can have unbounded t intervals. There is no multiple-comparison adjustment. Short runs, reused evaluation tables and selection effects preclude general capacity claims.

There were zero flagged conflicts across 48 successful regional runs and 276 distinct configuration-ID/seed measurements in the seven decision reports after collapsing repeated evaluations. The smallest envelope gap in the latter was 0.0127 m. Different parameter records can induce identical behavior. The probes are not independent safety certifications. No braking limits, safety margins, collision predicates or audit resolution were relaxed.

## 5. Reproduction and next steps

Use a full checkout with Python 3.12 and Node 22, following the README installation. These scripts rewrite the corresponding benchmark JSON including revision and timing. Use a fresh folder for a new study, or rerun against the original folder and revision to resume.

```sh
cd backend
source .venv/bin/activate
python scale8.py .decisions-cli/regions
python decision_cases.py .decisions-cli/studies
python decision_compare.py
python -m pytest -q
cd ../frontend
npm run build
node --experimental-strip-types --test tests/*.mjs
```

[Study definitions](../backend/decision_cases.py) include full inputs. The regional measurements used the 8.1 working tree on the planned Phase 7 base and were committed with that intervention at 27685ed. Decision trials record 3149580. Later additions expose default-equivalent policy selectors and validate published designs. The default Phase 7 scenario modes remain available. To repeat Phase 7 comparisons use its [archived report](SCALABILITY.md) and code at 4f96006.

Automated checks cover concurrent loaded motion, lane ownership, hard constraints, pricing units, missing outcomes, Pareto direction, seeded evaluation budgets, checkpoint resumption, repricing cache hits, holdout vetoes, published layouts and earlier modes. Browser checks covered cancellation, resume, download, a deliberately impossible hourly budget and direct physical replay.

Next, instrument bay-to-corridor escape over multiple movements, build matched tests for shared intersections beyond paired endpoints, and run full-shift studies with charging outages and calibrated service and price inputs. Keep an untouched final evaluation set after choosing search rules and policies.
