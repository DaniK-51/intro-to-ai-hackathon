# Verification report — Optimization module

## Scope and reproducibility

This verification uses the original `benchmarks_v2.zip` (unmodified `benchmark.py` and manifest). The actual team implementations of allocation, routing and simulation were not provided. The test harness converts the archive's Greedy stop plans to fixed Transfer pairs and uses `RoadGraph` as a test adapter to the team's Router contract. Every final plan is evaluated in the **stop-plan-only mode** (no `edge_ids`, one shared evaluator router). These numbers are not the team's full-solution benchmark and must not be combined with explicit-path results. The actual team integration remains to be tested.

Configuration: seed 42, budget 2000, tabu tenure 5, up to 80 evaluated distinct neighbors per iteration, up to 5 candidates. Same evaluator, case manifest, period and deadlines for both methods. Baseline is retained and included when selecting the best complete result; comparisons use `(distance_km, makespan_minutes)`.

## Automated tests

`python -m unittest discover -s tests -v`: 13/13 passed. Tested intra-route relocation, inter-van relocation, swaps, non-improving neighborhood and temporary worsening, empty plan, capacity, unreachable routes, deadline, budget and caching, transfer conservation and repeatability, non-mutating independent route lists, invalid input, tabu reversal and aspiration, and makespan tie-breaking.

`python benchmark_smoke.py /path/to/benchmarks_v2 --output smoke_results.csv`: 21/21 complete selected plans, 80/80 complete candidates, no rejected candidates. This includes all 9 control cases and 12 ordinary cases (seed 11, all four periods and three difficulties).

`python benchmark_smoke.py /path/to/benchmarks_v2 --all --output full_stop_plan_results.csv`: all 1000 cases completed. All 1000 original Greedy plans and all 4975 distinct returned candidates were accepted as complete; no incomplete or rejected candidates. All 1000 selected plans are complete. All cases preserved original Transfer objects/values, respected the capacity and evaluation budget, and left the original plan unchanged. Maximum observed neighbor evaluations = 2000.

## Full manifest — stop-plan-only comparison

| Difficulty | Cases | Greedy mean km | Selected mean km | Reduction | Greedy mean makespan (min) | Selected mean makespan (min) |
|---|---:|---:|---:|---:|---:|---:|
| Easy | 331 | 18.39 | 15.48 | 15.82% | 24.99 | 25.41 |
| Medium | 330 | 71.80 | 58.19 | 18.96% | 61.83 | 64.63 |
| Hard | 330 | 216.46 | 178.98 | 17.31% | 112.10 | 119.52 |
| Control | 9 | 2.96 | 2.96 | 0.00% | 5.33 | 5.33 |
| All | 1000 | 101.24 | 83.42 | 17.60% | 65.71 | 69.23 |

Distance reduced on 969 cases, unchanged within 1e-8 km on 31; none worse. Reduction calculated from aggregate distance, not the mean of per-case percentage reductions. Average makespan increased by about 5.35%: expected trade-off because distance is primary. All selected solutions meet deadlines. The baseline was selected 24 times; the selected candidate was not the first statically ranked candidate in 370 cases (excluding baseline selections). 21 statically improving first candidates lost their distance advantage after dynamic replay (within numerical tolerance). E.g. `easy_daytime_s35`: static greedy 16.57 km, first candidate 15.55 km; evaluated greedy 16.57 km, first candidate 17.53 km; retained baseline 16.57 km. This shows why dynamic evaluation and baseline fallback are necessary.

Control `edge_closure_detour`: both the original and selected solution 4.9 km and 8 min, complete. Ordinary `easy_daytime_s11`: 18.30 km / 22.96 min → 11.65 km / 15.09 min, complete. These are replay metrics, not static estimates.

Search-only execution time measured with perf_counter (excluding test adapter construction and subsequent evaluator replay): mean 0.0494 seconds, maximum 0.1859 seconds; total about 49.42 seconds across 1000 cases in this environment. Timing depends on hardware and router; this is not a performance guarantee. The search accepted temporary worsening 11,235 times and exercised aspiration 1,565 times over the full manifest.

## Remaining integration check

Participant 4 should run actual team `build_greedy`, `make_router`, `simulate`, and unchanged evaluator with explicit `edge_ids`. Validate and compare original Greedy and all returned candidates, record infeasible candidates, select only complete solutions, and choose the lexicographically best actual result. Check at least the control closure case and an ordinary case, and separately demonstrate live closure handling. Recompute final benchmark results with the team modules; use no static or test-adapter results as a substitute for full-solution benchmark. No other modules have been modified.
