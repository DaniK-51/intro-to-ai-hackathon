"""Standalone stop-plan comparison against the UNMODIFIED v2 evaluator.

Test only: archived Greedy is converted to the team Plan contract; the
router adapter uses benchmark.RoadGraph, and evaluate() chooses paths.
This is NOT the team's explicit-edge benchmark or live replanning test.
"""

import argparse
import csv
from dataclasses import dataclass
import importlib.util
import json
from pathlib import Path
import time
from collections import Counter

import optimization as opt


@dataclass(frozen=True)
class Transfer:
    id: str
    from_station_id: str
    to_station_id: str
    count: int


@dataclass(frozen=True)
class RoutePath:
    edge_ids: tuple
    minutes: float
    distance_km: float


class RouterAdapter:
    def __init__(self, benchmark, case):
        self.graph = benchmark.RoadGraph(case)

    def path(self, from_node, to_node, closed_edges=frozenset()):
        value = self.graph.path(from_node, to_node, closed_edges)
        return None if value is None else RoutePath(*value)


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def from_stops(case, solution):
    """Convert consecutive archived pickup/drop pairs into test objects."""
    plan = {truck['id']: [] for truck in case['trucks']}
    for route in solution['routes']:
        stops = route['stops']
        if len(stops) % 2:
            raise ValueError('Expected pairs of stops in archived Greedy')
        for i in range(0, len(stops), 2):
            a, b = stops[i:i+2]
            assert a['pickup'] == b['drop'] > 0
            assert not a.get('drop') and not b.get('pickup')
            tid = route['truck_id']
            plan[tid].append(Transfer(f'{tid}:{i//2}', a['station_id'], b['station_id'], a['pickup']))
    return plan


def to_stops(plan):
    routes = []
    for tid, transfers in sorted(plan.items()):
        stops = []
        for t in transfers:
            stops.extend([{'station_id': t.from_station_id, 'pickup': t.count},
                          {'station_id': t.to_station_id, 'drop': t.count}])
        routes.append({'truck_id': tid, 'stops': stops})
    return {'routes': routes}


def fingerprint(plan):
    return Counter(t for transfers in plan.values() for t in transfers)


def key(metrics):
    return metrics['distance_km'], metrics['makespan_minutes']


def run(root, output, seed, budget, all_cases=False):
    spec = importlib.util.spec_from_file_location('benchmark_v2', root / 'benchmark.py')
    benchmark = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(benchmark)
    manifest = load_json(root / 'manifest.json')
    entries = manifest['cases']
    if not all_cases:
        entries = [e for e in entries if e['id'].startswith('edge_') or e['id'].endswith('_s11')]
    rows = []
    for entry in entries:
        cid = entry['id']
        case = load_json(root / entry['file'])
        greedy = load_json(root / 'results' / 'solutions' / (cid + '.greedy.json'))
        plan = from_stops(case, greedy)
        initial = {tid: list(route) for tid, route in plan.items()}
        router = RouterAdapter(benchmark, case)
        start = time.perf_counter()
        candidates, stats = opt._run(case, plan, router, seed=seed, budget=budget)
        search_seconds = time.perf_counter() - start
        assert plan == initial
        assert stats['evaluations'] <= budget and len(candidates) <= opt.MAX_CANDIDATES
        assert len({tuple((tid, tuple(t.id for t in r)) for tid, r in sorted(p.items()))
                    for p in candidates}) == len(candidates)
        base = benchmark.evaluate(case, to_stops(plan))
        assert base['complete'], f'Archived baseline incomplete: {cid}'
        best, selected = base, 'greedy'
        errors, incomplete, complete = 0, 0, 0
        static_best = opt.estimate_plan(case, candidates[0], router) if candidates else stats['initial_score']
        actual_first = None
        for i, candidate in enumerate(candidates):
            assert fingerprint(candidate) == fingerprint(initial)
            assert all(t.count <= next(truck['capacity'] for truck in case['trucks'] if truck['id'] == tid)
                       for tid, route in candidate.items() for t in route)
            try:
                metrics = benchmark.evaluate(case, to_stops(candidate))
            except ValueError:
                errors += 1
                continue
            if not metrics['complete']:
                incomplete += 1
                continue
            complete += 1
            if i == 0:
                actual_first = key(metrics)
            if key(metrics) < key(best):
                best, selected = metrics, str(i+1)
        rows.append({'case': cid, 'difficulty': entry['difficulty'], 'period': case['period'],
                     'seed': seed, 'budget': budget, 'neighbor_evaluations': stats['evaluations'],
                     'iterations': stats['iterations'], 'accepted_worse': stats['accepted_worse'],
                     'tabu_rejections': stats['tabu_rejections'], 'aspirations': stats['aspirations'],
                     'search_seconds': round(search_seconds, 6), 'candidates': len(candidates),
                     'complete_candidates': complete, 'incomplete_candidates': incomplete,
                     'rejected_candidates': errors, 'greedy_complete': base['complete'],
                     'selected_complete': best['complete'], 'selected': selected,
                     'greedy_km': base['distance_km'], 'greedy_makespan': base['makespan_minutes'],
                     'selected_km': best['distance_km'], 'selected_makespan': best['makespan_minutes'],
                     'static_greedy_km': stats['initial_score'][0], 'static_greedy_makespan': stats['initial_score'][1],
                     'static_first_candidate_km': static_best[0], 'static_first_candidate_makespan': static_best[1],
                     'actual_first_candidate_km': actual_first[0] if actual_first else '',
                     'actual_first_candidate_makespan': actual_first[1] if actual_first else '',
                     'greedy_reroutes': base['reroute_count'], 'selected_reroutes': best['reroute_count']})
        benchmark.RoadGraph.path.cache_clear()
    if not rows:
        raise ValueError('No benchmark entries selected')
    with output.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('benchmark_dir', type=Path)
    parser.add_argument('--output', type=Path, default=Path('smoke_results.csv'))
    parser.add_argument('--seed', type=int, default=opt.DEFAULT_SEED)
    parser.add_argument('--budget', type=int, default=opt.DEFAULT_BUDGET)
    parser.add_argument('--all', action='store_true', help='Run entire manifest (optional)')
    args = parser.parse_args()
    rows = run(args.benchmark_dir, args.output, args.seed, args.budget, args.all)
    print(f'{len(rows)} cases; {sum(r["complete_candidates"] for r in rows)} complete candidates; '
          f'{sum(r["selected_complete"] for r in rows)} complete selected plans')
    print('Output:', args.output)


if __name__ == '__main__':
    main()
