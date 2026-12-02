"""Greedy allocation of scooter transfers. Routing is injected by the caller."""
from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class Transfer:
    id: str
    from_station_id: str
    to_station_id: str
    count: int


Plan = Dict[str, List[Transfer]]


class AllocationError(ValueError):
    """The greedy planner could not construct a complete feasible plan."""


def build_greedy(case, router) -> Plan:
    """Return pickup-delivery pairs for every truck, including idle trucks.

    Router contract: path(from_node, to_node, closed_edges) returns an object
    with minutes and distance_km, or None. Events are handled by simulation,
    so only the empty set of closures is used during initial planning.
    """
    stations = {s['id']: s for s in case['stations']}
    trucks = {t['id']: t for t in case['trucks']}
    balance = {sid: s['available'] - s['target'] for sid, s in stations.items()}
    if sum(balance.values()) != 0:
        raise AllocationError('Total available stock differs from total target.')
    if any(t['initial_load'] != 0 or t['capacity'] <= 0 for t in trucks.values()):
        raise AllocationError('Expected empty trucks with positive capacities.')

    plan: Plan = {tid: [] for tid in sorted(trucks)}
    position = {tid: t['start_node_id'] for tid, t in trucks.items()}
    elapsed = {tid: 0.0 for tid in trucks}
    deadline = case['deadline_minutes']
    cache = {}

    def path(source, target):
        # The graph and period stay fixed during allocation.
        key = (source, target)
        if key not in cache:
            cache[key] = router.path(source, target, frozenset())
        return cache[key]

    # Serve larger initial deficits first; ties are broken by station ID.
    destinations = sorted((sid for sid in balance if balance[sid] < 0),
                          key=lambda sid: (balance[sid], sid))
    sources = sorted(sid for sid in balance if balance[sid] > 0)
    transfer_id = 0

    for dest in destinations:
        dest_node = stations[dest]['node_id']
        while balance[dest] < 0:
            best = None
            reachable = False
            for source in sources:
                if balance[source] <= 0:
                    continue
                source_node = stations[source]['node_id']
                delivery = path(source_node, dest_node)
                if delivery is None:
                    continue
                for tid in plan:
                    approach = path(position[tid], source_node)
                    if approach is None:
                        continue
                    reachable = True
                    count = min(balance[source], -balance[dest], trucks[tid]['capacity'])
                    finish = elapsed[tid] + approach.minutes + delivery.minutes
                    if finish > deadline + 1e-9:
                        continue
                    km_per_scooter = (approach.distance_km + delivery.distance_km) / count
                    candidate = (finish, km_per_scooter, tid, source, count)
                    if best is None or candidate < best:
                        best = candidate

            if best is None:
                reason = 'no candidate within deadline' if reachable else 'no reachable source/truck pair'
                raise AllocationError(f'{dest}: {reason}; remaining deficit = {-balance[dest]}')

            finish, _, tid, source, count = best
            transfer_id += 1
            plan[tid].append(Transfer(f't{transfer_id:04d}', source, dest, count))
            balance[source] -= count
            balance[dest] += count
            position[tid] = dest_node
            elapsed[tid] = finish

    return plan


def to_stops(plan: Plan) -> dict:
    """Convert transfers into the official stop-plan format (no edge_ids)."""
    routes = []
    for tid, transfers in sorted(plan.items()):
        stops = []
        for transfer in transfers:
            stops.append({'station_id': transfer.from_station_id, 'pickup': transfer.count})
            stops.append({'station_id': transfer.to_station_id, 'drop': transfer.count})
        routes.append({'truck_id': tid, 'stops': stops})
    return {'routes': routes}
