# Scooter rebalancing benchmarks, version 2

The corpus contains 1,000 synthetic weekday cases. Standard inputs have 150–200 scooters and 2–5 initially empty vans with capacity 10. Each city is a weighted road graph. Vans travel on graph edges only. Each directed edge has a length in kilometres and travel times for morning, daytime, evening, and night.

| Group | Cases | Map nodes | Vans | Closures |
|---|---:|---:|---:|---:|
| Easy | 331 | 8 | 2 | 1 |
| Medium | 330 | 24 | 3 | 1 |
| Hard | 330 | 64 | 5 | 2 |
| Controls | 9 | 5 | 2 | 0–1 |

In ordinary cases, `period` selects the road weights for this drive, and each target is the stock required by the next period. The deadline is in minutes from the start. Total target stock equals total starting stock. Generated closures close both directions of a road and preserve an alternate path. Loading and unloading are instantaneous. Charging is automatic. No depot return is required by default.

## Quick start

Run from the directory above `benchmarks_v2` with Python 3.

```bash
python3 benchmarks_v2/benchmark.py evaluate benchmarks_v2/cases/edge_closure_detour.json benchmarks_v2/results/example_solution.json
python3 benchmarks_v2/benchmark.py solve benchmarks_v2/cases/easy_morning_s11.json --output /tmp/scooter-solution.json
python3 benchmarks_v2/benchmark.py run --output /tmp/scooter-baseline.csv --solutions /tmp/scooter-baseline-solutions
python3 -m unittest discover -s benchmarks_v2 -p 'test_*.py' -v
```

The archive includes inputs, control answers, results and code. `benchmark.py run` reports the reference `no_op` and `greedy` methods per case. The first leaves stock untouched and the second applies a simple greedy stop planner and graph search. These are comparison baselines. To make other inputs, use `generate.py --count 250 --output /tmp/scooter-cases` or `--seeds 101 202 303`. The manifest records a SHA-256 checksum for every input.

## Input format

| Field | Meaning |
|---|---|
| `nodes` | Road-node IDs and coordinates, where available. |
| `edges` | Directed roads with `id`, `from`, `to`, `distance_km` and the four `travel_minutes` weights. The two directions have separate IDs. |
| `stations` | Parking areas with `id`, `node_id`, `available` and `target`. Junctions can have no station. |
| `trucks` | Van `id`, `start_node_id`, `capacity` and `initial_load`. |
| `events` | Closure times `at_minute` and the closed `edge_ids`. An event applies before entries on the same minute. |
| `period`, `deadline_minutes` | Travel-time key and completion deadline. |

Earlier prototype terms map as follows: `stations → zones`, `available → current`, `trucks → vans`, and `daytime → day`. If translating a period key, the corresponding keys in `travel_minutes` must match.

## Solution format

```json
{
  "routes": [
    {"truck_id": "v0", "stops": [
      {"station_id": "a", "pickup": 6, "edge_ids": []},
      {"station_id": "d", "drop": 6, "edge_ids": ["A_X", "X_C", "C_D"]}
    ]}
  ]
}
```

A van can appear once and its stops run in order. At a stop, drop before pickup. An explicit `edge_ids` sequence defines the driven path into a stop. The evaluator checks connectivity, entry times and closure legality. A van can finish a road it entered before the closure. If `edge_ids` is omitted, the evaluator chooses the fastest path and can replan after reaching the next node. Use explicit paths throughout to compare teams’ own routing implementations.

## Metrics

- `makespan_minutes` is the last van’s finish time. Vans drive in parallel.
- `distance_km` is total distance over all traversed edges. `vehicle_minutes` sums each van’s travel time.
- `complete` indicates that every stop was served, stock targets were met and all vans finished empty. `unmet_target` reports the remaining deficit. Compare distance and makespan only after checking completeness.
- `routes` includes visits and quantities, road traversals with entry and exit times, loads, unserved stops and automatic reroutes.

In `edge_closure_detour`, two vans carry six scooters each. X → D and D → X close at minute one. The first van finishes in 8 minutes via X → C → D. The second takes 3 minutes. Together they drive 4.9 km and clear all deficit. The control route without the closure takes 4 minutes and 3.5 km.
