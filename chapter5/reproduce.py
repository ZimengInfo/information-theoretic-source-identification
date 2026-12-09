"""Reproduce the Chapter 5 benchmark, its three tables and Figure 5.1."""
import argparse
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from src.study import ROOT, check, run
from src.reporting import tables
from plot_figure import draw

SCIENCE_FILES = ('inputs/graphs.json','results/analytical.json','results/domain_checks.json',
                 'results/subset_oracles.json','results/backward.json','results/greedy_pairs.json')


def fingerprint(out):
    h=hashlib.sha256()
    for file in SCIENCE_FILES:
        obj=json.loads((out/file).read_text(encoding='utf8'))
        if file.endswith('/greedy_pairs.json'):
            obj=[{k:v for k,v in x.items() if k not in ('greedy_ns','lazy_ns')} for x in obj]
        h.update(file.encode()+b'\x00'+json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\x00')
    return h.hexdigest()


def main():
    if not __debug__: raise SystemExit('Run without -O: the scientific checks use assertions.')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', type=Path, help='new directory (default: runs/run-*)')
    args = ap.parse_args()
    tests = unittest.defaultTestLoader.discover(str(ROOT/'tests'))
    result = unittest.TextTestRunner(verbosity=1).run(tests)
    check(result.wasSuccessful() and result.testsRun, 'regression tests failed')
    if args.output is None:
        (ROOT/'runs').mkdir(exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix='run-', dir=ROOT/'runs'))
    else:
        out=args.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    run(out, json.loads((ROOT/'config.json').read_bytes()))
    check(fingerprint(out)==fingerprint(ROOT), 'Non-timing records differ from the archived benchmark')
    tables(out/'results',out/'tables_new_timings')
    tables(ROOT/'results',out/'thesis_tables')
    for name in ('backward_elimination','forward_greedy','greedy_scaling'):
        file=name+'.csv'
        check((out/'thesis_tables'/file).read_text()==(ROOT/'results/tables'/file).read_text(), f'Thesis table differs: {file}')
    draw(ROOT/'results/greedy_pairs.json',out/'validated_greedy_scalability.pdf')
    print(f'All deterministic graph and algorithm records match. New times: {out}/tables_new_timings. Thesis tables and Figure 5.1: {out}')


if __name__=='__main__': main()
