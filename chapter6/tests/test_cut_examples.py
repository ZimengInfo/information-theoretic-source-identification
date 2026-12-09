import json
import unittest
from pathlib import Path


class CutExamples(unittest.TestCase):
    def test_exhaustive_and_seeded_cut_examples(self):
        from src.cut_examples import examples
        path = Path(__file__).resolve().parents[1]/'data/references/cut_examples.json'
        self.assertEqual(examples(), json.loads(path.read_bytes()))
