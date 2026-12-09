"""Rebuild Chapter 6 tables from saved scores without simulating cascades."""
import tempfile
from pathlib import Path
from src.records import compare_csv
from src.summaries import verify_frozen, verify_results, report
from src.tables import thesis_tables

ROOT = Path(__file__).resolve().parent

if __name__ == '__main__':
    if not __debug__: raise SystemExit('Run without -O to check the input records.')
    (ROOT/'runs').mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='tables-', dir=ROOT/'runs'))
    cases, totals, _ = verify_frozen(ROOT/'data/trials')
    metrics, count = verify_results(ROOT/'results', cases)
    report(metrics, totals, out)
    thesis_tables(out, metrics)
    for p in (ROOT/'results/tables').glob('*.csv'): compare_csv(out/p.name, p)
    print(f'Reconstructed {len(metrics)} trial–method metrics from {count} candidate rows. Tables: {out}')
