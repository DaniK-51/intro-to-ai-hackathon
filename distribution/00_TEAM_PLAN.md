# Smart Rebalancing and Routing of Shared Scooters

Show the stations served by each van, pickup and delivery quantities, the roads driven, and how the van responds to a closure. Record the route sheets, total distance, and last-van completion time for the benchmark runs.

## Responsibilities and handoffs

| Member | Work | Handoff |
|---|---|---|
| 1 · Arina · [Allocation](01_ALLOCATION.md) | Greedy: source, destination, quantity and van | Transfers, stop conversion, balance and capacity tests → 2 and 4 |
| 2 · Iuliana · [Optimization](02_OPTIMIZATION.md) | Tabu Search: order and assignment | Candidate plans, settings and tests → 4, method explanation → 5 |
| 3 · Damir · [Routing](03_ROUTING.md) | A* paths, period weights and closure handling | Router and tests → 1, 2 and 4 |
| 4 · Daniyar · [Simulation](04_SIMULATION.md) | Parallel vans, closure delivery and replanning, CLI | Verified solution, log, metrics and route sheets → 5 |
| 5 · Roman · [Benchmarks and demo](05_BENCHMARK_DEMO.md) | Paired benchmark, visualization and defense materials | Results, demo files, presentation and submission checklist → team |

Members 1–3 own their algorithms and tests. Member 4 integrates the solver. Member 5 verifies the CLI output with the official evaluator and prepares the defense. Everyone should be able to explain their individual contribution and the overall pipeline.

## Conditions and project decisions

- The city is a directed, weighted road graph. A case uses one traffic period: `morning`, `daytime`, `evening`, or `night`. Take the travel time from `travel_minutes[period]` and obey `deadline_minutes`. Standard cases use 150–200 scooters and 2–5 initially empty vans with capacity 10. Read truck capacity and start nodes from JSON. Loading and unloading are instantaneous. Charging is automatic. No depot return is required.
- Prefer complete feasible solutions. Among these, minimize total distance, then makespan. The course requires distance minimization and both metrics. Makespan as a tie-break is a team decision.
- Greedy supplies a baseline, Tabu Search improves order and assignment, and A* finds traffic-aware paths and alternatives after closures. The complete plan is heuristic.
- Sources are the Week 14 lecture slides (15–25), the v2 benchmark archive and manifest, the common comparison rules, and the supplied visualizer guide.

## Module contracts

| Module | Input and output |
|---|---|
| `routing.py` | `make_router(case)` returns a router. `path(from_node, to_node, closed_edges=frozenset())` returns `Path(edge_ids, minutes, distance_km)` or `None` if unreachable. Same-node paths are empty with zero cost. The initial planner passes no closures. |
| `allocation.py` | `build_greedy(case, router) -> Plan`. A `Plan` maps each truck ID to a list of transfers. Each transfer has a unique `id`, `from_station_id`, `to_station_id` and `count`. `to_stops(plan)` returns `{"routes": [...]}` with stop plans. |
| `optimization/optimization.py` | `improve(case, plan, router, *, seed, budget) -> list[Plan]`. The budget caps neighbor evaluations. Candidates contain each original transfer once and own their route lists. The CLI also evaluates the original Greedy plan. |
| `simulation.py` and `solve.py` | `simulate(case, stop_plan, router) -> (solution, reroute_log)`. Simulation delivers closures during movement. The official evaluator checks emitted paths. The CLI writes solution and log for the selected complete candidate. |

Each transfer picks up an integer quantity at one source and immediately delivers the same amount at its destination. The van finishes the pair before starting another. Source withdrawals are bounded by initial surplus. Deliveries cover the initial deficit, including when multiple vans serve the same destination.

The Solution JSON has exactly one top-level field, `routes`. Each route has `truck_id` and `stops`. Each stop has a station ID and zero or more nonnegative integer service amounts (`pickup`, `drop`). A missing amount is zero. In full-solution mode, include `edge_ids` for every leg from the start onward and use `[]` for same-node stops. Use station IDs in stops and node IDs during pathfinding. Drop before pickup. Keep the `{"reroutes": [...]}` log separate.

## Integration and evaluation

1. Confirm interfaces. Members 1–3 can start independently using router or plan fixtures. Member 4 can start with control stop plans. Member 5 can open the archive example and prepare the benchmark runner and presentation.
2. Connect allocation, A* and simulation. Verify a complete Greedy result on the closure control and ordinary easy, medium and hard cases. Observe an event delivered after the start and a real change to the remaining path.
3. Add Tabu Search candidates. Judge them using actual replay metrics. If none improves the baseline, retain complete Greedy. Record incomplete cases and errors separately.
4. Freeze the evaluator, source revision, search settings and scenario set. Compare both modes on the same cases and deadlines. The full-solution table requires explicit `edge_ids`. An optional stop-plan table may use the official router for every method, with `edge_ids` omitted. Calculate distance and time means only on paired complete cases.
5. The benchmark validates the driven route. To demonstrate replanning, show receipt of an event during simulation, the previous remaining path, the recalculation point and the new route. Replay that solver output in HTML. The control case should finish in 8 minutes with 4.9 km and no remaining deficit.

## Defense and submission

| Course deadline | Action |
|---|---|
| 2 December, 19:00 | Confirm the combined Telegram allocations PDF includes the team name, five members and their IU emails. |
| 3 December, 08:50 | One member submits `TeamName.PDF` to Moodle. Include the repository source link and follow the course’s repository visibility instructions. |
| 3 December, 10:30 | Check the defense queue and room. |
| 3 December, 11:00 onward | Attend in person unless formally excused. Defense lasts up to 10 minutes, followed by 5 minutes of questions. |

The presentation needs the actual contributions of all members, including inactive members if applicable, the algorithms, benchmark results, Pros & Cons, Future Work, the repository source URL, and any extra functionality used from other teams. Rehearse the terminal and browser demo within the 10-minute slot.

See the [verified benchmarks](../benchmark_results/README.md), [demo](../demo/README.md), and [defense runbook](../defense/README.md).
