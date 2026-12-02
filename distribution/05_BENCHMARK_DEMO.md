# Member 5 · Roma · Benchmarks, demo and defense

Verify the integrated solver independently and prepare a reproducible demo and English defense materials. See the [team plan](00_TEAM_PLAN.md) for deadlines.

1. Run all team tests and the official evaluator’s checks. Use the official manifest and one version of the evaluator. Run all controls and a representative subset across difficulties and periods before expanding to the full corpus.
2. Compare the production Greedy and Greedy + Tabu modes on the same cases with the same A* and simulation. Check that every stop has explicit `edge_ids` before evaluation. Record completeness, errors, deficit, distance, makespan, configuration and source revision. Compare the two metrics on paired complete cases. Any optional comparison with the archive stop-only Greedy uses a separate table.
3. Generate example solution files, reroute logs and route sheets for the controls and regular difficulties. Verify the GUI against the evaluator and use the solver’s console trace to demonstrate event delivery and replanning.
4. Prepare slides with named contributions, the algorithms, the two metrics, Pros & Cons, Future Work, the source link and any borrowed functionality. Rehearse the terminal and browser steps within the 10-minute defense.
5. Coordinate final name, GitLab URL, official upload and attendance with the team. The details are in the [defense runbook](../defense/README.md).

Delivered artifacts are the [paired benchmark report](../benchmark_results/README.md), [offline demo](../demo/README.md) and [draft defense PDF](../defense/Defense_Draft.pdf).
