"""Regenerate Chapter 6 trials, rankings, summary tables and Figure 6.2."""
import argparse
import csv
import filecmp
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import tempfile
import unittest

from src import evaluation as e
from src.records import compare_csv
from src.summaries import verify_frozen, verify_results, report
from src.tables import thesis_tables
from plot_figure import draw

ROOT = Path(__file__).resolve().parent


def run(out, workers):
    trials, results, tables = out/'trials', out/'results', out/'tables'
    results.mkdir(); tables.mkdir()
    e.freeze(trials)
    for filename in ('attempt_ledger.csv', 'family_cursors.csv'):
        compare_csv(trials/filename, ROOT/'data/trials'/filename)
    if not filecmp.cmp(trials/'frozen_trials.jsonl', ROOT/'data/trials/frozen_trials.jsonl', shallow=False):
        raise ValueError('Regenerated trial inputs (including vertex and adjacency order) differ')
    cases, totals, attempts = verify_frozen(trials)
    e.pilot(list(cases.values()))
    with (results/'trial_metrics.csv').open('w', encoding='utf-8', newline='') as mf, (results/'candidate_scores.csv').open('w', encoding='utf-8', newline='') as cf:
        mw = csv.DictWriter(mf, e.METRIC_FIELDS); cw = csv.DictWriter(cf, e.CANDIDATE_FIELDS)
        mw.writeheader(); cw.writeheader()
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for i, (metrics, candidates) in enumerate(pool.map(e.rows_for_case, cases.values(), chunksize=5), 1):
                mw.writerows(metrics); cw.writerows(candidates)
                if i % 200 == 0: print(f'Scored {i}/{len(cases)} trials', flush=True)
    for filename in ('trial_metrics.csv','candidate_scores.csv'):
        compare_csv(results/filename, ROOT/'results'/(filename+'.gz'))
    metrics, candidates = verify_results(results, cases)
    report(metrics, totals, tables)
    thesis_tables(tables, metrics)
    reference = ROOT/'results/tables'
    if {p.name for p in tables.glob('*.csv')} != {p.name for p in reference.glob('*.csv')}:
        raise ValueError('Unexpected or missing summary table')
    for p in sorted(reference.glob('*.csv')): compare_csv(tables/p.name, p)
    draw(tables/'arm_summary.csv', out/'anchor_prior_rank_gain.pdf')
    print(f'Matched {attempts} attempted seeds, {len(cases)} frozen cases, {len(metrics)} trial–method records and {candidates} candidate scores. Tables and Figure 6.2: {out}', flush=True)


def main():
    if not __debug__: raise SystemExit('Run without -O: the scientific checks use assertions.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=4, help='independent trial-scoring processes')
    parser.add_argument('--output', type=Path, help='new output directory (default: runs/run-*)')
    args = parser.parse_args()
    if args.workers < 1: parser.error('workers must be positive')
    tests = unittest.defaultTestLoader.discover(str(ROOT/'tests'))
    outcome = unittest.TextTestRunner(verbosity=1).run(tests)
    if not outcome.wasSuccessful() or not outcome.testsRun: raise SystemExit(1)
    if args.output is None:
        (ROOT/'runs').mkdir(exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix='run-', dir=ROOT/'runs'))
    else:
        out = args.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    run(out, args.workers)


if __name__ == '__main__': main()
