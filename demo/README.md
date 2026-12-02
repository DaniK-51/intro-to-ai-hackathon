# Offline closure demo

The terminal run demonstrates replanning while the simulation is underway. The offline visualizer then plays the routes it produced. Both steps use the official `edge_closure_detour` case.

## 1. Replay and verify

From the repository root:

```bash
sh demo/replay.sh
```

The script calls the production solver with verbose event output, invokes the official evaluator, and verifies the closure log and driven path. It writes the solution, reroute log, metrics and console transcript to `/tmp/scooter-closure-demo/`. Pass a directory as the first argument to keep the files elsewhere.

```text
[t=1] event received: closed edges D_X, X_D
[t=2] v0 at X toward d: event received at t=1, reroute [X_D] -> [X_C, C_D]
```

At minute 1, van v0 is already on A → X. It reaches X at minute 2, then switches to X → C → D. The driven A → X prefix remains in the output.

## 2. Play the route

Open [visualizer.html](visualizer.html) directly in a modern browser. It has no network dependencies. Load these inputs in order.

| Control | Fresh run | Precomputed fallback |
|---|---|---|
| Case JSON | [benchmarks_v2/cases/edge_closure_detour.json](../benchmarks_v2/cases/edge_closure_detour.json) | Same file |
| Solution JSON | `/tmp/scooter-closure-demo/solution.json` | [edge_closure_detour.solution.json](edge_closure_detour.solution.json) |
| Reroute log | `/tmp/scooter-closure-demo/solution.json.reroutes.json` | [edge_closure_detour.solution.json.reroutes.json](edge_closure_detour.solution.json.reroutes.json) |

The result panel should show **Complete**, **8.0 min**, **4.90 km**, **zero deficit**, and **one reroute**. Click **Start**. At 1x speed, the marker at X is easier to show. Use the Route sheets panel to explain the individual stops and traversals. The supplied visualizer uses the separate log to show reroutes for an explicit-path solution.

## Verified route sheet

| Van | Stop and service | Path into the stop | Arrival (min) | Load after stop |
|---|---|---|---:|---:|
| v0 | a, pick up 6 | Already at A | 0.0 | 6 |
| v0 | d, drop 6 | A → X (2 min), X → C (3 min), C → D (3 min) | 8.0 | 0 |
| v1 | b, pick up 6 | Already at B | 0.0 | 6 |
| v1 | d, drop 6 | B → D (3 min) | 3.0 | 0 |

v0 drives 3.40 km and v1 drives 1.50 km. Their routes run in parallel. The official evaluator stores the detailed traversals and visit records in [the metrics JSON](edge_closure_detour.metrics.json). The solution file is sufficient to check the route’s validity. The console transcript and reroute log record the decision taken when the simulation received the closure.

The HTML is based on the visualizer supplied for the hackathon. This copy sets the language to English and processes simultaneous van actions by `truck_id` to match the Python evaluator.
