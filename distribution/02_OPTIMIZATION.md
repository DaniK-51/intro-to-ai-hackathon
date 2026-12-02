# Member 2 · Iuliana · Tabu Search

Improve transfer order and vehicle assignments using the [shared contracts](00_TEAM_PLAN.md).

1. Estimate each route from the van’s start through the pickup and delivery of every pair. Use the same A* router and weights as allocation, with no closures for the static estimate.
2. Reorder a whole pair within a route, relocate it between routes, or swap two transfers. Pickup and delivery stay together. Preserve each pair’s quantity and station IDs. Check the recipient vehicle’s capacity, reachability and estimated deadline.
3. Use a short-term tabu list to discourage reversing moves. Allow a tabu move under aspiration if it improves the best score. Keep the best state separately from the current state so the search can accept temporary deterioration. Fix the seed, budget, tabu tenure and tie-breaking rules.
4. Return a bounded, ranked list of independent candidates through `improve(case, plan, router, *, seed, budget)`. Estimate distance first and makespan second. Member 4 simulates these candidates and the baseline to get their actual scores.

Verify improvement when a helpful move exists, stable behavior when none exists, determinism and preservation of all transfers. Hand member 4 the module, configuration and tests. Show member 5 one move and explain that the search changes order and assignment while preserving the original transfer batches.
