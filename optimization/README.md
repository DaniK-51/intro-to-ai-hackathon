# Member 2 — Optimization / Tabu Search

Implemented from scratch according to `00_TEAM_PLAN.md` and `02_OPTIMIZATION.md`. Only the Python 3 standard library is used. The module does not depend on the previous CityFlow implementation, GA, external optimizers, custom allocation/routing/simulation functions, or benchmark.py.

## Files to hand over to the integrator (Member 4)

- `optimization.py` — the only new production module; place it alongside `allocation.py`, `routing.py`, and `simulation.py`.
- `tests/test_optimization.py` and `tests/test_benchmark_replay.py` — standalone unit tests.
- `test_support.py` — shared test fixtures, transfer identity helpers and archived-plan conversion.
- `benchmark_smoke.py`, `benchmark_replay.py`, and `TEST_REPORT.md` — separate reproducible verification with the unchanged evaluator; the replay adapter is test-only.
- Generated CSV files and unit test logs are kept outside the repository to avoid committing bulky or stale artifacts.
- `DEFENSE.md` — an explanation of the algorithm and an illustration for Member 5.

### Interface contract

```python
from optimization import improve

candidates = improve(case, plan, router, seed=42, budget=2000)
```

- `case`: the original v2 JSON, particularly `stations`, `trucks`, and `deadline_minutes`.
- `plan`: a mapping `truck_id -> list[Transfer]`. Transfer is an object with the attributes `id`, `from_station_id`, `to_station_id`, and `count` (for example, Member 1's dataclass or namedtuple). Identifiers must be unique; the objects are not modified. Empty routes may be omitted from the input dictionary.
- `router.path(from_node, to_node, closed_edges=frozenset())` returns a `Path` object with the attributes `edge_ids`, `minutes`, and `distance_km`, or `None`. Only an empty set of closures is passed during static evaluation. The router selects the weights for the current period; `optimization.py` does not replace them.
- The function returns a list of up to five distinct candidates, sorted by the static `(distance_km, makespan_minutes)` score. Ties are resolved lexicographically by internal transfer indices, with vans ordered by their sorted IDs. Each candidate includes all vans, even those with empty routes, and contains new route lists. The Transfer objects themselves are shared as read-only objects (according to the route-list contract), so they should not be edited during simulation.
- The original Greedy plan is not included in the candidates because the CLI evaluates it separately. Candidates with equal or higher static costs may be returned: their ranking may change on the dynamic graph. An empty list is a normal result when there are no distinct feasible plans or when the budget is zero.
- An invalid initial plan (duplicate IDs, unknown stations or vans, incomplete rebalancing, invalid capacity, nonzero `initial_load`, static unreachability, or a missed deadline) raises `ValueError`. This is expected only if the assumption of a valid Greedy plan is violated. An invalid Plan type raises `TypeError`. Do not suppress these errors during integration.

### Integration example

Example for the team (this does not replace Member 4's `solve.py`):

```python
from allocation import build_greedy, to_stops
from routing import make_router
from optimization import improve
from simulation import simulate
# Import the unchanged official benchmark.evaluate using your project's layout.

router = make_router(case)
greedy = build_greedy(case, router)
plans = [greedy, *improve(case, greedy, router, seed=42, budget=2000)]

# evaluate is the original benchmark v2 function, imported in solve.py.
valid = []
for index, plan in enumerate(plans):
    try:
        solution, reroute_log = simulate(case, to_stops(plan), router)
        if any('edge_ids' not in stop for route in solution['routes']
               for stop in route['stops']):
            raise ValueError('Explicit edge_ids are required')
        metrics = evaluate(case, solution)
    except ValueError:
        # Record rejected plans in integration logs.
        continue
    if metrics['complete']:
        valid.append((metrics['distance_km'], metrics['makespan_minutes'],
                      index, solution, reroute_log, metrics))
if not valid:
    raise ValueError('No complete evaluated solution')
best = min(valid, key=lambda x: x[:3])
# Save best[3] as Solution JSON and best[4] as a separate reroute log.
```

No static score replaces the result of `evaluate`. If the Greedy plan is complete, the selected solution is no worse than Greedy according to the agreed lexicographic criterion, because Greedy is also included in the comparison. This does not mean that every selected solution improves both metrics.

## Algorithm

A state consists of ordered sequences of unique, indivisible transfers assigned to vans. A transfer is atomic: pickup at the source station followed by drop-off of the same quantity at the destination station. The van is empty between transfer pairs, so checking `count <= capacity` is sufficient to enforce the capacity constraint. Checking the initial aggregate quantities ensures balance and sufficient stock regardless of the order in which the pairs are executed.

The static route evaluation includes the path from the van's starting position to the source of the first pair, the path from source to destination within each pair, and the path from the previous pair's destination to the next pair's source. No extra stops or return to a depot are required. For each leg, the exact `minutes` and `distance_km` values returned by `router.path` are used, even when the fastest path is not the shortest in kilometers. Unreachable paths, capacity violations, and missed static deadlines exclude a neighbor. Total distance is the sum of the vans' distances, and makespan is the maximum route duration. Solutions are compared by the pair `(distance, makespan)`, in that order.

At each step, the neighborhood consists of three move types: relocating a pair within a van's route, relocating a pair between vans, and swapping two pairs (including within the same route). The move list is shuffled using a fixed seed, and up to 80 distinct neighbors are evaluated per iteration within the overall budget. The best admissible neighbor among those examined (not necessarily the entire neighborhood) is selected; a deterioration relative to the current state is allowed. Direct reversal is restricted by tabu memory: removed directed adjacencies between neighboring transfers, including the start and end of each van's route, are remembered for five accepted moves. A move that restores such an adjacency is forbidden unless it strictly improves the global best score (aspiration). The current plan and the best plan are stored separately. A separate archive stores up to five of the best distinct feasible neighbors, including evaluated neighbors that were not accepted into the search trajectory. The original Greedy plan is excluded from the archive.

### Settings for the first integration run

| Parameter | Value |
|---|---:|
| `seed` | 42 |
| `budget` | At most 2000 neighbor evaluations |
| `TABU_TENURE` | 5 accepted moves |
| `NEIGHBORS_PER_STEP` | At most 80 distinct neighbors |
| `MAX_CANDIDATES` | 5 |
| Route-cost cache | 8192 LRU entries per run |
| Deadline tolerance | 1e-9 minutes (as in benchmark v2) |

The local counter `sampled` counts neighbors examined in the current iteration; `budget_spent` counts neighbor evaluations over the entire search. The budget counts all distinct neighbors evaluated within an iteration, including infeasible and tabu neighbors. Evaluating a state again in another iteration consumes the budget again; the initial evaluation of the Greedy plan is not counted as a neighbor evaluation. The search stops early if no moves are available or none of the examined neighbors is admissible. The seed ensures reproducibility when the router is deterministic. The path cache is local to each run, keyed by ordered node pairs, and also stores unreachable results; only affected routes are recalculated. Wall-clock time is not used as a stopping criterion, so the number of evaluations is reproducible.

## Running the tests

From the directory containing `optimization.py`:

```bash
python -B -m unittest discover -s tests -v
```

The official benchmark directory must contain the original `benchmark.py` and `manifest.json`. The optional `--team-dir` directory must contain the actual team modules under their import names (`allocation.py`, `routing.py` and, for production simulation, `simulation.py`). If the team has nested folders, stage copies of the actual modules in a temporary directory, or adapt the imports to the team's layout. Do not copy the temporary test modules into the production package.

**Actual Member 1 + Member 3 integration, with independent test replay:**

```bash
python -B benchmark_smoke.py /path/to/benchmarks_v2 --team-dir /path/to/team_modules --output smoke_results.csv
python -B benchmark_smoke.py /path/to/benchmarks_v2 --team-dir /path/to/team_modules --all --output full_results.csv
```

This mode calls the actual `allocation.build_greedy`, `allocation.to_stops` and `routing.make_router` functions. The test-only replay constructs explicit edge paths, reveals closures at the current simulation time and recalculates affected remaining paths at node arrival. The original evaluator validates the result. The actual Member 4 simulator was not supplied; this does not certify it. See `TEST_REPORT.md` for measured results.

**Final Member 4 integration (when available):**

```bash
python -B benchmark_smoke.py /path/to/benchmarks_v2 --team-dir /path/to/team_modules --team-simulation --case edge_closure_detour --case easy_daytime_s11 --output team_integration.csv
```

This uses the real `simulation.simulate(case, stop_plan, router)` instead of the test replay. Extend with `--all` after the control and ordinary cases pass. The original evaluator still checks every candidate with explicit `edge_ids`. The `mode` column distinguishes the test modes. If the simulator is absent, the flag fails rather than silently falling back.

**Separate legacy stop-plan comparison (optional):**

```bash
python -B benchmark_smoke.py /path/to/benchmarks_v2 --output archived_stop_plan_results.csv
```

This mode uses the archived Greedy and the evaluator's router, and omits `edge_ids`. Do not mix its results with the explicit-edge comparison. All tests require only the standard library. `estimate_plan()` is an optional static-estimate helper for diagnostics and tests; the integrator only needs `improve()`.

The supplied routing implementation reads coordinates as `x` and `y`, whereas v2 cases use `x_km` and `y_km`. For those cases the router uses its documented zero-heuristic fallback (equivalent to uniform-cost search for travel time). This preserves valid fastest paths but may reduce search efficiency. No changes were made to another member's code.

## Limitations

The sources, destinations, and quantities of the original batches are fixed. The search does not split or merge batches, change the overall scooter allocation, combine loads from multiple batches at the same time, optimize the actual edge-level paths, or use future closures. Tabu Search is a heuristic and does not guarantee a global optimum. Static time estimates differ from actual times after closures; this is precisely why multiple candidates are returned and Greedy is retained. The standalone unit tests use contract-compatible test doubles; the new explicit-edge tests use the supplied actual allocator and router, with a test-only replay in place of Member 4's unavailable simulator. Authorship and the use of AI assistance should be reported according to the team's actual contributions.
