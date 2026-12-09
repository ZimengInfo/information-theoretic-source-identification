import tempfile
import unittest
from pathlib import Path


class ArchivedTables(unittest.TestCase):
    def test_compressed_trial_metrics_can_be_read_directly(self):
        import csv
        import gzip
        from src.summaries import read_csv
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'metrics.csv'
            with gzip.open(str(path)+'.gz', 'wt', encoding='utf-8', newline='') as f:
                f.write('candidate,rank\n3,1\n')
            self.assertEqual(list(read_csv(path)), [{'candidate':'3','rank':'1'}])
