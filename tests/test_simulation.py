"""Tests for simulation.py, checked against the official evaluator.

The nine reference fixtures in benchmarks_v2/reference pair a control
stop plan with the metrics benchmark.py must report. The three closure
fixtures pin the three maneuvers: detour around a closed edge, closure
at the same minute as the entry, and finishing an already-started
traversal.
"""
import copy
import importlib.util
import io
import json
import pathlib
import unittest
from contextlib import redirect_stdout

from routing_stub import make_router
from simulation import SimulationError, simulate

ROOT = pathlib.Path(__file__).resolve().parent.parent
BENCHMARKS = ROOT / "benchmarks_v2"


def _load_evaluator():
    spec = importlib.util.spec_from_file_location(
        "official_benchmark", BENCHMARKS / "benchmark.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


benchmark = _load_evaluator()

# Fixture -> number of replans our simulation must perform. The archive
# reference for edge_submitted_detour ships a hand-picked explicit path,
# so the evaluator counts no reroute there while we still replan.
FIXTURE_REROUTES = {
    "edge_balanced": 0,
    "edge_capacity_multiple_trips": 0,
    "edge_closure_at_junction": 1,
    "edge_closure_detour": 1,
    "edge_closure_during_traversal": 0,
    "edge_parallel_vans": 0,
    "edge_single_transfer": 0,
    "edge_submitted_detour": 1,
    "edge_traffic_changes_path": 0,
}


def load_fixture(name):
    case = json.loads((BENCHMARKS / "cases" / f"{name}.json").read_text())
    reference = json.loads((BENCHMARKS / "reference" / f"{name}.json").read_text())
    plan = copy.deepcopy(reference["solution"])
    for route in plan["routes"]:
        for stop in route["stops"]:
            stop.pop("edge_ids", None)  # simulate() drives the legs itself
    return case, plan, reference["expected"]


def tiny_case(*, links, stations, trucks, events=(), deadline=180):
    """Build a minimal case dict. links: (id, from, to, km, minutes)."""
    nodes = sorted({node for _, src, dst, _, _ in links for node in (src, dst)})
    return {
        "version": 2, "id": "tiny", "difficulty": "edge", "period": "morning",
        "day_type": "weekday", "deadline_minutes": deadline, "synthetic": True,
        "distance_model": "weighted_graph",
        "nodes": [{"id": node} for node in nodes],
        "edges": [{"id": eid, "from": src, "to": dst, "distance_km": km,
                   "travel_minutes": {"morning": minutes, "daytime": minutes,
                                      "evening": minutes, "night": minutes}}
                  for eid, src, dst, km, minutes in links],
        "stations": [{"id": sid, "node_id": node, "available": available,
                      "target": target} for sid, node, available, target in stations],
        "trucks": [{"id": tid, "start_node_id": node, "capacity": capacity,
                    "initial_load": 0} for tid, node, capacity in trucks],
        "events": [{"at_minute": at, "edge_ids": ids} for at, ids in events],
    }


def plan(*routes):
    return {"routes": [{"truck_id": tid, "stops": stops} for tid, stops in routes]}


class TestReferenceFixtures(unittest.TestCase):
    def test_metrics_match_expected(self):
        for name, reroutes in FIXTURE_REROUTES.items():
            with self.subTest(name):
                case, stop_plan, expected = load_fixture(name)
                solution, log = simulate(case, stop_plan, make_router(case))
                result = benchmark.evaluate(case, solution)
                self.assertTrue(result["complete"], name)
                self.assertEqual(result["unmet_target"], expected["unmet_target"], name)
                self.assertAlmostEqual(result["makespan_minutes"],
                                       expected["makespan_minutes"], delta=1e-9)
                self.assertAlmostEqual(result["distance_km"],
                                       expected["distance_km"], delta=1e-9)
                # Explicit paths never make the evaluator auto-reroute;
                # our own replans are counted by the separate log.
                self.assertEqual(result["reroute_count"], 0, name)
                self.assertEqual(len(log["reroutes"]), reroutes, name)

    def test_idle_trucks_get_empty_routes(self):
        case, _, expected = load_fixture("edge_balanced")
        stop_plan = plan(("v0", []), ("v1", []))
        solution, log = simulate(case, stop_plan, make_router(case))
        result = benchmark.evaluate(case, solution)
        self.assertTrue(result["complete"])
        self.assertEqual(result["makespan_minutes"], 0.0)
        self.assertEqual(result["distance_km"], 0.0)
        self.assertEqual(log["reroutes"], [])
        self.assertEqual(solution, plan(("v0", []), ("v1", [])))


class TestClosureManeuvers(unittest.TestCase):
    def test_detour_replans_from_reached_node(self):
        case, stop_plan, _ = load_fixture("edge_closure_detour")
        solution, log = simulate(case, stop_plan, make_router(case))
        # closed_edge_ids lists the closed edges that sat in the undriven
        # remainder (contract: "затронувшие остаток"); D_X was closed too
        # but never in the remainder.
        self.assertEqual(log["reroutes"], [{
            "at_minute": 2.0, "truck_id": "v0", "node_id": "X", "station_id": "d",
            "closed_edge_ids": ["X_D"],
            "old_edge_ids": ["X_D"], "new_edge_ids": ["X_C", "C_D"],
        }])
        stops = {r["truck_id"]: r["stops"] for r in solution["routes"]}
        self.assertEqual(stops["v0"][0], {"station_id": "a", "pickup": 6, "edge_ids": []})
        # The driven prefix A_X survives the replan of the rest.
        self.assertEqual(stops["v0"][1],
                         {"station_id": "d", "drop": 6, "edge_ids": ["A_X", "X_C", "C_D"]})
        self.assertEqual(stops["v1"][0], {"station_id": "b", "pickup": 6, "edge_ids": []})
        self.assertEqual(stops["v1"][1],
                         {"station_id": "d", "drop": 6, "edge_ids": ["B_D"]})

    def test_closure_at_junction_beats_entry(self):
        case, stop_plan, _ = load_fixture("edge_closure_at_junction")
        solution, log = simulate(case, stop_plan, make_router(case))
        self.assertEqual(log["reroutes"], [{
            "at_minute": 2.0, "truck_id": "v0", "node_id": "X", "station_id": "d",
            "closed_edge_ids": ["X_D"],
            "old_edge_ids": ["X_D"], "new_edge_ids": ["X_C", "C_D"],
        }])
        stop = solution["routes"][0]["stops"][1]
        self.assertNotIn("X_D", stop["edge_ids"])

    def test_closure_during_traversal_finishes_edge(self):
        case, stop_plan, _ = load_fixture("edge_closure_during_traversal")
        solution, log = simulate(case, stop_plan, make_router(case))
        self.assertEqual(log["reroutes"], [])
        stop = solution["routes"][0]["stops"][1]
        self.assertEqual(stop["edge_ids"], ["A_X", "X_D"])

    def test_verbose_output_shows_event_and_recalc_times(self):
        case, stop_plan, _ = load_fixture("edge_closure_detour")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            simulate(case, stop_plan, make_router(case), verbose=True)
        out = buffer.getvalue()
        self.assertIn("event received", out)
        self.assertIn("t=1", out)  # the closure arrives mid-drive
        self.assertIn("t=2", out)  # the path is rebuilt at the node
        self.assertIn("[X_D] -> [X_C, C_D]", out)


class TestFailureModes(unittest.TestCase):
    def setUp(self):
        self.case = tiny_case(
            links=[("A_D", "A", "D", 1.0, 2.0), ("B_D", "B", "D", 1.5, 3.0)],
            stations=[("a", "A", 6, 0), ("b", "B", 5, 0), ("d", "D", 0, 11)],
            trucks=[("v0", "A", 10)])

    def check(self, stop_plan, status, *, case=None):
        with self.assertRaises(SimulationError) as raised:
            simulate(case or self.case, stop_plan, make_router(case or self.case))
        self.assertEqual(raised.exception.status, status)
        return raised.exception

    def test_unknown_station_is_error(self):
        error = self.check(plan(("v0", [{"station_id": "zzz", "pickup": 1}])), "error")
        self.assertEqual(error.truck_id, "v0")

    def test_negative_quantity_is_error(self):
        self.check(plan(("v0", [{"station_id": "a", "pickup": -1}])), "error")

    def test_stock_violation_is_error(self):
        self.check(plan(("v0", [{"station_id": "a", "pickup": 7},
                                {"station_id": "d", "drop": 7}])), "error")

    def test_capacity_violation_is_error(self):
        # Both stations sit at node A so the violation cannot be masked
        # by an unreachable leg.
        case = tiny_case(
            links=[("A_D", "A", "D", 1.0, 2.0)],
            stations=[("a", "A", 6, 0), ("b", "A", 5, 0), ("d", "D", 0, 11)],
            trucks=[("v0", "A", 10)])
        self.check(plan(("v0", [{"station_id": "a", "pickup": 6},
                                {"station_id": "b", "pickup": 5}])), "error", case=case)

    def test_deadline_overrun_is_incomplete(self):
        case = tiny_case(
            links=[("A_D", "A", "D", 1.0, 10.0)],
            stations=[("a", "A", 5, 0), ("d", "D", 0, 5)],
            trucks=[("v0", "A", 10)], deadline=3)
        error = self.check(plan(("v0", [{"station_id": "a", "pickup": 5},
                                        {"station_id": "d", "drop": 5}])),
                           "incomplete", case=case)
        self.assertEqual(error.truck_id, "v0")
        self.assertIn("deadline", error.reason)

    def test_no_detour_is_incomplete(self):
        case = tiny_case(
            links=[("A_X", "A", "X", 1.0, 2.0), ("X_D", "X", "D", 1.0, 2.0)],
            stations=[("a", "A", 5, 0), ("d", "D", 0, 5)],
            trucks=[("v0", "A", 10)], events=[(1.0, ["X_D"])])
        error = self.check(plan(("v0", [{"station_id": "a", "pickup": 5},
                                        {"station_id": "d", "drop": 5}])),
                           "incomplete", case=case)
        self.assertEqual(error.truck_id, "v0")
        self.assertEqual(error.at_minute, 2.0)  # replan happens on arrival at X
        self.assertIn("no detour", error.reason)


if __name__ == "__main__":
    unittest.main()
