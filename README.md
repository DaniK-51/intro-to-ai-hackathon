# Smart Scooter Rebalancing and Routing

Introduction to AI hackathon prototype. It redistributes scooters across stations with a fleet of capacity-constrained vans and recomputes a van’s remaining path when a road closes.

**Requirements:** Python 3.11 or newer and a modern browser for the offline visualization. The solver and benchmark tools use only the Python standard library.

## Run the solver

```bash
python3 solve.py benchmarks_v2/cases/easy_morning_s11.json \
  --method tabu --seed 42 --output /tmp/scooter-solution.json
python3 benchmarks_v2/benchmark.py evaluate \
  benchmarks_v2/cases/easy_morning_s11.json /tmp/scooter-solution.json
```

Use `--method greedy` for the baseline. Both modes use the same A* router and closure simulation. The solver emits explicit paths, plus a separate reroute log. The evaluator reports the total distance and last-van completion time.

## Benchmarks and defense

- [Full benchmark results](benchmark_results/README.md) with 1,000 paired cases, [per-run CSV](benchmark_results/runs.csv), and [run metadata](benchmark_results/run.json).
- [Offline closure demo](demo/README.md) with instructions for the terminal and browser.
- [Defense deck](defense/Defense_Draft.pdf) and [speaker notes and submission checklist](defense/README.md).
- [Team plan and contributions](distribution/00_TEAM_PLAN.md).

To regenerate the benchmark tables:

```bash
python3 run_benchmarks.py --jobs 6
python3 summarize_benchmarks.py
```

To test the solver modules and the official evaluator:

```bash
python3 -m unittest discover
PYTHONPATH=optimization python3 -m unittest discover -s optimization/tests
python3 -m unittest discover -s benchmarks_v2
```

The first command covers allocation, routing, simulation and solver integration. The second covers Tabu Search and its replay helper. The third checks the evaluator, reference outcomes and manifest checksums.
