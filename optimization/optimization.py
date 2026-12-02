"""Tabu Search for fixed pickup/delivery pairs (team member 2).

Only uses the team Plan and Router contracts. No dependency on allocation,
routing, simulation, or benchmark implementations. All path estimates use
an empty closure set; the integrator must simulate and evaluate candidates.
"""

from collections import Counter, deque
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from functools import lru_cache
from math import fsum, isfinite
import random
from typing import NamedTuple

DEFAULT_SEED = 42
DEFAULT_BUDGET = 2000
TABU_TENURE = 5          # Remember removed route arcs for five accepted moves.
MAX_CANDIDATES = 5        # The original Greedy plan is checked separately.
NEIGHBORS_PER_STEP = 80   # Random sample per step, bounded by remaining budget.
EPS = 1e-9               # Same deadline tolerance as benchmark v2.


class Cost(NamedTuple):
    """Ordered distance/time cost; plan-level minutes mean makespan."""

    distance_km: float
    minutes: float


class MoveKind(Enum):
    RELOCATE = 'relocate'
    SWAP = 'swap'


@dataclass(frozen=True)
class Move:
    """Move a complete transfer or exchange two complete transfers."""

    kind: MoveKind
    source_vehicle: int
    source_index: int
    target_vehicle: int
    target_index: int


# Reserved endpoints; transfer indices are always non-negative.
ROUTE_START = -1
ROUTE_END = -2


class Arc(NamedTuple):
    vehicle: int
    predecessor: int
    successor: int


def _index(items):
    result = {item['id']: item for item in items}
    if len(result) != len(items):
        raise ValueError('Duplicate ID in case')
    return result


class _Problem:
    """Convert transfer objects to immutable index tuples for safe search."""

    def __init__(self, case, plan, router):
        if not isinstance(plan, Mapping):
            raise TypeError('Plan must map truck IDs to lists of Transfer')
        self.router = router
        self.stations = _index(case['stations'])
        trucks = _index(case['trucks'])
        self.truck_ids = tuple(sorted(trucks))
        if not self.truck_ids:
            raise ValueError('At least one truck is required')
        if set(plan) - set(trucks):
            raise ValueError('Unknown truck in plan')
        self.starts = tuple(trucks[tid]['start_node_id'] for tid in self.truck_ids)
        self.capacities = tuple(trucks[tid]['capacity'] for tid in self.truck_ids)
        self.deadline = float(case['deadline_minutes'])
        if not isfinite(self.deadline) or self.deadline <= 0:
            raise ValueError('Invalid deadline')
        if any(truck['initial_load'] != 0 for truck in trucks.values()):
            raise ValueError('Fixed transfer pairs require initially empty trucks')
        self.transfers = []
        self.origins = []
        self.destinations = []
        self.counts = []
        ids = set()
        pickups = Counter()
        drops = Counter()
        routes = []
        for vehicle, tid in enumerate(self.truck_ids):
            route = []
            for transfer in plan.get(tid, []):
                if transfer.id in ids:
                    raise ValueError('Duplicate transfer ID')
                ids.add(transfer.id)
                source, target = transfer.from_station_id, transfer.to_station_id
                count = transfer.count
                if source not in self.stations or target not in self.stations:
                    raise ValueError('Unknown transfer station')
                if type(count) is not int or not 0 < count <= self.capacities[vehicle]:
                    raise ValueError('Invalid transfer count or initial capacity')
                if self.stations[source]['available'] <= self.stations[source]['target']:
                    raise ValueError('Transfer must start at a surplus station')
                if self.stations[target]['available'] >= self.stations[target]['target']:
                    raise ValueError('Transfer must end at a deficit station')
                pickups[source] += count
                drops[target] += count
                route.append(len(self.transfers))
                self.transfers.append(transfer)
                self.origins.append(self.stations[source]['node_id'])
                self.destinations.append(self.stations[target]['node_id'])
                self.counts.append(count)
            routes.append(tuple(route))
        # Fixed source and destination totals guarantee stock feasibility even
        # if multiple trucks visit a station in a different time order.
        for sid, station in self.stations.items():
            if station['available'] - pickups[sid] + drops[sid] != station['target']:
                raise ValueError('Initial plan must exactly balance every station')
        self.initial = tuple(routes)
        self.path_cache = {}
        # Bound route cache; it belongs to this one search, not to the module.
        self.route_cost = lru_cache(maxsize=8192)(self._route_cost)

    def leg_cost(self, source, target):
        key = (source, target)
        if key not in self.path_cache:
            path = self.router.path(source, target, closed_edges=frozenset())
            if path is None:
                self.path_cache[key] = None
            else:
                minutes, km = float(path.minutes), float(path.distance_km)
                if not (isfinite(minutes) and isfinite(km) and minutes >= 0 and km >= 0):
                    raise ValueError('Router returned an invalid path cost')
                self.path_cache[key] = Cost(km, minutes)
        return self.path_cache[key]

    def _route_cost(self, vehicle, route):
        current = self.starts[vehicle]
        legs = []
        for transfer in route:
            if self.counts[transfer] > self.capacities[vehicle]:
                return None
            source = self.origins[transfer]
            target = self.destinations[transfer]
            approach = self.leg_cost(current, source)
            delivery = self.leg_cost(source, target)
            if approach is None or delivery is None:
                return None
            legs.extend((approach, delivery))
            current = target
        km = fsum(leg.distance_km for leg in legs)
        minutes = fsum(leg.minutes for leg in legs)
        if minutes > self.deadline + EPS:
            return None
        return Cost(km, minutes)

    def decode(self, state):
        # Fresh dictionary and route lists. Transfer objects are only read;
        # preserving them avoids changing the allocator's representation.
        return {tid: [self.transfers[i] for i in state[v]]
                for v, tid in enumerate(self.truck_ids)}


