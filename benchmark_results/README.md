# Benchmark results

Both CLI modes used the same A*, event simulation, v2 evaluator, and deadlines. Every driven leg was submitted as explicit `edge_ids`.

| Group | Cases | Complete (Greedy / Tabu) | Paired complete | Mean km (Greedy / Tabu) | Mean makespan, min (Greedy / Tabu) |
|---|---:|---:|---:|---:|---:|
| All | 1,000 | 1,000 / 1,000 | 1,000 | 101.24 / 83.42 | 65.71 / 69.29 |
| Easy | 331 | 331 / 331 | 331 | 18.39 / 15.48 | 24.99 / 25.41 |
| Medium | 330 | 330 / 330 | 330 | 71.80 / 58.19 | 61.83 / 64.79 |
| Hard | 330 | 330 / 330 | 330 | 216.46 / 178.98 | 112.10 / 119.55 |
| Edge | 9 | 9 / 9 | 9 | 2.96 / 2.96 | 5.33 / 5.33 |

- Greedy: 0 errors and 0 incomplete runs. Greedy + Tabu Search: 0 errors and 0 incomplete runs.
- On paired complete cases, Tabu mode drove fewer kilometres in 969, equal kilometres in 31, and more kilometres in 0 (tolerance 1e-08 km). It selected a Tabu candidate in 976 cases.
- Means use only cases completed by both methods. Makespan is the last van's finish time. Tabu mode always considers the original Greedy plan and selects by distance, then makespan.
- See [per-run CSV](runs.csv), [run settings and source hashes](run.json), and [selected solutions and route sheets](examples/). Runtime in the CSV is CLI wall-clock time under concurrent execution.
