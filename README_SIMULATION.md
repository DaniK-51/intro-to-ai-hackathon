# Simulation, replanning and the solver (team member 4)

Replays stop plans on the road graph with parallel vans, rebuilds legs
around edge closures while driving, and assembles verified Solution
JSON for the official evaluator and the visualizer.

## Modules

| File | Role |
|---|---|
| `simulation.py` | `simulate(case, stop_plan, router) -> (solution, reroute_log)` — the replay engine |
| `solve.py` | CLI: build plans (greedy / tabu), replay, verify with `evaluate`, pick the winner |
| `benchmark_loader.py` | Shared in-process loader for the official `benchmarks_v2/benchmark.py` |
| `statuses.py` | Shared outcome vocabulary: `Status` (`ok` / `error` / `incomplete`) |
| `routing_stub.py` | Reference `make_router(case)` for the replay tests (fastest-path Dijkstra, identical to the evaluator's RoadGraph); also the fallback when `routing.py` is absent |
| `tests/test_simulation.py`, `tests/test_solve.py` | Run with `python3 -m unittest discover -s tests -t .` |

Contracts come from `distribution/00_TEAM_PLAN.md`. The replay
semantics are pinned to `benchmarks_v2/benchmark.py`: `(time, truck_id)`
event order, closures applied before an edge entry when
`at_minute <= entry + 1e-9`, an entered edge always finishes, stations
are served drop-first against shared stock with capacity and deadline
checks.

## CLI

```bash
# Replay the original greedy plan
python3 solve.py benchmarks_v2/cases/easy_morning_s11.json \
    --method greedy --output /tmp/introai-solution.json

# Replay greedy plus up to five tabu candidates, pick the best complete
python3 solve.py benchmarks_v2/cases/easy_morning_s11.json \
    --method tabu --seed 42 --output /tmp/introai-solution.json

# Verify the emitted files with the official evaluator
python3 benchmarks_v2/benchmark.py evaluate \
    benchmarks_v2/cases/easy_morning_s11.json /tmp/introai-solution.json \
    --output /tmp/introai-metrics.json
```

Flags: `--seed` (default 42), `--verbose` (print event receipts and
replans). The tabu search budget is fixed at 2000 neighbor
evaluations.

Files written: the Solution JSON to `--output` and the reroute log
next to it as `<solution>.reroutes.json` (`introai-solution.json` ->
`introai-solution.json.reroutes.json`). A JSON status is printed to stdout.
Exit code is 0 only when a complete solution was written; otherwise no
files are written and the status carries per-candidate diagnostics.

Selection is `(distance_km, makespan_minutes)` lexicographically over
candidates that the official `evaluate()` reports `complete: true`
(greedy always participates; `--method tabu` adds the `improve()`
candidates on top). Both metrics and the route sheets (`routes[].visits`,
`routes[].traversals`) are taken from the `evaluate()` result.

## Statuses: how to tell "incomplete" from "error"

Reported per candidate in the stdout status JSON; the codes are
`statuses.Status` (`ok` / `error` / `incomplete`):

- **`error`** — the plan is invalid on its face or breaks a hard rule
  while playing back: unknown ids, negative quantities, stock or load
  violation at a stop, capacity exceeded, broken router path, or the
  official evaluator rejecting the replay.
- **`incomplete`** — the plan is legal but cannot be finished as events
  unfold: no detour after a closure, deadline overrun, or the evaluator
  reporting `complete: false` (unmet target).

Overall status is `error` when every candidate failed as `error`, and
`incomplete` when at least one replayed but none was complete. Every
diagnostic carries `truck_id`, `at_minute` and a `reason` string.

## Reroute log

`{"reroutes": [...]}` per `VIZUALIZATOR_GUIDE` section 6.1; one entry
per real replan, fields exactly:

```json
{
  "at_minute": 2.0,          // recalculation time at the node
  "truck_id": "v0",
  "node_id": "X",            // node the van reached
  "station_id": "d",         // stop it is driving to
  "closed_edge_ids": ["X_D"],        // closed edges inside the old remainder
  "old_edge_ids": ["X_D"],           // undriven remainder before the replan
  "new_edge_ids": ["X_C", "C_D"]     // replacement remainder
}
```

The evaluator counts no reroutes for explicit paths, so team replans
are counted from this log only. Closure events are delivered at their
`at_minute`, interleaved with van arrivals. `closed_edge_ids` is the
intersection of closed edges with the undriven remainder (the
evaluator's rule);
the console `--verbose` line additionally shows the receipt time of
the triggering event, e.g. the closure arrives at minute 1 while the
van drives, and the path is rebuilt at minute 2 on arrival at X. A leg
that is planned *after* a closure already arrived is built around it
without a log entry — nothing was replanned there.

## Demo (control run, `demo/`)

```bash
python3 solve.py benchmarks_v2/cases/edge_closure_detour.json \
    --method greedy --output demo/edge_closure_detour.solution.json --verbose
```

Console transcript (`demo/edge_closure_detour.console.txt`):

```
[t=1] event received: closed edges D_X, X_D
[t=2] v0 at X toward d: event received at t=1, reroute [X_D] -> [X_C, C_D]
```

The event arrives at minute 1, after the van entered `A_X`; the
traversed prefix stays (`A_X, X_C, C_D` in the solution) and the van
finishes the transfer via the detour. Files for the visualizer and the
evaluation block: `demo/edge_closure_detour.solution.json`,
`demo/edge_closure_detour.solution.json.reroutes.json`,
`demo/edge_closure_detour.metrics.json` (official `evaluate` output —
`complete: true`, 8 minutes, 4.9 km, matching the archive reference).

## Verification summary

The [full paired benchmark report](benchmark_results/README.md) is the
current end-to-end result. The integration observations below are retained
for context. In particular, the published CLI sweep reports 40.13 minutes
for the 17.61 km Tabu winner on `easy_morning_s11`.

- All nine `benchmarks_v2/reference` fixtures replayed through the
  official `evaluate()` match the expected metrics; the three closure
  maneuvers are pinned: detour (log at minute 2, node X), closure at
  the entry minute (entry on `X_D` blocked), traversal started before
  the closure finishes (`A_X, X_D` driven anyway, no replan).
- `solve.py` sweep, both methods, all complete:

| case | greedy km / min | tabu km / min | replans |
|---|---|---|---|
| edge_closure_detour | 4.90 / 8.00 | 4.90 / 8.00 | 1 |
| edge_closure_at_junction | 3.40 / 8.00 | 3.40 / 8.00 | 1 |
| edge_closure_during_traversal | 2.00 / 4.00 | 2.00 / 4.00 | 0 |
| edge_parallel_vans | 3.50 / 4.00 | 3.50 / 4.00 | 0 |
| edge_capacity_multiple_trips | 4.00 / 4.00 | 4.00 / 4.00 | 0 |
| edge_balanced | 0.00 / 0.00 | 0.00 / 0.00 | 0 |
| easy_morning_s11 | 22.25 / 35.23 | 17.61 / 40.13 | 0 / 1 |
| medium_daytime_s22 | 69.09 / 55.03 | 51.10 / 66.31 | 0 |
| hard_evening_s33 | 177.99 / 121.54 | 155.17 / 129.96 | 0 |

## Integration notes

For member 2 (`estimate_plan` static vs actual replay — the promised
integration check, one control and one ordinary input, seed 42):

| input | plan | static km / min | actual km / min |
|---|---|---|---|
| edge_closure_detour | greedy | 3.50 / 4.00 | 4.90 / 8.00 |
| edge_closure_detour | best candidate | 5.00 / 10.00 | 6.40 / 14.00 |
| easy_morning_s11 | greedy | 20.55 / 30.44 | 22.25 / 35.23 |
| easy_morning_s11 | static-best candidate | 16.21 / 23.34 | 19.53 / 30.07 |
| easy_morning_s11 | actual winner | 15.95 / 28.43 | 17.61 / 28.43 |

Static estimates run without closures, so closures and later legs
built around them widen the gap; on `easy_morning_s11` the static-best
candidate even becomes the actual-worst. Replaying candidates before
selection is required, as `improve()`'s docstring says.

For member 3: `routing.py` is merged and `solve.py` uses it; the stub
stays as the reference router of the replay tests and as a fallback
when `routing.py` is absent. The `Path(edge_ids, minutes,
distance_km)` and `path(from, to, closed_edges=frozenset())` contract
is what both `simulation.py` and the planners call, and the A* matched
the stub's paths on every sampled case.

## Known limits

- Replanning rebuilds only the current leg up to the next stop; a
  global re-ordering of remaining transfers mid-drive is out of scope.
- If no detour exists the candidate fails as `incomplete`; there is no
  partial solution with `unserved_stops` on the output side.
- `closed_edge_ids` uses the evaluator's intersection rule, while the
  guide's illustrative example lists the whole closure event.
- The replay tests pin the evaluator's path choice via the stub;
  `routing.py`'s A* (same minutes-then-kilometres rule) matched it on
  all sampled cases, but equal-cost ties could still differ elsewhere.
