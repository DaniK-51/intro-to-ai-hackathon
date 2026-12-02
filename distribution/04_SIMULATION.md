# Member 4 · Daniyar · Simulation and integration

Integrate the planning modules with the A* router. See the [team plan](00_TEAM_PLAN.md) for the formats.

1. Run vans in parallel from minute zero. Track each van’s node, remaining path, next arrival, load and stop index. Keep station stock shared. Break simultaneous van actions by `truck_id` to match the evaluator.
2. Deliver closures when the simulated clock reaches their event time. Process closures before new edge entries at that minute, with the evaluator’s time tolerance. A van already on a closing edge may finish that edge. Recompute the blocked remaining path from its next reached node and retain the driven prefix.
3. Drop before pickup. Check stock, load, capacity and deadlines. Return candidate diagnostics for violations or unreachable stops. Emit only actual driven `edge_ids` and use an empty path for a stop at the current node.
4. Keep a separate reroute JSON with `at_minute`, `truck_id`, `node_id`, `station_id`, `closed_edge_ids`, `old_edge_ids` and `new_edge_ids`. In verbose output distinguish event receipt from the later routing decision, if the van was still traversing an edge.
5. Provide Greedy and Tabu CLI modes. Verify candidate paths against the official evaluator, and choose the complete plan with the shortest distance, breaking ties by makespan. Check the presence of `edge_ids` explicitly. Hand member 5 the CLI commands, verified handoff files and a live control replay.

Test the detour, junction closure, closure during traversal, parallel vans, multiple trips and balanced controls, then one case per ordinary difficulty. Use a fixed control stop plan when testing a specific maneuver. The handoff is documented in [README_SIMULATION.md](../README_SIMULATION.md).
