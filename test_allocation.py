"""Unit tests and official benchmark adapter; no dependency in allocation.py."""
import copy
import json
import os
import sys
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from allocation import AllocationError, build_greedy, to_stops

ROOT = Path(os.environ.get('BENCHMARK_DIR', Path(__file__).parent / 'benchmarks_v2'))
sys.path.insert(0, str(ROOT))
from benchmark import RoadGraph, evaluate


class TestRouter:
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


class AllocationTests(unittest.TestCase):
    def solve(self, name):
        case = load_case(name)
        original = copy.deepcopy(case)
        router = TestRouter(case)
        try:
            plan = build_greedy(case, router)
            self.assertEqual(plan, build_greedy(case, router))
            self.assertEqual(case, original)
            check_invariants(case, plan)
            result = evaluate(case, to_stops(plan))
            self.assertTrue(result['complete'])
            return plan
        finally:
            router.close()

    def test_balanced(self):
        self.assertTrue(all(not r for r in self.solve('edge_balanced').values()))

    def test_single_transfer(self):
        plan = self.solve('edge_single_transfer')
        self.assertEqual(sum(map(len, plan.values())), 1)

    def test_capacity_multiple_trips(self):
        plan = self.solve('edge_capacity_multiple_trips')
        self.assertEqual(sum(t.count for r in plan.values() for t in r), 20)
        self.assertGreaterEqual(sum(map(len, plan.values())), 2)

    def test_parallel_vans(self):
        plan = self.solve('edge_parallel_vans')
        self.assertEqual(sum(bool(r) for r in plan.values()), 2)

    def test_closure_control(self):
        self.solve('edge_closure_detour')

    def test_unreachable(self):
        case = load_case('edge_single_transfer')
        case['edges'] = []
        router = TestRouter(case)
        try:
            with self.assertRaisesRegex(AllocationError, 'no reachable'):
                build_greedy(case, router)
        finally:
            router.close()

    def test_impossible_deadline(self):
        case = load_case('edge_single_transfer')
        case['deadline_minutes'] = 0.01
        router = TestRouter(case)
        try:
            with self.assertRaisesRegex(AllocationError, 'deadline'):
                build_greedy(case, router)
        finally:
            router.close()

    def test_unbalanced_stock(self):
        case = load_case('edge_single_transfer')
        case['stations'][0]['available'] += 1
        router = TestRouter(case)
        try:
            with self.assertRaisesRegex(AllocationError, 'stock'):
                build_greedy(case, router)
        finally:
            router.close()

    def test_reassign_for_tabu(self):
        plan = self.solve('edge_parallel_vans')
        candidate = {tid: list(route) for tid, route in plan.items()}
        a, b = sorted(candidate)
        candidate[b].append(candidate[a].pop())
        self.assertNotEqual(candidate, plan)
        check_invariants(load_case('edge_parallel_vans'), candidate)


if __name__ == '__main__':
    unittest.main()
