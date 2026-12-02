"""Tests for the independent replay adapter, not Member 4's simulator."""
import unittest

from benchmark_replay import replay
from test_support import Path


class ReplayRouter:
    def __init__(self):
        self.calls = []

    def path(self, source, target, closed_edges=frozenset()):
        self.calls.append((source, target, closed_edges))
        if source == target:
            return Path((), 0, 0)
        if (source, target) == ('A', 'D') and not closed_edges:
            return Path(('A_X', 'X_D'), 4, 2)
        if (source, target) == ('X', 'D') and 'X_D' in closed_edges:
            return Path(('X_C', 'C_D'), 6, 2.4)
        return None


def road(edge_id, source, target, minutes, km):
    return {'id': edge_id, 'from': source, 'to': target,
            'travel_minutes': {'morning': minutes}, 'distance_km': km}


def fixture(closure_minute, edge_id='X_D', deadline=180):
    case = {'period': 'morning', 'deadline_minutes': deadline,
            'events': [{'at_minute': closure_minute, 'edge_ids': [edge_id]}],
            'edges': [road('A_X', 'A', 'X', 2, 1), road('X_D', 'X', 'D', 2, 1),
                      road('X_C', 'X', 'C', 3, 1.2), road('C_D', 'C', 'D', 3, 1.2)],
            'stations': [{'id': 'a', 'node_id': 'A'}, {'id': 'd', 'node_id': 'D'}],
            'trucks': [{'id': 'v0', 'start_node_id': 'A'}]}
    stops = {'routes': [{'truck_id': 'v0', 'stops': [
        {'station_id': 'a', 'pickup': 6}, {'station_id': 'd', 'drop': 6}]}]}
    return case, stops


class ReplayTests(unittest.TestCase):
    def test_closure_revealed_at_next_node(self):
        case, stops = fixture(1)
        router = ReplayRouter()
        solution, log = replay(case, stops, router)
        first, second = solution['routes'][0]['stops']
        self.assertEqual(first['edge_ids'], [])
        self.assertEqual(second['edge_ids'], ['A_X', 'X_C', 'C_D'])
        self.assertEqual(log['reroutes'], [
            {'at_minute': 2.0, 'truck_id': 'v0', 'node_id': 'X', 'station_id': 'd',
             'closed_edge_ids': ['X_D'], 'old_edge_ids': ['X_D'],
             'new_edge_ids': ['X_C', 'C_D']}])
        self.assertEqual(router.calls[-2:], [('A', 'D', frozenset()),
                                             ('X', 'D', frozenset({'X_D'}))])
        self.assertNotIn('edge_ids', stops['routes'][0]['stops'][0])

    def test_entered_edge_can_finish(self):
        case, stops = fixture(3)
        solution, log = replay(case, stops, ReplayRouter())
        self.assertEqual(solution['routes'][0]['stops'][1]['edge_ids'], ['A_X', 'X_D'])
        self.assertEqual(log, {'reroutes': []})

    def test_closed_traversed_edge_does_not_trigger_reroute(self):
        case, stops = fixture(1, 'A_X')
        solution, log = replay(case, stops, ReplayRouter())
        self.assertEqual(solution['routes'][0]['stops'][1]['edge_ids'], ['A_X', 'X_D'])
        self.assertEqual(log, {'reroutes': []})

    def test_deadline_rejected_after_detour(self):
        case, stops = fixture(1, deadline=7)
        with self.assertRaisesRegex(ValueError, 'deadline'):
            replay(case, stops, ReplayRouter())


if __name__ == '__main__':
    unittest.main()
