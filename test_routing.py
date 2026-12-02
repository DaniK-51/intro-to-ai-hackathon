import json
import random
import unittest

from routing import Path, make_router


def road(edge_id, source, target, minutes, km=1, **traffic):
    periods = dict.fromkeys(("morning", "daytime", "evening", "night"), minutes)
    periods.update(traffic)
    return {
        "id": edge_id,
        "from": source,
        "to": target,
        "distance_km": km,
        "travel_minutes": periods,
    }


def case(edges, coordinates=None, period="daytime", *, coordinate_fields=("x_km", "y_km"), **extra):
    x_key, y_key = coordinate_fields
    return {
        "period": period,
        "nodes": [
            {"id": node, x_key: x, y_key: y}
            for node, (x, y) in (coordinates or {}).items()
        ],
        "edges": edges,
        **extra,
    }


def dijkstra_minutes(data, source, target, closed):
    """Reference using a linear minimum scan and no router internals."""
    times = {source: 0}
    settled = set()
    while pending := times.keys() - settled:
        node = min(pending, key=times.__getitem__)
        if node == target:
            return times[node]
        settled.add(node)
        for edge in data["edges"]:
            if edge["from"] == node and edge["id"] not in closed:
                destination = edge["to"]
                minutes = times[node] + edge["travel_minutes"][data["period"]]
                times[destination] = min(minutes, times.get(destination, float("inf")))
    return None


def closure_detour_case():
    # Synthetic graph with the directed detours described in the review.
    return case(
        [
            road("A_X", "A", "X", 2, 0.5),
            road("X_D", "X", "D", 3, 2),
            road("D_X", "D", "X", 3, 2),
            road("X_C", "X", "C", 3, 1.2),
            road("C_D", "C", "D", 4, 2.2),
            road("D_C", "D", "C", 4, 2.2),
            road("C_X", "C", "X", 3, 1.2),
            road("D_B", "D", "B", 2, 1),
        ],
        {"A": (-1, 0), "X": (0, 0), "C": (1, 1), "D": (2, 0), "B": (3, 0)},
        stations=[{"id": "origin", "node_id": "A"}, {"id": "destination", "node_id": "B"}],
        events=[{"at_minute": 1, "edge_ids": ["X_D", "D_X"]}],
    )