def _score(costs):
    if any(cost is None for cost in costs):
        return None
    # Compare lexicographically: distance first, makespan second.
    return Cost(fsum(c.distance_km for c in costs),
                max(c.minutes for c in costs))


def estimate_plan(case, plan, router):
    """Static (distance_km, makespan_minutes), or None if route infeasible.

    Raises ValueError for malformed or unbalanced plans. Does not simulate
    closures. This helper is optional; the team interface is improve().
    """
    problem = _Problem(case, plan, router)
    return _score(tuple(problem.route_cost(v, r) for v, r in enumerate(problem.initial)))


def _moves(state):
    """Enumerate relocate (including intra-truck) and swap moves.

    Relocate destination is the insertion index AFTER removing the transfer.
    Swaps are enumerated only once. Every move keeps full transfer pairs.
    """
    moves = []
    positions = [(v, i) for v, route in enumerate(state) for i in range(len(route))]
    for v, i in positions:
        for w, route in enumerate(state):
            size = len(route) - (v == w)
            for j in range(size + 1):
                if v == w and i == j:
                    continue
                moves.append(Move(MoveKind.RELOCATE, v, i, w, j))
    for a, (v, i) in enumerate(positions):
        for w, j in positions[a + 1:]:
            moves.append(Move(MoveKind.SWAP, v, i, w, j))
    return moves


def _apply(state, move):
    v, i = move.source_vehicle, move.source_index
    w, j = move.target_vehicle, move.target_index
    result = list(state)
    left = list(state[v])
    right = left if v == w else list(state[w])
    if move.kind is MoveKind.RELOCATE:
        right.insert(j, left.pop(i))
    else:
        left[i], right[j] = right[j], left[i]
    result[v], result[w] = tuple(left), tuple(right)
    return tuple(result), tuple(sorted({v, w}))


def _arcs(vehicle, route):
    chain = (ROUTE_START,) + route + (ROUTE_END,)
    return {Arc(vehicle, a, b) for a, b in zip(chain, chain[1:])}


