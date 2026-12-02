"""End-to-end tests for solve.py, checked against the official evaluator."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import allocation
import solve as solve_module
from solve import solve

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "benchmarks_v2" / "cases"


def load_case(name):
    return json.loads((CASES / f"{name}.json").read_text(encoding="utf-8-sig"))


class TestSolve(unittest.TestCase):
    def test_greedy_control_case_matches_reference(self):
        # The official control run: complete, 8 minutes, 4.9 km.
        result = solve(load_case("edge_closure_detour"), method="greedy")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["chosen"], "greedy")
        self.assertAlmostEqual(result["distance_km"], 4.9, delta=1e-9)
        self.assertAlmostEqual(result["makespan_minutes"], 8.0, delta=1e-9)
        self.assertEqual(len(result["reroute_log"]["reroutes"]), 1)

    def test_balanced_case_yields_empty_complete_solution(self):
        result = solve(load_case("edge_balanced"), method="greedy")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["distance_km"], 0.0)
        self.assertEqual(result["makespan_minutes"], 0.0)
        self.assertEqual(result["reroute_log"], {"reroutes": []})

    def test_parallel_vans_case(self):
        result = solve(load_case("edge_parallel_vans"), method="greedy")
        self.assertEqual(result["status"], "ok")
        self.assertAlmostEqual(result["distance_km"], 3.5, delta=1e-9)
        self.assertAlmostEqual(result["makespan_minutes"], 4.0, delta=1e-9)

    def test_tabu_winner_is_complete_and_not_worse_than_greedy(self):
        case = load_case("easy_morning_s11")
        greedy = solve(case, method="greedy")
        tabu = solve(case, method="tabu", seed=42, budget=2000)
        self.assertEqual(greedy["status"], "ok")
        self.assertEqual(tabu["status"], "ok")
        # Greedy itself is among the tabu candidates, so the lexicographic
        # winner cannot be worse than greedy.
        self.assertLessEqual((tabu["distance_km"], tabu["makespan_minutes"]),
                             (greedy["distance_km"], greedy["makespan_minutes"]))

    def test_solution_stops_always_carry_edge_ids(self):
        result = solve(load_case("easy_morning_s11"), method="tabu", seed=42)
        self.assertEqual(result["status"], "ok")
        stops = [stop for route in result["solution"]["routes"]
                 for stop in route["stops"]]
        self.assertTrue(stops)
        for stop in stops:
            self.assertIsInstance(stop["edge_ids"], list)

    def test_diagnostics_when_no_plan_can_be_built(self):
        case = load_case("edge_parallel_vans")
        with mock.patch.object(allocation, "build_greedy",
                               side_effect=allocation.AllocationError("no reachable pair")):
            result = solve(case, method="greedy")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["candidates"][0]["name"], "greedy")
        self.assertIn("no reachable pair", result["candidates"][0]["reason"])

    def test_cli_writes_solution_and_reroute_pair(self):
        case_path = CASES / "edge_closure_detour.json"
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "introai-solution.json"
            with contextlib.redirect_stdout(io.StringIO()) as console:
                code = solve_module.main([str(case_path), "--method", "greedy",
                                          "--output", str(output)])
            self.assertEqual(code, 0)
            solution = json.loads(output.read_text())
            log = json.loads(output.with_suffix(".reroutes.json").read_text())
        self.assertIn("status", json.loads(console.getvalue()))
        self.assertEqual(set(solution), {"routes"})
        self.assertEqual(set(log), {"reroutes"})
        self.assertEqual(len(log["reroutes"]), 1)


if __name__ == "__main__":
    unittest.main()
