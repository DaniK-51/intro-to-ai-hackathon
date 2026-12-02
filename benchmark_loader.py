"""Shared in-process loader for the official benchmarks_v2 evaluator."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load_benchmark():
    """Return the benchmark module (evaluate, validate_case, RoadGraph)."""
    spec = importlib.util.spec_from_file_location(
        "official_benchmark", ROOT / "benchmarks_v2" / "benchmark.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
