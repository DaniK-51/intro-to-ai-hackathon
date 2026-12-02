# Allocation — Greedy baseline

Participant 1 module for Smart Rebalancing and Routing of Shared Scooters.
Implemented according to `00_TEAM_PLAN.md` and `01_ALLOCATION.md`.
Python 3; no third-party dependencies. The runtime module is `allocation.py`; the other Python files are verification tools.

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
4. Transfer `q = min(surplus, deficit, capacity)` scooters. Choose the candidate with the lexicographically smallest `(finish_time, distance_per_scooter, truck_id, source_id)`.
5. Update balances, truck position and estimated completion time; repeat. Each trip starts and ends empty.
6. Raise `AllocationError` with the station and remaining deficit if no candidate can finish.

The amount `q` is derived from the source, destination and truck capacity, so it is not a tie-breaker. `Candidate` stores the amount separately from its comparison key; `TruckState` groups each truck's position, capacity, estimated time and transfers.

### Error contract

`AllocationError` (a subclass of `ValueError`) is raised if:

- Total available stock differs from total target.
- Any truck has a nonzero initial load or a nonpositive capacity.
- No remaining surplus station has a reachable delivery path to the deficit.
- A delivery path exists, but no truck can reach a usable source.
- Both path legs exist, but no candidate can finish by the estimated deadline.

For candidate failures the message includes the deficit station and remaining deficit. The caller should report the failed case or try a different planner; no partial plan is returned.

Estimated finish = previous truck finish + approach minutes + delivery minutes. Distance per scooter = (approach km + delivery km) / q. Distances and times come from the router for the case period. Initial planning passes an empty closure set; future closures are intentionally not used. Estimates are preliminary, not final simulated results. A greedy failure does not prove that no feasible global plan exists. Greedy does not guarantee minimum distance or minimum makespan. The team’s final selection criterion (distance, then makespan) belongs to optimization/integration, not this baseline.

## Verification

Place the provided, unmodified `benchmarks_v2` folder next to these files (extract the original ZIP). Run:

```bash
python -m unittest -v test_allocation
python check_benchmarks.py
python benchmarks_v2/benchmark.py evaluate examples/example_case.json examples/example_stops.json
```

Alternatively set `BENCHMARK_DIR` to the extracted folder's path (PowerShell: `$env:BENCHMARK_DIR = 'path/to/benchmarks_v2'`).

Actual checks after review: 14/14 unit tests passed; all 1,000 manifest cases passed invariants and returned `complete: true` using the official evaluator's automatic path mode. `allocation_results.csv` contains the results. `ReferenceRouter` in `allocation_test_support.py` wraps the official RoadGraph only for independent verification; it is not the team's A* implementation. These are **stop-plan-only** results, not full explicit-path results, and must not be mixed with the team's full-solution comparison. Dynamic replanning and final metrics with the team's A* must be verified by Participants 3 and 4 during team plan step 2. CSV metrics are formatted to two decimal places. All 1,000 rows match the previous run at that precision, including transfer counts and completion status.

## Integration examples and provenance

All case JSONs are from the supplied `benchmarks_v2` (manifest version 2, 1,000 cases). Plan, stops and evaluation files are generated from the allocation module and official evaluator, not claimed to be full-mode outputs.

| Prefix in `examples/` | Source case | Purpose |
|---|---|---|
| `example_` | `cases/edge_parallel_vans.json` | Original parallel van example |
| `control_` | `cases/edge_closure_detour.json` | Participant 4 control input and stop plan; reference evaluation: 8.00 min, 4.90 km |
| `multi_transfer_` | `cases/easy_morning_s11.json` | Participant 2 example with three transfers per van, for reordering or reassignment |

Each prefix has `case.json`, `plan.json`, `stops.json` and `evaluation.json` suffixes. `test_saved_examples` verifies the cases against the archive and reproduces all three plans and evaluations.

Archive file fingerprints (SHA-256):

- `manifest.json`: `2d565e01863157d43734cd97a441672a9371c2cdd3b79d333221d0c687b72db6`
- `benchmark.py`: `20aafab6e95d3930856facebdc01c571ba0c60bfcc03573743e2cca2ec432e09`

The control example still omits `edge_ids` by design. Its full-mode counterpart and genuine reroute log remain an integration task, not a result of allocation alone.

## Slide text (English)

**Greedy Allocation.** We compute the difference between available and target scooters for every station. For each deficit, we evaluate all surplus stations and vans. The next transfer is assigned to the van that can finish the delivery earliest, with distance per scooter as a tie-breaker. Each transfer moves at most the van capacity. We update station balances and the estimated van position and time after each assignment. This produces a deterministic feasible starting plan for Tabu Search on the tested benchmark. The main limitation is that local decisions do not guarantee globally optimal routes.
