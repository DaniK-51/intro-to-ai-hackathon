"""Unit tests for the allocation module."""
import copy
import json
from dataclasses import asdict
from pathlib import Path
import unittest

from allocation import AllocationError, build_greedy, to_stops
from allocation_test_support import ReferenceRouter, check_invariants, evaluate, load_case


class AllocationTests(unittest.TestCase):
    def solve(self, name):
        case = load_case(name)
        original = copy.deepcopy(case)
        router = ReferenceRouter(case)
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
        router = ReferenceRouter(case)
        try:
            with self.assertRaisesRegex(AllocationError, 'no reachable'):
                build_greedy(case, router)
        finally:
            router.close()

    def test_impossible_deadline(self):
        case = load_case('edge_single_transfer')
        case['deadline_minutes'] = 0.01
        router = ReferenceRouter(case)
        try:
            with self.assertRaisesRegex(AllocationError, 'deadline'):
                build_greedy(case, router)
        finally:
            router.close()

    def test_unbalanced_stock(self):
        case = load_case('edge_single_transfer')
        case['stations'][0]['available'] += 1
        router = ReferenceRouter(case)
        try:
            with self.assertRaisesRegex(AllocationError, 'stock'):
                build_greedy(case, router)
        finally:
            router.close()

    def test_delivery_unreachable(self):
        case = load_case('edge_single_transfer')
        dest = next(s['node_id'] for s in case['stations'] if s['available'] < s['target'])
        case['edges'] = [e for e in case['edges'] if e['to'] != dest]
        router = ReferenceRouter(case)
        try:
            with self.assertRaisesRegex(AllocationError, 'no reachable delivery path'):
                build_greedy(case, router)
        finally:
            router.close()

    def test_approach_unreachable(self):
        case = load_case('edge_single_transfer')
        # Both trucks start at the destination, which has no outgoing roads.
        dest = next(s['node_id'] for s in case['stations'] if s['available'] < s['target'])
        for truck in case['trucks']:
            truck['start_node_id'] = dest
        case['edges'] = [e for e in case['edges'] if e['from'] != dest]
        router = ReferenceRouter(case)
        try:
            with self.assertRaisesRegex(AllocationError, 'no reachable approach'):
                build_greedy(case, router)
        finally:
            router.close()

    def test_nonempty_truck(self):
        case = load_case('edge_single_transfer')
        case['trucks'][0]['initial_load'] = 1
        router = ReferenceRouter(case)
        try:
            with self.assertRaisesRegex(AllocationError, 'empty trucks'):
                build_greedy(case, router)
        finally:
            router.close()

    def test_invalid_capacity(self):
        case = load_case('edge_single_transfer')
        case['trucks'][0]['capacity'] = 0
        router = ReferenceRouter(case)
        try:
            with self.assertRaisesRegex(AllocationError, 'positive capacities'):
                build_greedy(case, router)
        finally:
            router.close()

    def test_saved_examples(self):
        examples = Path(__file__).parent / 'examples'
        for prefix in ('example', 'control', 'multi_transfer'):
            with self.subTest(prefix=prefix):
                def read(suffix):
                    return json.loads((examples / f'{prefix}_{suffix}.json').read_text(encoding='utf-8'))
                case = read('case')
                self.assertEqual(case, load_case(case['id']))
                router = ReferenceRouter(case)
                try:
                    plan = build_greedy(case, router)
                    self.assertEqual({tid: [asdict(t) for t in route] for tid, route in plan.items()}, read('plan'))
                    self.assertEqual(to_stops(plan), read('stops'))
                    self.assertEqual(evaluate(case, to_stops(plan)), read('evaluation'))
                    if prefix == 'multi_transfer':
                        self.assertTrue(any(len(route) > 1 for route in plan.values()))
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
