"""Reproducible optimization verification using the unchanged v2 evaluator.

Default: archived Greedy and evaluator routing, stop-plan-only comparison.
With --team-dir: actual allocation.py and routing.py, explicit edge_ids from
an independent test replay. With --team-simulation: use Member 4's simulate
instead (requires --team-dir and the actual simulation.py).
Never mix rows from these different modes in one performance table.
"""
import argparse
import csv
from dataclasses import dataclass
import importlib.util
import json
from pathlib import Path
import sys
import time

import optimization as opt
from test_support import Path as RoutePath, fingerprint, from_stops, signature, to_stops
from benchmark_replay import replay


class RouterAdapter:
    def __init__(self, benchmark, case):
        self.graph = benchmark.RoadGraph(case)

    def path(self, from_node, to_node, closed_edges=frozenset()):
        value = self.graph.path(from_node, to_node, closed_edges)
        return None if value is None else RoutePath(*value)


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f'Cannot load {path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@dataclass(frozen=True)
class Context:
    root: Path
    evaluator: object
    allocation: object = None
    routing: object = None
    simulation: object = None

    @property
    def mode(self):
        if self.simulation:
            return 'team_simulation_explicit_edges'
        if self.allocation:
            return 'team_modules_test_replay_explicit_edges'
        return 'archived_stop_plan_only'


def make_context(root, team_dir=None, team_simulation=False):
    benchmark = load_module('benchmark_v2', root / 'benchmark.py')
    if team_dir is None:
        if team_simulation:
            raise ValueError('--team-simulation requires --team-dir')
        return Context(root, benchmark)
    sys.path.insert(0, str(team_dir.resolve()))
    routing = load_module('routing', team_dir / 'routing.py')
    allocation = load_module('allocation', team_dir / 'allocation.py')
    simulation = (load_module('simulation', team_dir / 'simulation.py')
                  if team_simulation else None)
    return Context(root, benchmark, allocation, routing, simulation)


def select_entries(context, all_cases, case_ids=None):
    entries = load_json(context.root / 'manifest.json')['cases']
    if case_ids:
        selected = [e for e in entries if e['id'] in case_ids]
        if {e['id'] for e in selected} != set(case_ids):
            raise ValueError('Unknown case ID requested')
        return selected
    return entries if all_cases else [e for e in entries
                                      if e['id'].startswith('edge_') or e['id'].endswith('_s11')]


def initial_plan(context, case):
    if context.allocation:
        router = context.routing.make_router(case)
        return context.allocation.build_greedy(case, router), router
    greedy = load_json(context.root / 'results' / 'solutions' / (case['id'] + '.greedy.json'))
    return from_stops(case, greedy), RouterAdapter(context.evaluator, case)


def evaluate_plan(context, case, plan, router):
    if context.allocation:
        stop_plan = context.allocation.to_stops(plan)
        simulator = context.simulation.simulate if context.simulation else replay
        solution, log = simulator(case, stop_plan, router)
        if any('edge_ids' not in stop for route in solution['routes'] for stop in route['stops']):
            raise ValueError('Explicit edge_ids are required on every stop')
    else:
        solution, log = to_stops(plan), None
    metrics = context.evaluator.evaluate(case, solution)
    reroutes = len(log['reroutes']) if log is not None else metrics['reroute_count']
    return metrics, reroutes


def metric_key(metrics):
    return opt.Cost(metrics['distance_km'], metrics['makespan_minutes'])


def verify_candidates(case, plan, initial, candidates, stats, budget):
    assert plan == initial, 'Input plan was mutated'
    assert stats['budget_spent'] <= budget and len(candidates) <= opt.MAX_CANDIDATES
    assert len(set(map(signature, candidates))) == len(candidates)
    assert signature(initial) not in set(map(signature, candidates))
    capacities = {t['id']: t['capacity'] for t in case['trucks']}
    lists = [route for p in [plan, *candidates] for route in p.values()]
    assert len({id(route) for route in lists}) == len(lists), 'Shared route lists'
    for candidate in candidates:
        assert fingerprint(candidate) == fingerprint(initial)
        assert all(t.count <= capacities[tid] for tid, route in candidate.items() for t in route)


@dataclass
class Comparison:
    baseline: object = None
    baseline_reroutes: int = 0
    best: object = None
    best_reroutes: int = 0
    selected: str = 'none'
    complete: int = 0
    incomplete: int = 0
    rejected: int = 0
    first_actual: object = None
    baseline_error: str = ''
    errors: str = ''


