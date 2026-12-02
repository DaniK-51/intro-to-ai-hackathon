"""Fastest paths on a case's directed road graph for its fixed traffic period."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from heapq import heappop, heappush
from itertools import count
from math import hypot, isfinite
from typing import Iterable, NamedTuple


# Bound memory across closure snapshots in long simulations.
_PATH_CACHE_SIZE = 8192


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


class _Label(NamedTuple):
    minutes: float
    distance_km: float


class _QueueEntry(NamedTuple):
    estimated_minutes: float
    distance_km: float
    sequence: int
    label: _Label
    node: str


def _build_graph(case: dict) -> dict[str, list[_Edge]]:
    period = case["period"]
    outgoing: dict[str, list[_Edge]] = {}
    for road in sorted(case["edges"], key=lambda road: road["id"]):
        minutes = float(road["travel_minutes"][period])
        distance_km = float(road["distance_km"])
        if not (isfinite(minutes) and isfinite(distance_km)) or min(minutes, distance_km) < 0:
            raise ValueError(f"Invalid time or distance for road {road['id']!r}")
        edge = _Edge(road["id"], road["to"], minutes, distance_km)
        outgoing.setdefault(road["from"], []).append(edge)
    return outgoing


def _read_coordinates(case: dict) -> dict[str, tuple[float, float]]:
    coordinates: dict[str, tuple[float, float]] = {}
    for node in case.get("nodes", ()):
        for x_key, y_key in (("x_km", "y_km"), ("x", "y")):
            try:
                x, y = float(node[x_key]), float(node[y_key])
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            if isfinite(x) and isfinite(y):
                coordinates[node["id"]] = (x, y)
                break
    return coordinates


def _reconstruct(
    source: str, target: str, previous: dict[str, tuple[str, str]], label: _Label
) -> Path:
    edge_ids = []
    while target != source:
        target, edge_id = previous[target]
        edge_ids.append(edge_id)
    return Path(tuple(reversed(edge_ids)), label.minutes, label.distance_km)


class Router:
    def __init__(self, case: dict) -> None:
        self._outgoing = _build_graph(case)
        self._coordinates = _read_coordinates(case)
        self._minutes_per_coordinate_unit = self._heuristic_scale()
        self._cached_path = lru_cache(maxsize=_PATH_CACHE_SIZE)(self._find_path)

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
        if self._minutes_per_coordinate_unit == 0:
            return 0.0
        estimate = self._minutes_per_coordinate_unit * self._geometric_distance(source, target)
        return estimate if isfinite(estimate) else 0.0

    def _find_path(
        self, source: str, target: str, closed_edges: frozenset[str]
    ) -> Path | None:
        if source == target:
            return Path((), 0.0, 0.0)

        sequence = count()
        # Priority: estimated minutes, then distance already traveled (a lower
        # bound), then insertion order. Outgoing edges are visited by ID.
        start = _Label(0.0, 0.0)
        queue = [_QueueEntry(self._estimate(source, target), 0.0, next(sequence), start, source)]
        best = {source: start}
        previous: dict[str, tuple[str, str]] = {}

        while queue:
            entry = heappop(queue)
            node, label = entry.node, entry.label
            if label != best[node]:
                continue
            if node == target:
                return _reconstruct(source, target, previous, label)

            for edge in self._outgoing.get(node, ()):
                if edge.id in closed_edges:
                    continue
                candidate = _Label(
                    label.minutes + edge.minutes, label.distance_km + edge.distance_km
                )
                if edge.target in best and candidate >= best[edge.target]:
                    continue
                best[edge.target] = candidate
                previous[edge.target] = (node, edge.id)
                heappush(
                    queue,
                    _QueueEntry(
                        candidate.minutes + self._estimate(edge.target, target),
                        candidate.distance_km,
                        next(sequence),
                        candidate,
                        edge.target,
                    ),
                )
        return None


def make_router(case: dict) -> Router:
    return Router(case)
