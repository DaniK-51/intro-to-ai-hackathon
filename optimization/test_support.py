"""Shared test-only contract objects and helpers. Not used by optimization.py."""
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class Transfer:
    id: str
    from_station_id: str
    to_station_id: str
    count: int


@dataclass(frozen=True)
class Path:
    edge_ids: tuple
    minutes: float
    distance_km: float


def signature(plan):
    """Stable identity of ordered routes, ignoring dict insertion order."""
    return tuple((tid, tuple(t.id for t in route)) for tid, route in sorted(plan.items()))


def fingerprint(plan):
    """Multiset of complete transfer identities and quantities."""
    return Counter((t.id, t.from_station_id, t.to_station_id, t.count)
                   for route in plan.values() for t in route)


def from_stops(case, solution):
    """Decode the archived Greedy's consecutive pickup/drop pairs."""
    plan = {truck['id']: [] for truck in case['trucks']}
    for route in solution['routes']:
        stops, tid = route['stops'], route['truck_id']
        if len(stops) % 2:
            raise ValueError('Expected pairs of stops in archived Greedy')
        for i in range(0, len(stops), 2):
            a, b = stops[i:i+2]
            if not (a['pickup'] == b['drop'] > 0 and not a.get('drop') and not b.get('pickup')):
                raise ValueError('Expected matching pickup and drop quantities')
            plan[tid].append(Transfer(f'{tid}:{i//2}', a['station_id'], b['station_id'], a['pickup']))
    return plan


def to_stops(plan):
    """Test-only converter; real team runs use allocation.to_stops."""
    return {'routes': [
        {'truck_id': tid, 'stops': [stop for t in transfers for stop in (
            {'station_id': t.from_station_id, 'pickup': t.count},
            {'station_id': t.to_station_id, 'drop': t.count})]}
        for tid, transfers in sorted(plan.items())]}