def compare_plans(context, case, plan, candidates, router):
    result = Comparison()
    for i, candidate in enumerate([plan, *candidates]):
        try:
            metrics, reroutes = evaluate_plan(context, case, candidate, router)
        except ValueError as exc:
            if i == 0:
                result.baseline_error = str(exc)
            else:
                result.rejected += 1
                result.errors += f'{i}: {exc}; '
            continue
        if i == 0:
            result.baseline, result.baseline_reroutes = metrics, reroutes
        else:
            if i == 1:
                result.first_actual = metric_key(metrics) if metrics['complete'] else None
            if metrics['complete']:
                result.complete += 1
            else:
                result.incomplete += 1
        if metrics['complete'] and (result.best is None or metric_key(metrics) < metric_key(result.best)):
            result.best, result.best_reroutes = metrics, reroutes
            result.selected = 'greedy' if i == 0 else str(i)
    return result


def make_row(context, case, entry, seed, budget, stats, candidates, duration, static_first, comparison):
    base, best = comparison.baseline, comparison.best
    initial = stats['initial_score']
    first = comparison.first_actual
    return {'case': entry['id'], 'difficulty': entry['difficulty'], 'period': case['period'],
            'mode': context.mode, 'seed': seed, 'budget': budget,
            'neighbor_evaluations': stats['budget_spent'], 'iterations': stats['iterations'],
            'accepted_worse': stats['accepted_worse'], 'tabu_rejections': stats['tabu_rejections'],
            'aspirations': stats['aspirations'], 'search_seconds': round(duration, 6),
            'candidates': len(candidates), 'complete_candidates': comparison.complete,
            'incomplete_candidates': comparison.incomplete, 'rejected_candidates': comparison.rejected,
            'greedy_complete': bool(base and base['complete']), 'selected_complete': bool(best),
            'selected': comparison.selected, 'greedy_km': base['distance_km'] if base else '',
            'greedy_makespan': base['makespan_minutes'] if base else '',
            'selected_km': best['distance_km'] if best else '',
            'selected_makespan': best['makespan_minutes'] if best else '',
            'static_greedy_km': initial.distance_km, 'static_greedy_makespan': initial.minutes,
            'static_first_candidate_km': static_first.distance_km if static_first else '',
            'static_first_candidate_makespan': static_first.minutes if static_first else '',
            'actual_first_candidate_km': first.distance_km if first else '',
            'actual_first_candidate_makespan': first.minutes if first else '',
            'greedy_reroutes': comparison.baseline_reroutes, 'selected_reroutes': comparison.best_reroutes,
            'baseline_error': comparison.baseline_error, 'candidate_errors': comparison.errors}


def run_case(context, entry, seed, budget):
    case = load_json(context.root / entry['file'])
    plan, router = initial_plan(context, case)
    initial = {tid: list(route) for tid, route in plan.items()}
    start = time.perf_counter()
    candidates, stats = opt._run(case, plan, router, seed=seed, budget=budget)
    duration = time.perf_counter() - start
    verify_candidates(case, plan, initial, candidates, stats, budget)
    static_first = opt.estimate_plan(case, candidates[0], router) if candidates else None
    comparison = compare_plans(context, case, plan, candidates, router)
    context.evaluator.RoadGraph.path.cache_clear()
    return make_row(context, case, entry, seed, budget, stats, candidates,
                    duration, static_first, comparison)


def write_rows(output, rows):
    if not rows:
        raise ValueError('No benchmark entries selected')
    with output.open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(root, output, seed, budget, all_cases=False, team_dir=None,
        team_simulation=False, case_ids=None):
    context = make_context(root, team_dir, team_simulation)
    entries = select_entries(context, all_cases, case_ids)
    rows = [run_case(context, entry, seed, budget) for entry in entries]
    write_rows(output, rows)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('benchmark_dir', type=Path)
    parser.add_argument('--output', type=Path, default=Path('smoke_results.csv'))
    parser.add_argument('--seed', type=int, default=opt.DEFAULT_SEED)
    parser.add_argument('--budget', type=int, default=opt.DEFAULT_BUDGET)
    parser.add_argument('--all', action='store_true')
    parser.add_argument('--case', action='append', dest='case_ids', help='Repeat for specific case IDs')
    parser.add_argument('--team-dir', type=Path, help='Directory containing actual allocation.py and routing.py')
    parser.add_argument('--team-simulation', action='store_true', help='Use actual simulation.py, not test replay')
    args = parser.parse_args()
    rows = run(args.benchmark_dir, args.output, args.seed, args.budget, args.all,
               args.team_dir, args.team_simulation, args.case_ids)
    print(f'{len(rows)} cases; {sum(r["complete_candidates"] for r in rows)} complete candidates; '
          f'{sum(r["selected_complete"] for r in rows)} complete selected plans')
    print('Mode:', rows[0]['mode'], '\nOutput:', args.output)


if __name__ == '__main__':
    main()
