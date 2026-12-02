"""Summarize paired explicit-edge benchmark runs by difficulty and overall."""

import argparse
from collections import defaultdict
import csv
from pathlib import Path
from statistics import mean

METHODS = ("greedy", "tabu")
GROUPS = ("easy", "medium", "hard", "edge")
EPSILON = 1e-8


def compare(rows):
    results = {method: [row for row in rows if row["method"] == method] for method in METHODS}
    complete = {
        method: {row["case_id"]: row for row in entries
                 if row["status"] == "ok" and row["complete"] == "True"}
        for method, entries in results.items()
    }
    paired = sorted(complete["greedy"].keys() & complete["tabu"].keys())
    metrics = {}
    for method in METHODS:
        entries = results[method]
        metrics[method] = {
            "complete": len(complete[method]), "errors": sum(row["status"] == "error" for row in entries),
            "incomplete": sum(row["status"] == "incomplete" for row in entries),
            "distance_km": mean(float(complete[method][key]["distance_km"]) for key in paired) if paired else None,
            "makespan_minutes": mean(float(complete[method][key]["makespan_minutes"]) for key in paired) if paired else None,
        }
    differences = [float(complete["tabu"][key]["distance_km"]) -
                   float(complete["greedy"][key]["distance_km"]) for key in paired]
    return {
        "cases": len(results["greedy"]), "paired": len(paired), **metrics,
        "shorter": sum(delta < -EPSILON for delta in differences),
        "equal": sum(abs(delta) <= EPSILON for delta in differences),
        "longer": sum(delta > EPSILON for delta in differences),
        "tabu_wins": sum(complete["tabu"][key]["chosen"].startswith("tabu#") for key in paired),
    }


def metric(value):
    return f"{value:.2f}" if value is not None else "—"


def render(groups):
    lines = [
        "# Benchmark results",
        "",
        "Both CLI modes used the same A*, event simulation, v2 evaluator, and deadlines. "
        "Every driven leg was submitted as explicit `edge_ids`.",
        "",
        "| Group | Cases | Complete (Greedy / Tabu) | Paired complete | Mean km (Greedy / Tabu) | Mean makespan, min (Greedy / Tabu) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, result in groups.items():
        greedy, tabu = result["greedy"], result["tabu"]
        lines.append(
            f"| {name.title()} | {result['cases']:,} | {greedy['complete']:,} / {tabu['complete']:,} "
            f"| {result['paired']:,} | {metric(greedy['distance_km'])} / {metric(tabu['distance_km'])} "
            f"| {metric(greedy['makespan_minutes'])} / {metric(tabu['makespan_minutes'])} |"
        )
    all_cases = groups["all"]
    greedy, tabu = all_cases["greedy"], all_cases["tabu"]
    lines += [
        "",
        f"- Greedy: {greedy['errors']} errors and {greedy['incomplete']} incomplete runs. "
        f"Greedy + Tabu Search: {tabu['errors']} errors and {tabu['incomplete']} incomplete runs.",
        f"- On paired complete cases, Tabu mode drove fewer kilometres in {all_cases['shorter']:,}, "
        f"equal kilometres in {all_cases['equal']:,}, and more kilometres in {all_cases['longer']:,} "
        f"(tolerance {EPSILON:g} km). It selected a Tabu candidate in {all_cases['tabu_wins']:,} cases.",
        "- Means use only cases completed by both methods. Makespan is the last van's finish time. "
        "Tabu mode always considers the original Greedy plan and selects by distance, then makespan.",
        "- See [per-run CSV](runs.csv), [run settings and source hashes](run.json), and "
        "[selected solutions and route sheets](examples/). Runtime in the CSV is CLI wall-clock time "
        "under concurrent execution.",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=Path("benchmark_results"))
    args = parser.parse_args()
    with (args.directory / "runs.csv").open(newline="", encoding="utf-8") as file:
        by_case = defaultdict(dict)
        for row in csv.DictReader(file):
            case = by_case[row["case_id"]]
            if row["method"] not in METHODS or row["method"] in case:
                parser.error(f"Invalid or duplicate method for {row['case_id']}")
            case[row["method"]] = row
    if not by_case or any(set(case) != set(METHODS) for case in by_case.values()):
        parser.error("Expected one row per method for every case")

    rows = [row for case in by_case.values() for row in case.values()]
    groups = {"all": compare(rows)}
    for group in GROUPS:
        group_rows = [row for row in rows if row["difficulty"] == group]
        if group_rows:
            groups[group] = compare(group_rows)
    (args.directory / "README.md").write_text(render(groups), encoding="utf-8")


if __name__ == "__main__":
    main()
