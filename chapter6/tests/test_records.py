import gzip
import tempfile
import unittest
from pathlib import Path


class ReferenceFiles(unittest.TestCase):
    def test_gzip_and_plain_records_match_but_changed_ranks_fail(self):
        try:
            from src.records import compare_csv
        except ImportError:
            self.fail('CSV comparison is missing')
        with tempfile.TemporaryDirectory() as tmp:
            plain = Path(tmp) / 'scores.csv'
            zipped = plain.with_suffix('.csv.gz')
            with gzip.open(zipped, 'wt', newline='') as f:
                f.write('id,rank\r\na,2\r\n')
            plain.write_text('id,rank\na,2\n', encoding='utf-8')
            self.assertEqual(compare_csv(plain, zipped), 1)
            plain.write_text('id,rank\na,1\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                compare_csv(plain, zipped)
