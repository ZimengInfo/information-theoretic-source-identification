import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
try:
    from src import reporting
    import reproduce
except ImportError:
    reporting = reproduce = None


class ReproductionTests(unittest.TestCase):
    def test_fingerprint_ignores_time_but_not_selection(self):
        self.assertIsNotNone(reproduce, 'reproduction entry missing')
        with TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'results').mkdir(); (p/'inputs').mkdir()
            for file in reproduce.SCIENCE_FILES:
                (p/file).write_text('[]')
            path=p/'results/greedy_pairs.json'
            row={'sequence':[2,0],'greedy_ns':10,'lazy_ns':5}
            path.write_text(json.dumps([row])); a=reproduce.fingerprint(p)
            row['lazy_ns']=100; path.write_text(json.dumps([row])); self.assertEqual(a,reproduce.fingerprint(p))
            row['sequence'].reverse(); path.write_text(json.dumps([row])); self.assertNotEqual(a,reproduce.fingerprint(p))

    def test_aggregate_reduction_uses_total_calls(self):
        self.assertIsNotNone(reporting,'reporting missing')
        self.assertAlmostEqual(reporting.reduction([{'greedy_calls':10,'lazy_calls':5},{'greedy_calls':30,'lazy_calls':30}]),12.5)
