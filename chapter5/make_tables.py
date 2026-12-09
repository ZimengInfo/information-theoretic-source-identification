"""Rebuild Chapter 5 tables using the archived timings."""
from pathlib import Path
import tempfile
from src.reporting import tables

ROOT = Path(__file__).resolve().parent

if __name__ == '__main__':
    (ROOT/'runs').mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='tables-', dir=ROOT/'runs'))
    tables(ROOT/'results', out)
    print(f'Chapter 5 tables: {out}')
