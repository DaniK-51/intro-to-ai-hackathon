"""Reference router: fastest paths on the case road graph.

Implements the team contract: make_router(case) returns an object whose
path(from_node, to_node, closed_edges=frozenset()) returns
Path(edge_ids, minutes, distance_km), or None when unreachable. A path
between identical nodes is empty with zero costs.

The search mirrors the official evaluator's RoadGraph so control runs
line up with benchmark.py: fastest path by travel_minutes[period], ties
broken by total distance. The replay tests use this router because its
search is identical to the official evaluator's RoadGraph, which pins
the expected metrics; solve.py prefers routing.py and falls back to
this module only when routing.py is absent. Known limits: plain
Dijkstra without an A* heuristic, and the cache is per-router-instance
(the graph and period are fixed per case by contract).
"""
from collections import defaultdict, namedtuple
from heapq import heappop, heappush
import math

Path = namedtuple("Path", ("edge_ids", "minutes", "distance_km"))


class Router:
    def __init__(self, case):
        self.period = case["period"]
        self.outgoing = defaultdict(list)
        for edge in case["edges"]:
            self.outgoing[edge["from"]].append(edge)
        self._cache = {}

    def path(self, from_node, to_node, closed_edges=frozenset()):
        key = (from_node, to_node, frozenset(closed_edges))
        if key not in self._cache:
            self._cache[key] = self._search(from_node, to_node, key[2])
        return self._cache[key]

    def _search(self, source, target, closed):
        if source == target:
            return Path((), 0.0, 0.0)
        queue = [(0.0, 0.0, source)]
        best = {source: (0.0, 0.0)}
        parent = {}
        while queue:
            minutes, km, node = heappop(queue)
            if (minutes, km) != best[node]:
                continue
            if node == target:
                route = []
                while node != source:
                    edge = parent[node]
                    route.append(edge["id"])
                    node = edge["from"]
                return Path(tuple(reversed(route)), minutes, km)
            for edge in self.outgoing[node]:
                if edge["id"] in closed:
                    continue
                following = edge["to"]
                cost = (minutes + edge["travel_minutes"][self.period],
                        km + edge["distance_km"])
                if cost < best.get(following, (math.inf, math.inf)):
                    best[following] = cost
                    parent[following] = edge
                    heappush(queue, (*cost, following))
        return None


def make_router(case):
    return Router(case)
