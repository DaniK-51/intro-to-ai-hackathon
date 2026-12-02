# Member 1 · Arina · Greedy allocation

Build a feasible baseline from zone demand and vehicle capacities. See the [team plan](00_TEAM_PLAN.md) for shared contracts.

1. Read stations, trucks and station-to-node mappings. Compute `available - target` per station. Track working balances separately from the input.
2. Process larger deficits first. Evaluate each reachable source and van using the route from the van to the source and from the source to the destination. Pick the earliest feasible delivery, then fewer kilometres per scooter, then stable IDs.
3. Move the minimum of remaining surplus, remaining deficit and van capacity per transfer. Update remaining balances, the van’s position and its estimated finish time. Split larger deficits into multiple transfers. Report a diagnostic if an outstanding deficit has no reachable candidate within the deadline.
4. Implement `build_greedy(case, router)` and `to_stops(plan)` with unique transfer IDs, support for idle vans and station IDs in all stops. Each pair picks up and immediately delivers the same quantity. Static times are estimates. Simulation checks real paths and deadlines after closures.

Test a balanced case, a single transfer, multiple trips, multiple vans, and infeasibility. Every source’s total withdrawals must stay within its initial surplus. Deliveries must cover deficits and each completed pair must leave the van empty.

Hand member 2 the `Plan` interface and a multi-transfer example. Hand member 4 the stop conversion, a control stop plan and test commands. Give member 5 a concise baseline explanation.
