"""Shared verification helpers for allocation tests and benchmark runs."""
import json
import os
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from allocation import to_stops

ROOT = Path(os.environ.get('BENCHMARK_DIR', Path(__file__).parent / 'benchmarks_v2'))
sys.path.insert(0, str(ROOT))
from benchmark import RoadGraph, evaluate


class ReferenceRouter:
    """Use official fastest-path implementation ONLY to test allocation."""
    def __init__(self, case):
        self.graph = RoadGraph(case)

    def path(self, source, target, closed_edges=frozenset()):
        result = self.graph.path(source, target, closed_edges)
        return None if result is None else SimpleNamespace(
            edge_ids=result[0], minutes=result[1], distance_km=result[2])

    def close(self):
        self.graph.path.cache_clear()


def load_case(name):
    return json.loads((ROOT / 'cases' / (name + '.json')).read_text(encoding='utf-8'))


def check_invariants(case, plan):
    balances = {s['id']: s['available'] - s['target'] for s in case['stations']}
    capacities = {t['id']: t['capacity'] for t in case['trucks']}
    assert set(plan) == set(capacities)
    pickups, drops, ids = Counter(), Counter(), set()
    for tid, transfers in plan.items():
        for t in transfers:
            assert t.id not in ids
            ids.add(t.id)
            assert type(t.count) is int and 0 < t.count <= capacities[tid]
            assert balances[t.from_station_id] > 0 and balances[t.to_station_id] < 0
            pickups[t.from_station_id] += t.count
            drops[t.to_station_id] += t.count
    for sid, balance in balances.items():
        assert pickups[sid] == max(balance, 0)
        assert drops[sid] == max(-balance, 0)
    for route in to_stops(plan)['routes']:
        load = 0
        for stop in route['stops']:
            load += stop.get('pickup', 0) - stop.get('drop', 0)
            assert 0 <= load <= capacities[route['truck_id']]
        assert load == 0


