# Iuliana Giliazutdinova — Optimization / Tabu Search

Implemented from scratch according to `00_TEAM_PLAN.md` and `02_OPTIMIZATION.md`. Only the Python 3 standard library is used. The module does not depend on the previous CityFlow implementation, GA, external optimizers, custom allocation/routing/simulation functions, or benchmark.py.

## Files to hand over to the integrator (Daniyar Fairushin)

- `optimization.py` — the only new production module; place it alongside `allocation.py`, `routing.py`, and `simulation.py`.
- `tests/test_optimization.py` — standalone unit tests of the interface.
- `benchmark_smoke.py`, CSV files, and `TEST_REPORT.md` — a reproducible, separate verification using the original evaluator (stop-plan-only mode).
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

The budget counts all distinct neighbors evaluated within an iteration, including infeasible and tabu neighbors. Evaluating a state again in another iteration consumes the budget again; the initial evaluation of the Greedy plan is not counted as a neighbor evaluation. The search stops early if no moves are available or none of the examined neighbors is admissible. The seed ensures reproducibility when the router is deterministic. The path cache is local to each run, keyed by ordered node pairs, and also stores unreachable results; only affected routes are recalculated. Wall-clock time is not used as a stopping criterion, so the number of evaluations is reproducible.

## Running the tests

```bash
python -m unittest discover -s tests -v
python benchmark_smoke.py /path/to/benchmarks_v2 --output smoke_results.csv
python benchmark_smoke.py /path/to/benchmarks_v2 --all --output full_stop_plan_results.csv
```

On Windows, `python benchmark_smoke.py benchmarks_v2 --output smoke_results.csv` can be used after extracting the archive alongside the test script. The path must point to the folder containing the original `benchmark.py` and `manifest.json`. The tests do not require third-party packages. The test adapter reads the archived Greedy plans and returns a Path object through the original RoadGraph. For every compared plan, the test script calls the same original `evaluate` function without `edge_ids`. The official evaluator independently constructs fast paths and handles closures. This mode measures stop-plan quality; **it is not the final team full-solution benchmark** and does not verify Member 3's or Member 4's own routing or replanning. The team's results must be recalculated after integration.

## Limitations

The sources, destinations, and quantities of the original batches are fixed. The search does not split or merge batches, change the overall scooter allocation, combine loads from multiple batches at the same time, optimize the actual edge-level paths, or use future closures. Tabu Search is a heuristic and does not guarantee a global optimum. Static time estimates differ from actual times after closures; this is precisely why multiple candidates are returned and Greedy is retained. The initial tests used contract-compatible test doubles, as the actual team modules were not yet available. Authorship and the use of AI assistance should be reported according to the team's actual contributions.
