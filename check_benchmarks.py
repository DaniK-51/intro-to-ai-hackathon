"""Check allocation on all cases in the shared manifest, using its router."""
import argparse
import csv
import json
from pathlib import Path

from allocation import build_greedy, to_stops
from allocation_test_support import ROOT, ReferenceRouter, check_invariants, evaluate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('allocation_results.csv'))
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    rows = []
    for entry in manifest['cases']:
        case = json.loads((ROOT / entry['file']).read_text(encoding='utf-8'))
        router = ReferenceRouter(case)
        row = dict(case=entry['id'], difficulty=entry['difficulty'], complete=False,
                   transfers='', distance_km='', makespan_minutes='', error='')
        try:
            plan = build_greedy(case, router)
            check_invariants(case, plan)
            row['transfers'] = sum(map(len, plan.values()))
            result = evaluate(case, to_stops(plan))
            row.update(complete=result['complete'], distance_km=f"{result['distance_km']:.2f}",
                       makespan_minutes=f"{result['makespan_minutes']:.2f}")
        except (ValueError, AssertionError) as exc:
            row['error'] = str(exc) or 'invariant failed'
        finally:
            router.close()
        rows.append(row)
    with args.output.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Complete: {sum(r['complete'] for r in rows)}/{len(rows)}")
    for row in rows:
        if not row['complete']:
            print(row['case'], row['error'] or 'incomplete')
    return 0 if all(r['complete'] for r in rows) else 1


if __name__ == '__main__':
    raise SystemExit(main())
