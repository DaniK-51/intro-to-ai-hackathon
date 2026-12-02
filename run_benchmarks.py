"""Measure both production CLI modes on the same official v2 cases."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from benchmark_loader import load_benchmark

ROOT = Path(__file__).resolve().parent
BENCHMARK = ROOT / "benchmarks_v2"
MANIFEST = BENCHMARK / "manifest.json"
METHODS = ("greedy", "tabu")
FIELDS = (
    "case_id", "difficulty", "period", "deadline_minutes", "mode", "method",
    "status", "complete", "unmet_target", "distance_km", "makespan_minutes",
    "chosen", "reroute_count", "runtime_ms", "solution_path", "reroute_path",
    "metrics_path", "error",
)
DEFAULT_EXAMPLES = (
    "edge_closure_detour", "easy_morning_s11", "medium_daytime_s22", "hard_evening_s33",
)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def run_case(entry, output, workspace, keep, seed):
    case_path = BENCHMARK / entry["file"]
    case = read_json(case_path)
    for method in METHODS:
        yield run_method(case_path, case, method, seed, output, workspace, keep)


def run_method(case_path, case, method, seed, output, workspace, keep):
    key = f"{case['id']}.{method}"
    solution = workspace / f"{key}.solution.json"
    reroutes = Path(f"{solution}.reroutes.json")
    row = {field: case[field if field != "case_id" else "id"]
           for field in ("case_id", "difficulty", "period", "deadline_minutes")}
    row.update(method=method, mode="explicit_edges", status="error", complete=False)
    started = time.perf_counter()
    try:
        try:
            process = subprocess.run(
                [sys.executable, str(ROOT / "solve.py"), str(case_path), "--method", method,
                 "--seed", str(seed), "--output", str(solution)],
                cwd=ROOT, capture_output=True, text=True, timeout=60, check=False,
            )
        finally:
            row["runtime_ms"] = round((time.perf_counter() - started) * 1000, 3)

        status = json.loads(process.stdout) if process.stdout else {}
        if process.returncode or status.get("status") != "ok":
            row["status"] = "incomplete" if status.get("status") == "incomplete" else "error"
            diagnostics = status.get("candidates", [])
            deficits = [candidate["unmet_target"] for candidate in diagnostics
                        if "unmet_target" in candidate]
            if deficits:
                row["unmet_target"] = min(deficits)
            row["error"] = (json.dumps(diagnostics) if diagnostics
                            else process.stderr.strip() or f"Solver exit code {process.returncode}")
            return row

        plan = read_json(solution)
        if any(not isinstance(stop.get("edge_ids"), list)
               for route in plan["routes"] for stop in route["stops"]):
            raise ValueError("A stop in an explicit-edge solution is missing edge_ids")

        metrics = load_benchmark().evaluate(case, plan)
        log = read_json(reroutes)
        for field in ("complete", "unmet_target", "distance_km", "makespan_minutes"):
            if status.get(field) != metrics[field]:
                raise ValueError(f"Solver and evaluator disagree on {field}")
            row[field] = metrics[field]
        if status["reroute_count"] != len(log["reroutes"]):
            raise ValueError("Solver and reroute log disagree on the reroute count")
        row.update(status="ok" if metrics["complete"] else "incomplete",
                   chosen=status["chosen"], reroute_count=len(log["reroutes"]))

        if keep:
            folder = output / "examples"
            for field, path, value in (
                ("solution_path", solution, plan), ("reroute_path", reroutes, log),
                ("metrics_path", workspace / f"{key}.metrics.json", metrics),
            ):
                target = folder / path.name
                write_json(target, value)
                row[field] = target.relative_to(output).as_posix()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        row.update(status="error", complete=False, error=str(error))
    finally:
        solution.unlink(missing_ok=True)
        reroutes.unlink(missing_ok=True)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "benchmark_results")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--case", action="append", help="Case IDs to run. Default: full manifest.")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")

    manifest = read_json(MANIFEST)
    selected = set(args.case or ())
    entries = [item for item in manifest["cases"] if not selected or item["id"] in selected]
    unknown = selected - {item["id"] for item in entries}
    if unknown:
        parser.error(f"Unknown cases: {', '.join(sorted(unknown))}")
    for item in entries:
        if digest(BENCHMARK / item["file"]) != item["sha256"]:
            parser.error(f"Checksum mismatch: {item['file']}")

    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "examples").mkdir(exist_ok=True)
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False,
    )
    write_json(args.output / "run.json", {
        "source_commit": revision.stdout.strip() or None,
        "solver_source_sha256": {name: digest(ROOT / name) for name in (
            "allocation.py", "routing.py", "optimization/optimization.py", "simulation.py",
            "solve.py", "benchmark_loader.py", "statuses.py",
        )},
        "evaluator_sha256": digest(BENCHMARK / "benchmark.py"),
        "manifest_sha256": digest(MANIFEST),
        "python": sys.version.split()[0], "cases": len(entries),
        "seed": args.seed, "jobs": args.jobs,
        "tabu_budget": 2000, "selection": ["distance_km", "makespan_minutes"],
    })
    with TemporaryDirectory(prefix="scooter-benchmark-") as scratch:
        with ThreadPoolExecutor(max_workers=args.jobs) as executor:
            rows_by_case = executor.map(
                lambda entry: list(run_case(entry, args.output, Path(scratch),
                                            entry["id"] in DEFAULT_EXAMPLES, args.seed)),
                entries,
            )
            with (args.output / "runs.csv").open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
                writer.writeheader()
                for index, rows in enumerate(rows_by_case, 1):
                    writer.writerows(rows)
                    if index % 100 == 0 or index == len(entries):
                        print(f"{index}/{len(entries)} cases evaluated", flush=True)


if __name__ == "__main__":
    main()
