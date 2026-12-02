"""Test-only explicit-edge replay when Member 4's simulator is unavailable.

Uses the supplied team router, not benchmark.RoadGraph. Each fixed transfer
pair is independent of other vans' timing because allocation reserves stock.
The original evaluator remains responsible for checking the complete solution.
This is not a replacement for the team's production simulation.py.
"""

EPS = 1e-9


def _closed_at(events, minute):
    return frozenset(edge for event in events if event['at_minute'] <= minute + EPS
                     for edge in event['edge_ids'])


def _path(router, source, target, closed):
    path = router.path(source, target, closed_edges=closed)
    if path is None:
        raise ValueError(f'No path from {source} to {target}')
    return list(path.edge_ids)


def _replay_leg(case, router, roads, tid, current, target, sid, minute, reroutes):
    """Reveal closures only at node arrival, retaining already traversed edges."""
    closed = _closed_at(case['events'], minute)
    remaining = _path(router, current, target, closed)
    traversed = []
    while remaining:
        closed = _closed_at(case['events'], minute)
        affected = closed.intersection(remaining)
        if affected:
            old = remaining[:]
            remaining = _path(router, current, target, closed)
            reroutes.append({'at_minute': minute, 'truck_id': tid,
                             'node_id': current, 'station_id': sid,
                             'closed_edge_ids': sorted(affected), 'old_edge_ids': old,
                             'new_edge_ids': remaining[:]})
        if not remaining:
            break
        edge_id = remaining.pop(0)
        edge = roads[edge_id]
        if edge['from'] != current or edge_id in closed:
            raise ValueError('Router returned an invalid or closed edge')
        # A vehicle already on a road may finish traversing it after a closure.
        minute += edge['travel_minutes'][case['period']]
        if minute > case['deadline_minutes'] + EPS:
            raise ValueError('Replay deadline exceeded')
        current = edge['to']
        traversed.append(edge_id)
    if current != target:
        raise ValueError('Path did not reach station')
    return traversed, minute


def replay(case, stop_plan, router):
    """Return explicit-edge solution and test-only reroute log."""
    stations = {s['id']: s for s in case['stations']}
    trucks = {t['id']: t for t in case['trucks']}
    roads = {e['id']: e for e in case['edges']}
    routes, reroutes = [], []
    for route in stop_plan['routes']:
        tid = route['truck_id']
        current = trucks[tid]['start_node_id']
        minute = 0.0
        stops = []
        for stop in route['stops']:
            sid = stop['station_id']
            target = stations[sid]['node_id']
            edges, minute = _replay_leg(case, router, roads, tid, current, target,
                                        sid, minute, reroutes)
            stops.append({**stop, 'edge_ids': edges})
            current = target
        routes.append({'truck_id': tid, 'stops': stops})
    reroutes.sort(key=lambda event: (event['at_minute'], event['truck_id']))
    return {'routes': routes}, {'reroutes': reroutes}
