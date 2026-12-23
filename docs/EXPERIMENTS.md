# Experiment workspace and headless runner

Start FastAPI and Vite as described in [the README](../README.md). Open [Experiments](http://127.0.0.1:5173/?mode=experiments) from Physical warehouse. The initial study is the checked-in six-seed data. Choose a family and metric, then a row for its configuration, per-seed outcomes and unadjusted 95% interval. A dash means undefined. An error row retains the input and reason. The denominator of the progress bar includes failed trials.

Edit the named case map, set a sweep axis, seeds, workers and recording mode. New runs use consecutive seeds starting at 42. The sweep overrides that field in **every** case. For paired alternatives define the changing factor in the case map and sweep a different field. Local history is stored under backend/.experiments. Leave the server running while navigating away. Resume uses the original revision and settings. Retry targets failed trials. Export buttons download the whole batch including filtered-out groups. Each non-metrics run also offers its trace.

## Run from Python

From backend in the project environment, save this example as /tmp/robofleet.json.

```json
{
  "cases": {
    "apron": {"active": 2, "placement": "apron"},
    "road": {"active": 2, "placement": "corridor"}
  },
  "axes": {"fleet": [16, 64], "rate": [3, 5]},
  "seeds": [7, 42, 101],
  "workers": 3,
  "mode": "sampled",
  "every": 10,
  "retries": 1
}
```

```sh
python -m warehouse.lab.runner /tmp/robofleet.json .experiments-cli/trial
python -m warehouse.lab.runner /tmp/robofleet.json .experiments-cli/trial --retry
```

One case, one seed and no axes give a single trial. Multiple seeds give replications. Axes form a Cartesian product. The example produces 24 matched trials. The same seed drives independent named arrival, endpoint, service, priority, placement and vehicle streams. Different decisions can consume different draws. Batch comparison holds all unspecified case defaults fixed. The first named case supplies the control at each axis combination. Summary exports include per-metric paired differences over jointly observed seeds. The published study uses its own explicit controls. A custom analysis can join .result records by case, swept values and seed. Changing demand changes the realized stream. Time-limited solver fallback can vary near the cutoff.

Use Ctrl-C to stop or create a file named cancel inside the run directory. Repeat the command to resume. The CLI clears that flag on startup. Leave the output directory in place. No in-flight robot state is checkpointed. An interrupted trial restarts from its seed. Completed results are skipped. --retry includes previously failed trials. Use a fresh directory for changed inputs or revision. Do not run multiple schedulers in one directory.

## Design parameters

The [design schema](../backend/warehouse/lab/design.py) generates finite-motion scenarios. The standard physical API still accepts arbitrary physical layouts. The lab currently uses generated designs.

| Setting | Meaning |
| --- | --- |
| fleet, active | 1–200 physical units and dispatch slots. Choose active no greater than fleet. Two lane leaders start upstream on a default two-lane floor. The ordered roster fills remaining slots from listed robots. |
| width, height, pitch | Metres. Starts use a reserve apron below the work lanes. Larger pitch consumes more space. A failed packing check means this generator cannot fit that pattern. |
| placement | apron, corridor or seeded random. Corridor fills work spines first, then reserve spaces. Parking changes initial placement with the same endpoint and order streams. |
| lanes, capacity | Distributed pickup and drop pairs 10 m apart along each lane, independently sampled endpoints. Shared pickup and delivery pools each allow capacity concurrent services across distinct berths. Capacity cannot exceed lanes. |
| topology, corridor | open, aisle with solid side walls, or loop with separate eastbound and return direction zones. Corridor is wall separation in metres for aisle. Each loop direction band uses half that width. Zone compliance depends on swept footprint. A loop does not force use of the band outside its extent. |
| mixed, restricted, chargers | Alternate differential and omni drives. Restriction reserves the first charging zone for model D. Set enough reachable alternatives. Docks are spaced along the left edge. |
| fault, rate | Force the first robot to fail one third into observation. Rate is arrivals per minute. Other stochastic failures default off. |
| warm, observe, drain | Integer seconds, total at most 1,000. Order generation stops before drain. All generated orders have a 120-second deadline. |
| access, strategy | Nested physical policy overrides. Defaults use scheduled access and clear parking. Use staging designated to use downstream waiting positions. Set strategy.routing to orthogonal to add checked corners. Dynamic selection replaces launch order when dynamic is true. Explicit roster takes precedence. The active field supplies maximum. |

Parking/staging positions must be distinct, accessible by at least one robot under static planning and clear of ports. Live relocation also requires a valid direct connector, charger reserve and swept admission. Some densely packed bodies will be unable to depart without other movements. Valid spawn geometry does not establish operational reachability.

## Execution and storage

The [scheduler](../backend/warehouse/lab/runner.py) writes a job per isolated interpreter, bounds concurrent children by requested workers, six and available logical CPUs minus one (minimum one), and limits full recording to two workers. It sets common numerical thread counts to one. One local API batch can run at once. CLI invocations have independent budgets. Use a single local API process. This is a trusted local workspace with no multi-user authentication or distributed locking. A failed process produces an error result and retry history. Progress and result JSON are atomically renamed within the output folder.

- batch.json stores inputs and revision. Each result has seed, case, inputs, SHA-256 configuration hash and a job ID including revision and recording settings. Git revision identifies HEAD, so run from a clean checkout for archival use. status.json reports the scheduler state. summary.json groups successful observations and counts errors separately. failures.jsonl preserves failed attempts. Peak memory is per-process resident high-water mark on macOS or Linux.
- Metrics mode runs the same physical steps, independent envelope audits, frame accounting and service observer. Only the current frame is required. The engine retains the event list and an aggregate time series through the trial. Events mode adds the ordered event log. Sampled mode also stores every Nth frame and the last frame. Full mode writes all frames and diagnostics. Compressed JSON Lines starts with job and layout followed by frame, events or diagnostics records. Read with gzip.open(path, "rt") and json.loads per line.
- Replay samples and trajectory plan serialization are skipped between recorded frames. Dynamics, timed reservations, emergency stops, clock advancement and service execution are unchanged. Trace bytes exclude separate checkpoint metadata. Full trace volume still scales with robots, time and conflict intensity. Worker caps limit concurrency without enforcing an operating-system memory quota.
