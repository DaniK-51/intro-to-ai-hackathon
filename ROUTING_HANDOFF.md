# Routing handoff

## Members 1 and 2

Build one router per case and reuse it for all estimates in its traffic period. Pass the road-node IDs from `stations[].node_id`.

```python
from routing import make_router

router = make_router(case)
leg = router.path(source_station["node_id"], destination_station["node_id"])
if leg is not None:
    minutes = leg.minutes
    distance_km = leg.distance_km
```

`None` means the leg is unreachable. The router also returns it for different node IDs if either is unknown. Matching IDs produce an empty, zero-cost path. A* chooses the lowest travel time and breaks ties by distance. If both costs tie, it keeps the first result found. It visits outgoing edges in ID order and resolves queue ties by insertion order.

`make_router(case)` requires the traffic period and road data. A required road field or selected period that is missing raises `KeyError`. Negative or nonfinite travel costs raise `ValueError`.

## Member 4

An event contains `at_minute` and the directed `edge_ids` it closes. When it arrives, add those IDs to the current closure set. Request a path from the van’s reached road node.

```python
leg = router.path(current_node, next_station["node_id"], closed_edges)
if leg is not None:
    stop["edge_ids"] = list(leg.edge_ids)
```

On an unreachable leg, treat the current candidate as unable to finish. When replacing the remaining path mid-leg, preserve the prefix already driven in the emitted `edge_ids`. Pass each closed direction separately. The cache holds up to 8,192 path queries per router. Evicted queries can be recomputed.

Use `edge_closure_during_traversal` to test an event that arrives after the van entered the closing edge. The van should complete that traversal before applying the closures to its next route decision. Check that the log and serialized path match what happened.

## Member 5

The heuristic is `h(u) = k × dist(u, goal)`, where `dist` is Euclidean distance and `k` is the minimum ratio of edge travel time to geometric endpoint separation over edges with positive separation. The triangle inequality makes it a lower bound. Closures preserve that bound. Use `h = 0` when coordinates or a safe coefficient are unavailable.

On the synthetic routing-test graph, A → X → D → B takes 7 minutes and 3.5 km. With X → D and D → X closed, A → X → C → D → B takes 11 minutes and 4.9 km. D can still reach X through C.

On the synthetic traffic graph in the daytime period, A → D takes 2 minutes and 3 km. A → B → D takes 4 minutes and 2 km. The example illustrates why the fastest path on each leg can increase total distance even when the complete-plan selector prioritizes distance.

## Reproduce

```bash
python3 -B -m unittest -v test_routing
```

On Windows use `python` if it is the name of the Python 3 interpreter. The tests cover `edges[].distance_km`, coordinate fields `id`, `x_km` and `y_km` in `nodes[]`, and the supported alternative `x` and `y`. They exercise traffic weights, detours and serialization on synthetic graphs. The official evaluator and inputs are in `benchmarks_v2/`.
