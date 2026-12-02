# Optimization review: verification report

## Scope and reproducibility

This revision addresses the four code-readability findings in Member 4's review without changing the optimization objective, neighborhood order, seed handling or public `improve(case, plan, router, *, seed, budget)` contract. The original English handoff archive was the baseline for the refactor.

The actual Member 1 allocator (`allocation (1).py`, staged as `allocation.py`) and Member 3 router (`routing.py`) supplied by the team were used unchanged. The original `benchmarks_v2.zip` evaluator and manifest were used unchanged. Member 4's `simulation.py` and `solve.py` were not supplied. `benchmark_replay.py` is an independent, test-only adapter, not production simulation. It calls the supplied router with closure snapshots at node arrivals, preserves traversed edges, and passes explicit `edge_ids` to the official evaluator. It does not expose future closures to the router. This verifies the actual two available team modules and the optimizer, not the missing integration implementation.

Python standard library only. Fixed parameters: seed 42, budget 2000, tabu tenure 5 accepted moves, maximum 80 sampled neighbors per iteration, maximum 5 candidates, 8192 cached route costs. The original Greedy plan is always separately evaluated. See README for the exact commands and the optional `--team-simulation` mode.

## Review findings

| Finding | Resolution |
|---|---|
| Duplicated Transfer/converters/signatures | Shared `test_support.py` for standalone tests and the archived baseline adapter; actual team runs use `allocation.Transfer` via `build_greedy` and `allocation.to_stops`. |
| Primitive costs, moves and magic endpoints | Named `Cost`, `Move`, `MoveKind`, `Arc`, `ROUTE_START`, `ROUTE_END`; distance-first ordering retained. `Cost` is tuple-compatible for the optional estimate helper. |
| Long benchmark run method | Split context loading, entry selection, plan construction, validation, evaluation, comparison, row construction and CSV writing into focused functions. |
| Confusing counters | `sampled` (per iteration) and `budget_spent` (whole search). |
| Committed CSV and logs | Generated output kept outside the code archive; `.gitignore` covers default output paths. |
| Missing integrated control and ordinary comparison | Actual allocator/router + independent explicit-edge replay tested; real Member 4 simulation is still unavailable. A command using the real simulator is provided, with no silent fallback. |

`estimate_plan()` remains an optional diagnostic helper. Budget counts neighbor evaluations, not unique states across iterations. The archive intentionally retains non-improving feasible candidates, including evaluated but tabu-rejected states, because closures may change the ranking. The Greedy plan is never dropped from the final comparison. Strict malformed-input validation and deterministic internal-index tie breaking are retained.

## Automated checks

- 17/17 unit tests passed (the original 13 optimization tests plus 4 test-replay tests).
- 6/6 supplied routing unit tests passed separately, including the independent shortest-time comparison.
- Refactor regression: identical ordered candidate signatures and search statistics (apart from the counter name) against the original optimizer on 21 archived-stop-plan cases and 21 actual-team-module cases.
- All returned plans in the full benchmark retained every original transfer, including its source, destination and count. Candidate uniqueness, independent lists, capacity and search budget were checked for every case.
- Both the original allocator and router were verified byte-identical to their supplied files. No changes were made to another member's code.

## Explicit-edge benchmark results (test replay, not Member 4 simulation)

Full manifest: 1000 unique cases. All 1000 Greedy baselines and all 4975 candidates were complete under the unchanged official evaluator. All 1000 selected plans were complete. No incomplete candidates, rejected candidates or recorded evaluation errors. No selected score was worse than its own Greedy baseline under the exact distance-first, makespan-second comparison. Maximum neighbor evaluations: 2000.

| Difficulty | Cases | Mean Greedy km | Mean selected km | Mean Greedy minutes | Mean selected minutes |
|---|---:|---:|---:|---:|---:|
| Easy | 331 | 18.39 | 15.48 | 24.99 | 25.41 |
| Medium | 330 | 71.80 | 58.19 | 61.83 | 64.63 |
| Hard | 330 | 216.46 | 178.98 | 112.10 | 119.52 |
| Control | 9 | 2.96 | 2.96 | 5.33 | 5.33 |
| Overall | 1000 | 101.24 | 83.42 | 65.71 | 69.23 |

Aggregate distance: 101241.45 km -> 83417.43 km (-17.6055%). Distance improved by more than 1e-9 km in 969 cases. Mean optimizer runtime 0.061507 s; maximum 0.238387 s on the execution environment used for this run. Timing includes optimizer static estimation, not allocation, simulation or official evaluation. The chosen plans logged 82 test-replay reroutes, compared with 115 for the baselines. These results are not a guarantee of performance on new inputs.

| Actual comparison case | Greedy km / min | Selected km / min | Complete |
|---|---:|---:|---|
| `edge_closure_detour` | 4.90 / 8.00 | 4.90 / 8.00 | yes / yes |
| `easy_daytime_s11` | 18.30 / 22.96 | 11.65 / 15.09 | yes / yes |
| `hard_morning_s11` | 152.80 / 101.44 | 130.88 / 111.06 | yes / yes |

Static-vs-actual divergence: in `easy_daytime_s35` the initial static score is 16.57 km and the first candidate estimates 15.55 km. After explicit-edge replay the first candidate travels 17.53 km while Greedy travels 16.57 km. Greedy is retained. The candidate archive is therefore not a claim that every candidate is a dynamic improvement.

## Remaining integration check and limitation

Run the control and ordinary cases with `--team-simulation` once Member 4's actual implementation is available. The final team benchmark must use the real simulator; the recorded test-replay results should not be labeled as a complete team integration test. The supplied routing module expects `x`/`y` coordinates rather than v2's `x_km`/`y_km`. It uses a zero heuristic on those inputs, retaining correct fastest-path search but losing the intended geometric speedup. This issue is outside the optimizer and has not been silently patched. Notify Member 3.

Raw full-run evidence is distributed separately as `optimization_review_full.csv` (1000 data rows); the 21-case explicit-edge smoke run is in `optimization_review_smoke.csv`. Generated logs and CSVs need not be committed.