def _changed_arcs(before, after, affected):
    old = set().union(*(_arcs(v, before[v]) for v in affected))
    new = set().union(*(_arcs(v, after[v]) for v in affected))
    return old - new, new - old


def _admissible(added, tabu, score, best_score):
    # Aspiration overrides tabu only for a strict new global best.
    return not (added & tabu) or score < best_score


def _run(case, plan, router, *, seed, budget):
    if type(budget) is not int or budget < 0:
        raise ValueError('budget must be a non-negative integer')
    rng = random.Random(seed)
    problem = _Problem(case, plan, router)
    current = problem.initial
    current_costs = tuple(problem.route_cost(v, r) for v, r in enumerate(current))
    current_score = _score(current_costs)
    if current_score is None:
        raise ValueError('Initial Greedy plan is statically infeasible')
    best_state, best_score = current, current_score
    # Keep several top feasible distinct states, even if they are not better
    # than Greedy: actual closures can change the final ranking.
    archive = {}
    memory = deque(maxlen=TABU_TENURE)
    stats = {'budget_spent': 0, 'iterations': 0, 'accepted_worse': 0,
             'tabu_rejections': 0, 'aspirations': 0,
             'initial_score': current_score, 'best_score': best_score}

    while stats['budget_spent'] < budget:
        moves = _moves(current)
        if not moves:
            break
        rng.shuffle(moves)
        tabu = set().union(*memory) if memory else set()
        seen = set()
        chosen = None
        sampled = 0
        for move in moves:
            if sampled >= NEIGHBORS_PER_STEP or stats['budget_spent'] >= budget:
                break
            candidate, affected = _apply(current, move)
            if candidate == current or candidate in seen:
                continue
            seen.add(candidate)
            # Count every evaluated distinct neighbor, including infeasible
            # and tabu-rejected ones. Initial estimate is not a neighbor.
            sampled += 1
            stats['budget_spent'] += 1
            costs = list(current_costs)
            for vehicle in affected:
                costs[vehicle] = problem.route_cost(vehicle, candidate[vehicle])
            score = _score(costs)
            if score is None:
                continue
            if candidate != problem.initial:
                archive[candidate] = score
                if len(archive) > MAX_CANDIDATES:
                    worst = max(archive, key=lambda state: (archive[state], state))
                    del archive[worst]
            removed, added = _changed_arcs(current, candidate, affected)
            if not _admissible(added, tabu, score, best_score):
                stats['tabu_rejections'] += 1
                continue
            # Stable tie-break by tuple of transfer indices in sorted truck order.
            rank = (score, candidate)
            if chosen is None or rank < chosen[0]:
                chosen = (rank, tuple(costs), removed, bool(added & tabu))
        if chosen is None:
            break
        (next_score, next_state), next_costs, removed, was_tabu = chosen
        if was_tabu:
            stats['aspirations'] += 1
        if next_score > current_score:
            stats['accepted_worse'] += 1
        # Accept the best admissible sampled neighbor, even if worse.
        current, current_score, current_costs = next_state, next_score, next_costs
        memory.append(removed)
        stats['iterations'] += 1
        if (current_score, current) < (best_score, best_state):
            best_state, best_score = current, current_score

    stats['best_score'] = best_score
    stats['path_cache_entries'] = len(problem.path_cache)
    states = sorted(archive, key=lambda state: (archive[state], state))
    return [problem.decode(state) for state in states], stats


def improve(case, plan, router, *, seed, budget):
    """Return up to five distinct feasible candidate Plans, excluding Greedy.

    Does not mutate case, plan, or Transfer objects. The caller owns all
    returned route lists. Ranking is static; simulate the original Greedy
    and each candidate, then choose the best COMPLETE evaluated solution.
    budget=0 or no feasible different neighbor returns an empty list.
    """
    candidates, _ = _run(case, plan, router, seed=seed, budget=budget)
    return candidates
