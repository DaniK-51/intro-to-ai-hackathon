"""Greedy allocation of scooter transfers. Routing is injected by the caller."""
from dataclasses import dataclass, field
from typing import Dict, List, NamedTuple, Optional


@dataclass(frozen=True)
class Transfer:
    id: str
    from_station_id: str
    to_station_id: str
    count: int


Plan = Dict[str, List[Transfer]]


class AllocationError(ValueError):
    """The greedy planner could not construct a complete feasible plan."""


@dataclass
class TruckState:
    position: str
    capacity: int
    elapsed: float = 0.0
    transfers: List[Transfer] = field(default_factory=list)


class Candidate(NamedTuple):
    finish: float
    km_per_scooter: float
    truck_id: str
    source_id: str
    count: int

    @property
    def key(self):
        # Count determines the amount moved, not the tie-breaking order.
        return self.finish, self.km_per_scooter, self.truck_id, self.source_id


def _best_candidate(dest, stations, sources, balance, states, path, deadline) -> Candidate:
    """Choose the earliest feasible delivery; break ties by km/scooter and IDs."""
    best: Optional[Candidate] = None
    delivery_reachable = False
    pair_reachable = False
    dest_node = stations[dest]['node_id']
    for source in sources:
        if balance[source] <= 0:
            continue
        source_node = stations[source]['node_id']
        delivery = path(source_node, dest_node)
        if delivery is None:
            continue
        delivery_reachable = True
        for tid, state in states.items():
            approach = path(state.position, source_node)
            if approach is None:
                continue
            pair_reachable = True
            count = min(balance[source], -balance[dest], state.capacity)
            finish = state.elapsed + approach.minutes + delivery.minutes
            if finish > deadline + 1e-9:
                continue
            km_per_scooter = (approach.distance_km + delivery.distance_km) / count
            candidate = Candidate(finish, km_per_scooter, tid, source, count)
            if best is None or candidate.key < best.key:
                best = candidate

    if best is None:
        if pair_reachable:
            reason = 'no candidate within deadline'
        elif delivery_reachable:
            reason = 'no reachable approach from a truck to a usable source'
        else:
            reason = 'no reachable delivery path from a surplus station to destination'
        raise AllocationError(f'{dest}: {reason}; remaining deficit = {-balance[dest]}')
    return best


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

    states = {tid: TruckState(trucks[tid]['start_node_id'], trucks[tid]['capacity'])
              for tid in sorted(trucks)}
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
        while balance[dest] < 0:
            best = _best_candidate(dest, stations, sources, balance, states, path, deadline)
            state = states[best.truck_id]
            transfer_id += 1
            state.transfers.append(Transfer(f't{transfer_id:04d}', best.source_id, dest, best.count))
            balance[best.source_id] -= best.count
            balance[dest] += best.count
            state.position = stations[dest]['node_id']
            state.elapsed = best.finish

    return {tid: state.transfers for tid, state in states.items()}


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