class RoutingTests(unittest.TestCase):
    def test_direction_and_empty_path(self):
        router = make_router(case([road("A_B", "A", "B", 2, 3)]))
        self.assertEqual(router.path("A", "B"), Path(("A_B",), 2, 3))
        self.assertIsNone(router.path("B", "A"))
        self.assertEqual(router.path("B", "B", {"A_B"}), Path((), 0, 0))
        self.assertIsNone(router.path("A", "B", {"A_B"}))
        self.assertIsNone(router.path("A", "unknown"))
        self.assertIsNone(router.path("unknown", "B"))

    def test_traffic_changes_path(self):
        edges = [
            road("A_D", "A", "D", 2, 3, morning=8, evening=7),
            road("A_B", "A", "B", 2, 1),
            road("B_D", "B", "D", 2, 1),
        ]
        coordinates = {"A": (0, 0), "B": (1, 1), "D": (2, 0)}
        for period in ("morning", "daytime", "evening", "night"):
            with self.subTest(period=period):
                router = make_router(case(edges, coordinates, period))
                expected = (
                    Path(("A_B", "B_D"), 4, 2)
                    if period in {"morning", "evening"}
                    else Path(("A_D",), 2, 3)
                )
                self.assertEqual(router.path("A", "D"), expected)

    def test_closure_detour_and_cache(self):
        data = closure_detour_case()
        router = make_router(data)
        direct = router.path("X", "D")
        self.assertEqual(direct, Path(("X_D",), 3, 2))
        self.assertEqual(router.path("D", "X", {"X_D"}), Path(("D_X",), 3, 2))
        closed = set(data["events"][0]["edge_ids"])
        detour = router.path("X", "D", closed)
        self.assertEqual(detour.edge_ids, ("X_C", "C_D"))
        self.assertEqual(detour.minutes, 7)
        self.assertAlmostEqual(detour.distance_km, 3.4)
        self.assertIs(router.path("X", "D", ["D_X", "X_D"]), detour)
        self.assertEqual(router.path("D", "X", closed).edge_ids, ("D_C", "C_X"))
        closed.add("C_D")
        self.assertIsNone(router.path("X", "D", closed))
        self.assertIs(router.path("X", "D"), direct)
        self.assertIs(router.path("X", "D", {"X_D", "D_X"}), detour)

    def test_explicit_solution_edge_ids_round_trip(self):
        data = json.loads(json.dumps(closure_detour_case()))
        router = make_router(data)
        source, destination = data["stations"]
        before = router.path(source["node_id"], destination["node_id"])
        self.assertEqual(before, Path(("A_X", "X_D", "D_B"), 7, 3.5))

        closed = data["events"][0]["edge_ids"]
        after = router.path(source["node_id"], destination["node_id"], closed)
        self.assertEqual(after.minutes, 11)
        self.assertAlmostEqual(after.distance_km, 4.9)
        stop = {"station_id": destination["id"], "drop": 1, "edge_ids": list(after.edge_ids)}
        solution = {"routes": [{"truck_id": "T1", "stops": [stop]}]}
        self.assertEqual(json.loads(json.dumps(solution)), {
            "routes": [{"truck_id": "T1", "stops": [{
                "station_id": "destination", "drop": 1, "edge_ids": ["A_X", "X_C", "C_D", "D_B"]
            }]}]
        })

    def test_time_ties_use_distance_then_stable_order(self):
        edges = [
            road("10_long", "A", "C", 2, 2),
            road("30_short", "A", "C", 2, 1),
            road("20_short", "A", "C", 2, 1),
        ]
        coordinates = {"A": (0, 0), "C": (1, 0)}
        for order in (edges, list(reversed(edges))):
            router = make_router(case(order, coordinates))
            self.assertEqual(router.path("A", "C"), Path(("20_short",), 2, 1))
            self.assertEqual(
                router.path("A", "C", {"20_short"}), Path(("30_short",), 2, 1)
            )

    def test_coordinate_schema_affects_tied_path(self):
        edges = [
            road("A_B", "A", "B", 2), road("B_D", "B", "D", 5),
            road("A_C", "A", "C", 4), road("C_D", "C", "D", 3),
        ]
        coords = {"A": (0, 0), "B": (0, 3), "C": (3, 0), "D": (4, 0)}
        # B is reached earlier, but C has the smaller estimated total.
        for fields in (("x_km", "y_km"), ("x", "y")):
            with self.subTest(fields=fields):
                router = make_router(case(edges, coords, coordinate_fields=fields))
                self.assertEqual(router.path("A", "D"), Path(("A_C", "C_D"), 7, 2))

        data = case(edges, coords)
        for node in data["nodes"]:
            node.update(x=0, y=0)
        self.assertEqual(make_router(data).path("A", "D"), Path(("A_C", "C_D"), 7, 2))

        for coordinates in (
            {},
            {node: coords[node] for node in "ACD"},
            {**coords, "B": ("invalid", 0)},
            {**coords, "B": (float("nan"), 0)},
            {**coords, "A": (1e308, 0), "B": (-1e308, 0)},
            dict.fromkeys("ABCD", (0, 0)),
        ):
            with self.subTest(coordinates=coordinates):
                router = make_router(case(edges, coordinates))
                self.assertEqual(router.path("A", "D"), Path(("A_B", "B_D"), 7, 2))

    def test_invalid_road_costs_and_missing_period(self):
        for minutes, distance in ((-1, 2), (1, -2), (float("inf"), 2), (1, float("nan"))):
            with self.subTest(minutes=minutes, distance=distance):
                with self.assertRaisesRegex(ValueError, "A_B"):
                    make_router(case([road("A_B", "A", "B", minutes, distance)]))
        with self.assertRaises(KeyError):
            make_router(case([road("A_B", "A", "B", 1)], period="unknown"))

    def test_against_independent_dijkstra(self):
        rng = random.Random(301)
        nodes = "ABCDEFG"
        for graph in range(12):
            coords = {node: (rng.randrange(7), rng.randrange(7)) for node in nodes}
            minimum_time = 0 if graph % 2 else 1
            edges = [
                road(f"{u}_{v}", u, v, rng.randint(minimum_time, 8), rng.randint(0, 8))
                for u in nodes for v in nodes if u != v and rng.random() < 0.42
            ]
            data = case(edges, coords)
            router = make_router(data)
            by_id = {edge["id"]: edge for edge in edges}
            for closed in (set(), {edge["id"] for edge in edges[::3]}):
                for source in nodes:
                    for target in nodes:
                        with self.subTest(graph=graph, source=source, target=target, closed=closed):
                            expected = dijkstra_minutes(data, source, target, closed)
                            path = router.path(source, target, closed)
                            if expected is None:
                                self.assertIsNone(path)
                                continue
                            self.assertIsNotNone(path)
                            self.assertEqual(path.minutes, expected)
                            node = source
                            minutes = km = 0
                            for edge_id in path.edge_ids:
                                self.assertNotIn(edge_id, closed)
                                edge = by_id[edge_id]
                                self.assertEqual(edge["from"], node)
                                node = edge["to"]
                                minutes += edge["travel_minutes"][data["period"]]
                                km += edge["distance_km"]
                            self.assertEqual((node, minutes, km), (target, path.minutes, path.distance_km))


if __name__ == "__main__":
    unittest.main()
