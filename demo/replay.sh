#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
output=${1:-/tmp/scooter-closure-demo}
mkdir -p "$output"
case_path=benchmarks_v2/cases/edge_closure_detour.json

python3 solve.py "$case_path" --method greedy --seed 42 --verbose \
    --output "$output/solution.json" > "$output/console.txt"
cat "$output/console.txt"
python3 benchmarks_v2/benchmark.py evaluate "$case_path" "$output/solution.json" \
    --output "$output/metrics.json" > /dev/null

python3 - "$output" <<'PY'
import json
from pathlib import Path
import sys

folder = Path(sys.argv[1])
metrics = json.loads((folder / "metrics.json").read_text())
events = json.loads((folder / "solution.json.reroutes.json").read_text())["reroutes"]
if (metrics["complete"], metrics["unmet_target"], metrics["makespan_minutes"],
        metrics["distance_km"]) != (True, 0, 8.0, 4.9):
    raise SystemExit("Unexpected control-case metrics")
if events != [{
    "at_minute": 2.0, "truck_id": "v0", "node_id": "X", "station_id": "d",
    "closed_edge_ids": ["X_D"], "old_edge_ids": ["X_D"],
    "new_edge_ids": ["X_C", "C_D"],
}]:
    raise SystemExit("Unexpected control-case detour")
van = next(route for route in metrics["routes"] if route["truck_id"] == "v0")
if van["edge_ids"] != ["A_X", "X_C", "C_D"]:
    raise SystemExit("The emitted path is missing the driven prefix or detour")

print("Official evaluator: complete, zero deficit, 8.0 min, 4.9 km.")
print(f"Verified files: {folder.resolve()}")
PY
