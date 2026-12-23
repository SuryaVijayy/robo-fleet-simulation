# Phase 5 architecture and mathematical model

**Scope.** This is a deterministic warehouse simulation safety model. It is not a certified physical robot safety system. The ideal benchmark and finite models answer different questions. No global routing, recovery, throughput or real-world safety guarantee is implied.

## Running an experiment

Use the [local setup](../README.md) and open [Physical warehouse](http://127.0.0.1:5173/?mode=physical). Select each robot under Robot motion and set the model, posture and limits. The demo mixes two differential trucks and an omnidirectional unit. Select Ideal for every unit to use the coordination baseline. Old physical inputs without motion fields take that same path. The existing physical API, CLI and batch routes accept the extended schema. From backend with the environment active, run the example or reproduce the study.

```sh
python -m warehouse.physical ../benchmarks/kinematics/example.json /tmp/fleet5 --diagnostics
python kinematics_benchmark.py
```

POST a layout to `/api/physical/simulate?diagnostics=true` to record reservation changes, realized speed factors, nominal and revised arrivals, coordination and disruption traces. The headless CLI enables a separate clearance audit. API simulation normally skips that expensive audit. A null minimum gap indicates unavailable clearance data. Use the audited runs for safety comparisons. Batch accepts named scenarios and distinct seeds as in [operations](OPERATIONS.md). Timings are external observations excluded from deterministic state.

## Responsibilities and runtime state

* `physical/layout.py` accepts versions 4 and 5. The presence of any finite drive selects the kinematic adapter. All-ideal simulations retain Phase 4 semantics, including its integer fault clock and instantaneous turns. Use at least one finite drive for fractional interruptions and job heading constraints. Mixed groups apply the new planning and dispatch policy to every robot and whole-sweep exclusion to ideal pairs. The access-control profile name remains separate from the drive type.
* `motion.py` defines limits, body constraints and instantaneous state. `trajectory.py` creates analytical legs. `lattice.py` uses the existing geometry planner, builds feasible connectors and scores time or energy. `timed.py` owns reservations. `budget.py` chains pickup, delivery and return estimates. `kinetic.py` joins these to Phase 3 queues, charges, repairs and one-second decision boundaries and Phase 4 coordination.
* Continuous state is (x, y, θ, v, φ, ω, a, α), with x right, y down in meters, θ clockwise from east, v nonnegative path speed, φ travel bearing and ω signed yaw rate. Acceleration is along travel direction. Time is seconds and angles radians. Linear velocity components are v(cos φ, sin φ). Each active leg stores both ramps, starting pose, start time, target and limits. The engine records elapsed fraction, velocity, acceleration, predicted stopping pose and emergency state.
* `substeps` selects 1–50 samples per second (default 5). At integer boundaries the single writer handles demand, failures, assignment, resource grants, priorities and admission. Within the second all robots advance to the same ordered sample or disruption time before handling that event. Analytical evaluation clamps at exact arrival. Service, new legs and dispatch wait until the next decision boundary. Arrival and work completion can therefore differ by up to one decision interval per stop plus service. No Euler drift accumulates. Sampled histories and numerical quadrature of those histories still depend on resolution.
* React displays the last available backend sample, including yaw and the projected stop. Dashed geometry is intended routing. The timing list describes the active planned segment at the start of that second. A disruption can supersede it. The teal trail and 20-second charts are observed history for the selected robot. Orange shows a conservative visual capsule and stop outline. Charts report path speed and signed tangential acceleration. Playback speed never changes dynamics. Original all-ideal replay retains linear interpolation.

## Drives and trajectories

`speed_m_s` and `reverse_m_s` cap positive and negative longitudinal travel. `accel_m_s2`, `brake_m_s2`, `yaw_rad_s` and `yaw_accel_rad_s2` bound the corresponding ramps. With payload fraction f = kg / rated kg (zero for a zero-rated empty robot), limits scale by 1 − (1 − loaded_factor) f. Overload is rejected during dispatch. Default full-load factor is 0.8.

Ideal uses the historic constant-speed model. Omni supports translation with fixed body yaw, independent pivots and simultaneous translation and yaw. Negative longitudinal projection uses the reverse limit. Simultaneous yaw uses the lower speed cap. Differential primitives satisfy v sin(φ − θ) = 0. They use straight forward or reverse motion and finite pivots at zero speed. Equivalent wheel linear speeds are v cos(φ − θ) ± ω track_m / 2. Track width sets this mapping. There is no independent tire torque or wheel saturation model. These drives pivot in place, so min_radius_m accepts only zero. A future steering model needs a new Drive implementation, curved primitives, steering state and swept bounds. Positive-radius steering and forklift load geometry are unsupported.

For length D, speed cap V, acceleration a and braking magnitude b, peak speed is

```text
u = min(V, sqrt(2D / (1/a + 1/b)))
t₁ = u/a,  t₃ = u/b,  t₂ = max(0, D/u − (t₁ + t₃)/2)
T = t₁ + t₂ + t₃
```

A zero-length ramp has zero duration. A short leg has triangular speed (t₂ = 0). Otherwise speed is trapezoidal. During acceleration, x = at²/2 and v = at. During cruise, x = u(t − t₁/2) and v = u. During braking, x = D − b(T − t)²/2 and v = b(T − t). Position is origin plus x times the travel unit vector. Rotation applies the same equations to the shortest signed angular change with symmetric angular limits. Serial durations add, parallel durations take the maximum. Compatible collinear waypoints on a geometric polyline merge into one continuous profile. Direction changes, separate lattice primitives, service locations and docks use rest boundaries. There is no rolling corner, jerk limit, wheel slip, inertia coupling or lateral drift.

## Planning and cost

Direct connectors check heading options, padded footprints, turns, one-way rules and access. Optional order fields `pickup_heading` and `delivery_heading` specify final yaw, including a pure terminal pivot if needed. For a detour the Phase 4 visibility and sampled planner proposes geometry. A dynamic program compares feasible arrivals by heading along that polyline. An unsuccessful proposal triggers bounded search on (sampled center, incoming body heading), with up to eight grid directions plus a connection to the rounded center and exact goal connectors. Reverse uses a separate body heading. A timed objective uses straight-line distance divided by the larger speed cap as a queue heuristic. Energy uses zero heuristic. The first feasible goal connection ends search. A direct or cached route can preempt a better alternative. Static estimates omit future conflicts, queue delays and faults.

Geometry is bounded at 400 expansions and fallback at 120. An unreachable result concerns the sampled graph. Budget exhaustion is inconclusive. Costs for K expansions with B candidate transitions are approximately O(K B log(K B)) plus polygon operations and copied path prefixes, which can add quadratic work. Polyline scoring costs O(L H²) for L legs and H posture alternatives per layer before path copying and cost summation. Caches are per engine with 4,096 itinerary entries and 16,384 edge options in addition to geometry caches. Profiles are immutable cache keys. Direct recovery edge enumeration is separate from planning-query timers.

Nearest and batch scoring in a finite fleet use predicted cost through delivery, including handling. FIFO retains queue priority. Energy eligibility includes a feasible return berth. Cargo status changes after loading and unloading. Failed routes can leave work queued. Power save protects estimated reserves when idle. Disturbances and replanning may strand a robot, in which case charging requests can log `stranded`.

## Time-dependent reservations and disturbances

All static checks from Phase 4 remain. Fixed-yaw translation uses the convex hull of the padded endpoint polygons. A pivot uses the circumscribed padded diagonal disk. Parallel rotation sweeps that disk along the interval. A full-leg spatial hash narrows dynamic candidates. `reservation: whole` excludes all overlapping sweeps. The default timed mode recursively bisects ambiguous overlapping intervals through the later arrival with the earlier endpoint held. Unresolved overlaps at depth 10 or span ≤ 0.025 s are refused. Up to 2,047 interval nodes per pair are possible. Whole sweeps are retained for closures, mixed ideal interactions and existing emergency stops.

A stop from speed v travels v²/(2b) in v/b seconds. Signed angular displacement is ω|ω|/(2α). For nominal travel, the derivative of position along the leg plus stopping distance is v(1 + a_signed/b) ≥ 0. Thus a slice from its starting position through the right endpoint's projected stop bounds every intervening straight stop. The turn disk covers all intermediate headings. These bounds include both participants and reject touching. They are independent of the displayed substeps. They rely on exact event observation and immediate reaction, monotonic legs and braking at least as strong as the configured nominal bound. The optional audit separately tests executed interval sweeps, refining spatial overlaps down to 1 ms. Reported positive clearance is a conservative lower bound between padded robot envelopes. An unresolved audit overlap counts as a possible collision. Static feasibility is checked at admission.

Seeded cap factor 1 − U(0, variability) is drawn once per candidate route and reused through blocked retries. The realized profile is reserved before movement, allowing delay relative to the nominal plan without exceeding the maximum. This differs from the symmetric Phase 4 speed draw. `delay_times_s` injects unexpected mid-leg slowdowns modeled as a controlled stop then retry. `failure_times_s` adds fractional faults to integer `failures` and the operating-time reliability clock. At an interruption, lock immobilizes at the actual pose. Brake uses the current speed and yaw rate, multiplying braking magnitudes by emergency_factor ≥ 1. The controller invalidates the old reservation, holds the new stopping sweep and recursively stops trajectories whose remaining sweeps intersect it. Unaffected plans stay committed. Poses are held after stopping. Repairs resume at an integer decision boundary after repair and stopping finish. This model excludes unobserved delays, sensor noise, brake failure and communication latency.

Persistent wait edges, strongly connected groups, age priorities, repeated-position tracking, cooldowns and three-attempt leases remain. A retreat must pass the drive connector, eight-second duration, energy, floor and reservation checks. A stalled group can exhaust recovery. A single long leg can hold access while a shorter sequence could have progressed. Dependencies and recurrence are heuristic diagnoses.

## Energy

The finite model uses watt-hours, seconds, meters and radians. With a payload multiplier M = 1 + payload_penalty f, consumption over elapsed motion is

```text
E = idle_wh_s · t + M (translation_wh_m · x + rotation_wh_rad · |Δθ|
    + accel_wh_v2 · Σ positive changes in v²
    + brake_wh_v2 · Σ magnitudes of negative changes in v²)
```

The default coefficients are 0.04 Wh/s, 0.35 Wh/m, 0.06 Wh/rad, 0.06 and 0.02 Wh per (m/s)², and payload penalty 0.3. The reserve uses full-speed work and bounds idle power using duration divided by (1 − variability). Actual debit uses differences of cumulative work at sample times. Idle and service retain reserve protection. Lock has no braking work. No regeneration, angular acceleration energy, thermal model, battery aging or measured hardware calibration is assumed. Phase 4 uses moving time times move_wh_s. Comparing energy across those models is a sensitivity exercise.

See the [engineering report](../benchmarks/kinematics/README.md) for matched observations and limitations.
