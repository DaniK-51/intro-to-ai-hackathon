# Member 3 · Damir · A* routing

Build the shared [routing interface](00_TEAM_PLAN.md) for road-path estimates and closure-aware replanning.

1. Build directed adjacency lists from `edges[].from` and `edges[].to`. Store edge IDs, kilometres and the selected period’s travel times. Support junctions without stations.
2. Implement `make_router(case)` and `path(from_node, to_node, closed_edges=frozenset())`. Return ordered edge IDs and both costs. Exclude only the closed directions supplied by the caller. Same-node paths are empty. Return `None` for an unreachable destination.
3. Minimize time per leg and use distance to break time ties. For A*, multiply straight-line distance by the minimum ratio of edge travel time to geometric endpoint separation. Use a zero heuristic when there is no safe coefficient. Cache by endpoints and the set of closures. Use stable tie-breaking.
4. Member 4 owns event delivery and supplies the currently closed edges. The router recomputes from the node the van has reached.

Test traffic-period changes, directed roads, a closure, cached paths under different closure sets, and unreachable nodes. Compare minimum times against independent Dijkstra. On the detour fixture, X → D is direct initially and becomes X → C → D once both directions of the direct road close.

Hand members 1 and 2 the path API. Give member 4 a closure-aware example and the `None` behavior. Give member 5 the heuristic and the detour explanation.
