"""Compare CSV records including field order, row order and missing values."""
import csv
import gzip
from itertools import zip_longest


def open_csv(path):
    return (gzip.open(path, 'rt', encoding='utf-8', newline='') if path.suffix == '.gz'
            else path.open(encoding='utf-8', newline=''))


def compare_csv(actual, expected):
    with open_csv(actual) as a, open_csv(expected) as b:
        count = 0
        for n, (left, right) in enumerate(zip_longest(csv.reader(a), csv.reader(b)), 1):
            if left != right:
                raise ValueError(f'{actual.name}, row {n}: {left} != {right}')
            count = n
        if not count:
            raise ValueError(f'Empty reference: {expected}')
        return count - 1
