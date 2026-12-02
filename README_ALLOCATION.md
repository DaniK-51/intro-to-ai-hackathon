# Allocation — Greedy baseline

Participant 1 module for Smart Rebalancing and Routing of Shared Scooters.
Implemented according to `00_TEAM_PLAN.md` and `01_ALLOCATION.md`.
Python 3; no third-party dependencies. Copy `allocation.py` into the team repository.

## Integration

```python
import json
from allocation import build_greedy, to_stops
from routing import make_router  # Participant 3 supplies this module

with open('benchmarks_v2/cases/edge_parallel_vans.json', encoding='utf-8') as f:
    case = json.load(f)
router = make_router(case)
plan = build_greedy(case, router)
stop_plan = to_stops(plan)
```

`Plan` is a dict mapping truck IDs to lists of immutable `Transfer` objects. Every transfer has `id`, `from_station_id`, `to_station_id`, `count`. For Tabu Search, copy the route lists before changing them:

```python
candidate = {tid: list(route) for tid, route in plan.items()}
# Move or reorder a Transfer without changing its ID or amount.
```

`to_stops(plan)` produces strict v2 stop JSON without `edge_ids`, ready for Participant 4. Each pair is a pickup followed immediately by delivery. Idle vans have empty lists. Participant 4 supplies explicit paths and a separate reroute log. `examples/example_plan.json` is a serialized illustration, not the in-memory Python type; deserialize with `Transfer(**entry)` if needed.

## Algorithm

1. Calculate each station balance `available - target` without modifying the input.
2. Process initial deficits from largest to smallest (station ID breaks ties).
3. For each deficit, consider every remaining surplus station and truck. Get the two paths from the injected router. Skip unreachable paths and candidates whose estimated finish exceeds the deadline.
4. Transfer `q = min(surplus, deficit, capacity)` scooters. Choose the candidate with the lexicographically smallest `(finish_time, distance_per_scooter, truck_id, source_id, q)`.
5. Update balances, truck position and estimated completion time; repeat. Each trip starts and ends empty.
6. Raise `AllocationError` with the station and remaining deficit if no candidate can finish.

Estimated finish = previous truck finish + approach minutes + delivery minutes. Distance per scooter = (approach km + delivery km) / q. Distances and times come from the router for the case period. Initial planning passes an empty closure set; future closures are intentionally not used. Estimates are preliminary, not final simulated results. A greedy failure does not prove that no feasible global plan exists. Greedy does not guarantee minimum distance or minimum makespan. The team’s final selection criterion (distance, then makespan) belongs to optimization/integration, not this baseline.

## Verification

Place the provided, unmodified `benchmarks_v2` folder next to these files (extract the original ZIP). Run:

```bash
python -m unittest -v test_allocation
python check_benchmarks.py
python benchmarks_v2/benchmark.py evaluate examples/example_case.json examples/example_stops.json
```

Alternatively set `BENCHMARK_DIR` to the extracted folder's path (PowerShell: `$env:BENCHMARK_DIR = 'path/to/benchmarks_v2'`).

Actual checks: 9/9 unit tests passed; all 1,000 manifest cases passed invariants and returned `complete: true` using the official evaluator's automatic path mode. `allocation_results.csv` contains the results. TestRouter wraps the official RoadGraph only for independent tests; it is not the team's A* implementation. These are **stop-plan-only** results, not full explicit-path results, and must not be mixed with the team's full-solution comparison. Dynamic replanning and final metrics with the team's A* must be verified by Participant 4.

## Slide text (English)

**Greedy Allocation.** We compute the difference between available and target scooters for every station. For each deficit, we evaluate all surplus stations and vans. The next transfer is assigned to the van that can finish the delivery earliest, with distance per scooter as a tie-breaker. Each transfer moves at most the van capacity. We update station balances and the estimated van position and time after each assignment. This produces a deterministic feasible starting plan for Tabu Search on the tested benchmark. The main limitation is that local decisions do not guarantee globally optimal routes.
