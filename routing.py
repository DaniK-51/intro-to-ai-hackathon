"""Fastest paths on a case's directed road graph for its fixed traffic period."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from heapq import heappop, heappush
from itertools import count
from math import hypot, isfinite
from typing import Iterable


@dataclass(frozen=True)
class Path:
    edge_ids: tuple[str, ...]
    minutes: float
    distance_km: float


@dataclass(frozen=True)
class _Edge:
    id: str
    target: str
    minutes: float
    distance_km: float


class Router:
    def __init__(self, case: dict) -> None:
        period = case["period"]
        self._outgoing: dict[str, list[_Edge]] = {}
        for road in sorted(case["edges"], key=lambda road: road["id"]):
            minutes = float(road["travel_minutes"][period])
            distance_km = float(road["distance_km"])
            if not (isfinite(minutes) and isfinite(distance_km)) or min(minutes, distance_km) < 0:
                raise ValueError(f"Invalid time or distance for road {road['id']!r}")
            edge = _Edge(road["id"], road["to"], minutes, distance_km)
            self._outgoing.setdefault(road["from"], []).append(edge)

        self._coordinates: dict[str, tuple[float, float]] = {}
        for node in case.get("nodes", ()):
            try:
                x, y = float(node["x"]), float(node["y"])
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            if isfinite(x) and isfinite(y):
                self._coordinates[node["id"]] = (x, y)
        self._minutes_per_unit = self._heuristic_scale()
        self._cached_path = lru_cache(maxsize=8192)(self._find_path)

    def path(
        self,
        from_node: str,
        to_node: str,
        closed_edges: Iterable[str] = frozenset(),
    ) -> Path | None:
        """Route between road node IDs using only the supplied closure snapshot."""
        return self._cached_path(from_node, to_node, frozenset(closed_edges))

    def _heuristic_scale(self) -> float:
        scale = float("inf")
        for source, edges in self._outgoing.items():
            for edge in edges:
                gap = self._geometric_distance(source, edge.target)
                if not isfinite(gap):
                    # Even one unmeasured edge could invalidate the bound.
                    return 0.0
                if gap > 0:
                    scale = min(scale, edge.minutes / gap)
        return scale if isfinite(scale) else 0.0

    def _geometric_distance(self, source: str, target: str) -> float:
        if source not in self._coordinates or target not in self._coordinates:
            return float("inf")
        x1, y1 = self._coordinates[source]
        x2, y2 = self._coordinates[target]
        return hypot(x1 - x2, y1 - y2)

    def _estimate(self, source: str, target: str) -> float:
        if self._minutes_per_unit == 0:
            return 0.0
        estimate = self._minutes_per_unit * self._geometric_distance(source, target)
        return estimate if isfinite(estimate) else 0.0

    def _find_path(
        self, source: str, target: str, closed_edges: frozenset[str]
    ) -> Path | None:
        if source == target:
            return Path((), 0.0, 0.0)

        sequence = count()
        # Priority: estimated minutes, then distance already traveled (a lower
        # bound), then insertion order. Outgoing edges are visited by ID.
        queue = [(self._estimate(source, target), 0.0, next(sequence), 0.0, source)]
        best = {source: (0.0, 0.0)}
        previous: dict[str, tuple[str, str]] = {}

        while queue:
            _, distance, _, minutes, node = heappop(queue)
            if (minutes, distance) != best[node]:
                continue
            if node == target:
                edge_ids = []
                while node != source:
                    node, edge_id = previous[node]
                    edge_ids.append(edge_id)
                return Path(tuple(reversed(edge_ids)), minutes, distance)

            for edge in self._outgoing.get(node, ()):
                if edge.id in closed_edges:
                    continue
                candidate = (minutes + edge.minutes, distance + edge.distance_km)
                if edge.target in best and candidate >= best[edge.target]:
                    continue
                best[edge.target] = candidate
                previous[edge.target] = (node, edge.id)
                heappush(
                    queue,
                    (
                        candidate[0] + self._estimate(edge.target, target),
                        candidate[1],
                        next(sequence),
                        candidate[0],
                        edge.target,
                    ),
                )
        return None


def make_router(case: dict) -> Router:
    return Router(case)
