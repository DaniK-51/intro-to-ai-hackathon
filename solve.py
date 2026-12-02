"""Team solver: build a plan, replay it, emit verified solution files.

Usage:
    python3 solve.py benchmarks_v2/cases/easy_morning_s11.json \\
        --method tabu --seed 42 --output /tmp/introai-solution.json
    python3 benchmarks_v2/benchmark.py evaluate \\
        benchmarks_v2/cases/easy_morning_s11.json /tmp/introai-solution.json \\
        --output /tmp/introai-metrics.json

--method greedy replays the original allocation plan; --method tabu
replays it and every optimization candidate on top of it. Each plan is
played back by simulation.simulate() with explicit edge_ids and then
verified with the official evaluate(); only complete solutions enter
the selection, which takes (distance_km, makespan_minutes)
lexicographically. The winner is written to --output and its replans
next to it as <solution>.reroutes.json (introai-solution.json ->
introai-solution.json.reroutes.json, per 04_SIMULATION.md).

A JSON status goes to stdout. Exit code 0 only when a complete
solution was written. Otherwise no files are written and the status
carries per-candidate diagnostics where "error" means an invalid plan
(bad ids, stock or capacity violations, official evaluate rejecting
the replay) and "incomplete" means the plan cannot be finished as
events unfold (no detour, deadline overrun, unmet target). The router
comes from routing.py when present, else from the temporary stub.
"""
import argparse
import json
from pathlib import Path
from typing import NamedTuple

import allocation
from benchmark_loader import load_benchmark
from simulation import SimulationError, Status, simulate


class Candidate(NamedTuple):
    """A replayed plan that the official evaluator reports complete."""

    name: str
    distance_km: float
    makespan_minutes: float
    solution: dict
    reroute_log: dict
    metrics: dict


def _load_optimization():
    from optimization import optimization
    return optimization


def _make_router(case):
    try:
        import routing
    except ImportError:
        import routing_stub as routing
    return routing.make_router(case)


def _require_edge_ids(solution):
    for route in solution["routes"]:
        for stop in route["stops"]:
            if not isinstance(stop.get("edge_ids"), list):
                raise ValueError(
                    f"{route['truck_id']}: stop {stop['station_id']} lacks edge_ids")


def solve(case, *, method="greedy", seed=42, budget=2000, verbose=False):
    """Replay greedy (and tabu) plans and pick the best complete one.

    Returns a status record. On success it holds status "ok", the chosen
    candidate name, the evaluate() metrics of the winner and the
    (solution, reroute_log) pair. Otherwise it lists per-candidate
    diagnostics instead of the pair.
    """
    benchmark = load_benchmark()
    router = _make_router(case)
    try:
        greedy_plan = allocation.build_greedy(case, router)
    except (allocation.AllocationError, ValueError) as error:
        return {"status": Status.ERROR, "case_id": case.get("id"), "method": method,
                "candidates": [{"name": "greedy", "status": Status.ERROR,
                                "reason": str(error)}]}
    candidates = [("greedy", greedy_plan)]
    if method == "tabu":
        optimization = _load_optimization()
        for index, plan in enumerate(
                optimization.improve(case, greedy_plan, router,
                                     seed=seed, budget=budget), 1):
            candidates.append((f"tabu#{index}", plan))

    records = []
    complete = []
    for name, plan in candidates:
        try:
            stop_plan = allocation.to_stops(plan)
            solution, log = simulate(case, stop_plan, router, verbose=verbose)
            _require_edge_ids(solution)
            metrics = benchmark.evaluate(case, solution)
        except SimulationError as error:
            records.append({"name": name, "status": error.status,
                            "truck_id": error.truck_id,
                            "at_minute": error.at_minute, "reason": error.reason})
            continue
        except (ValueError, KeyError, TypeError) as error:
            records.append({"name": name, "status": Status.ERROR,
                            "reason": str(error)})
            continue
        if metrics["complete"]:
            complete.append(Candidate(name, metrics["distance_km"],
                                      metrics["makespan_minutes"],
                                      solution, log, metrics))
        else:
            records.append({"name": name, "status": Status.INCOMPLETE,
                            "unmet_target": metrics["unmet_target"],
                            "reason": "official evaluate reports incomplete"})
    if not complete:
        status = (Status.INCOMPLETE
                  if any(r["status"] == Status.INCOMPLETE for r in records)
                  else Status.ERROR)
        return {"status": status, "case_id": case.get("id"), "method": method,
                "candidates": records}
    best = min(complete, key=lambda candidate:
               (candidate.distance_km, candidate.makespan_minutes))
    return {"status": Status.OK, "case_id": case.get("id"), "method": method,
            "chosen": best.name, "distance_km": best.distance_km,
            "makespan_minutes": best.makespan_minutes, "metrics": best.metrics,
            "solution": best.solution, "reroute_log": best.reroute_log,
            "candidates": records}


def _write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", type=Path)
    parser.add_argument("--method", choices=("greedy", "tabu"), default="greedy")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--budget", type=int, default=2000)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verbose", action="store_true",
                        help="print event receipts and replans to the console")
    args = parser.parse_args(argv)
    case = json.loads(args.case.read_text(encoding="utf-8-sig"))
    result = solve(case, method=args.method, seed=args.seed,
                   budget=args.budget, verbose=args.verbose)
    if result["status"] != Status.OK:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 1
    log_path = Path(f"{args.output}.reroutes.json")
    _write_json(args.output, result["solution"])
    _write_json(log_path, result["reroute_log"])
    summary = {"status": Status.OK, "case_id": result["case_id"],
               "method": result["method"], "chosen": result["chosen"],
               "complete": True, "distance_km": result["distance_km"],
               "makespan_minutes": result["makespan_minutes"],
               "unmet_target": result["metrics"]["unmet_target"],
               "reroute_count": len(result["reroute_log"]["reroutes"]),
               "candidates": result["candidates"],
               "output": str(args.output), "reroute_log": str(log_path)}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
