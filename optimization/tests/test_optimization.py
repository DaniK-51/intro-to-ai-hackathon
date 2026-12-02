"""Independent contract tests; run python -m unittest discover -s tests -v."""

from collections import Counter
from dataclasses import dataclass
import unittest

import optimization as opt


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


class LineRouter:
    """Test double: node IDs are coordinates on a line, not a real city."""
    def __init__(self, unreachable=()):
        self.unreachable = set(unreachable)
        self.calls = Counter()

    def path(self, from_node, to_node, closed_edges=frozenset()):
        assert closed_edges == frozenset()
        self.calls[(from_node, to_node)] += 1
        if (from_node, to_node) in self.unreachable:
            return None
        distance = abs(float(from_node) - float(to_node))
        return Path((), distance, distance)


def fixture(*, starts=('0', '10'), capacities=(10, 10), deadline=100,
            transfers=(Transfer('a', 's0', 's1', 4), Transfer('b', 's10', 's11', 4))):
    stations = {}
    for t in transfers:
        for sid in (t.from_station_id, t.to_station_id):
            stations.setdefault(sid, {'id': sid, 'node_id': sid[1:], 'available': 10, 'target': 10})
        stations[t.from_station_id]['available'] += t.count
        stations[t.to_station_id]['available'] -= t.count
    return {'stations': list(stations.values()), 'deadline_minutes': deadline,
            'events': [{'at_minute': 1, 'edge_ids': ['ignored-in-static-search']}],
            'trucks': [{'id': f'v{i}', 'start_node_id': start, 'capacity': capacities[i],
                        'initial_load': 0} for i, start in enumerate(starts)]}


def signature(plan):
    return tuple((tid, tuple(t.id for t in route)) for tid, route in sorted(plan.items()))


def all_transfers(plan):
    return Counter((t.id, t.from_station_id, t.to_station_id, t.count)
                   for route in plan.values() for t in route)


class OptimizationTests(unittest.TestCase):
    def setUp(self):
        self.a = Transfer('a', 's0', 's1', 4)
        self.b = Transfer('b', 's10', 's11', 4)
        self.case = fixture()

    def test_intra_route_reorder_improves(self):
        case = fixture(starts=('0',), capacities=(10,))
        plan = {'v0': [self.b, self.a]}
        self.assertEqual(opt.estimate_plan(case, plan, LineRouter()), (23, 23))
        result = opt.improve(case, plan, LineRouter(), seed=42, budget=50)
        self.assertEqual(result[0]['v0'], [self.a, self.b])
        self.assertEqual(opt.estimate_plan(case, result[0], LineRouter()), (11, 11))

    def test_cross_route_relocation_improves(self):
        plan = {'v0': [self.a, self.b], 'v1': []}
        result = opt.improve(self.case, plan, LineRouter(), seed=42, budget=50)
        self.assertEqual(result[0], {'v0': [self.a], 'v1': [self.b]})
        self.assertEqual(opt.estimate_plan(self.case, result[0], LineRouter()), (2, 1))

    def test_swap_improves(self):
        plan = {'v0': [self.b], 'v1': [self.a]}
        result = opt.improve(self.case, plan, LineRouter(), seed=42, budget=50)
        self.assertEqual(result[0], {'v0': [self.a], 'v1': [self.b]})

    def test_no_beneficial_move_and_temporary_worsening(self):
        case = fixture(transfers=(self.a,))
        plan = {'v0': [self.a]}
        result, stats = opt._run(case, plan, LineRouter(), seed=42, budget=50)
        self.assertEqual(stats['initial_score'], stats['best_score'])
        self.assertGreater(stats['accepted_worse'], 0)
        self.assertGreater(stats['tabu_rejections'], 0)
        self.assertTrue(all(opt.estimate_plan(case, p, LineRouter()) >= stats['initial_score']
                            for p in result))

    def test_empty_plan(self):
        case = fixture(transfers=())
        result, stats = opt._run(case, {}, LineRouter(), seed=42, budget=100)
        self.assertEqual(result, [])
        self.assertEqual(stats['evaluations'], 0)

    def test_capacity_filter(self):
        a = Transfer('a', 's0', 's1', 8)
        case = fixture(capacities=(10, 5), transfers=(a,))
        self.assertEqual(opt.improve(case, {'v0': [a]}, LineRouter(), seed=42, budget=100), [])

    def test_unreachable_filter(self):
        case = fixture(transfers=(self.a,))
        router = LineRouter(unreachable={('10', '0')})
        self.assertEqual(opt.improve(case, {'v0': [self.a]}, router, seed=42, budget=100), [])

    def test_deadline_filter(self):
        case = fixture(transfers=(self.a,), deadline=2)
        self.assertEqual(opt.improve(case, {'v0': [self.a]}, LineRouter(), seed=42, budget=100), [])

    def test_budget_and_path_cache(self):
        plan = {'v0': [self.b, self.a]}
        router = LineRouter()
        result, stats = opt._run(self.case, plan, router, seed=42, budget=3)
        self.assertEqual(stats['evaluations'], 3)
        self.assertTrue(all(v == 1 for v in router.calls.values()))
        self.assertEqual(opt.improve(self.case, plan, LineRouter(), seed=42, budget=0), [])
        with self.assertRaises(ValueError):
            opt.improve(self.case, plan, LineRouter(), seed=42, budget=-1)

    def test_preservation_reproducibility_and_independence(self):
        plan = {'v0': [self.b, self.a], 'v1': []}
        before = signature(plan)
        candidates = opt.improve(self.case, plan, LineRouter(), seed=42, budget=200)
        other = opt.improve(self.case, plan, LineRouter(), seed=42, budget=200)
        self.assertEqual(candidates, other)
        self.assertEqual(before, signature(plan))
        self.assertTrue(0 < len(candidates) <= opt.MAX_CANDIDATES)
        self.assertEqual(len(set(map(signature, candidates))), len(candidates))
        self.assertNotIn(before, list(map(signature, candidates)))
        scores = []
        for candidate in candidates:
            self.assertEqual(all_transfers(candidate), all_transfers(plan))
            scores.append(opt.estimate_plan(self.case, candidate, LineRouter()))
            self.assertIsNot(candidate['v0'], plan['v0'])
        self.assertEqual(scores, sorted(scores))
        for i, candidate in enumerate(candidates):
            for other in candidates[i+1:]:
                for tid in candidate:
                    self.assertIsNot(candidate[tid], other[tid])
        candidates[0]['v0'].clear()
        self.assertEqual(before, signature(plan))

    def test_invalid_plans(self):
        for plan in ({'v0': [self.a]}, {'v0': [self.a, self.a, self.b]},
                     {'bad': [self.a, self.b]}):
            with self.assertRaises(ValueError):
                opt.improve(self.case, plan, LineRouter(), seed=42, budget=50)

    def test_reverse_move_and_aspiration(self):
        state = ((0, 1), ())
        neighbor, affected = opt._apply(state, ('relocate', 0, 0, 1, 0))
        removed, added = opt._changed_arcs(state, neighbor, affected)
        inverse_removed, inverse_added = opt._changed_arcs(neighbor, state, affected)
        self.assertEqual(inverse_added, removed)
        self.assertEqual(inverse_removed, added)
        self.assertFalse(opt._admissible(inverse_added, removed, (10, 1), (10, 1)))
        self.assertTrue(opt._admissible(inverse_added, removed, (9, 100), (10, 1)))

    def test_makespan_tie_break(self):
        self.assertLess(opt._score(((5, 5), (5, 5))), opt._score(((10, 10), (0, 0))))


if __name__ == '__main__':
    unittest.main()
