import unittest
from pathlib import Path
import json
try:
    from src import study
except ImportError:
    study = None


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(study,'benchmark driver missing')
        self.cfg=json.loads((Path(__file__).resolve().parents[1]/'config.json').read_text())

    def test_frozen_grid_and_exact_butterfly_mapping(self):
        spec=list(study.graph_specs(self.cfg))
        self.assertEqual(len(spec),30); self.assertEqual(len(set(spec)),30)
        for fam,n,seed in spec:
            g,a=study.generated(self.cfg,fam,n,seed)
            self.assertEqual(set(g),set(range(n))); self.assertEqual(a,{n-2,n-1})
            self.assertTrue(all(u<v and d['capacity']==1 for u,v,d in g.edges(data=True)))
        g,a=study.analytical('butterfly')
        self.assertEqual(a,{5,6}); self.assertEqual(set(g.edges),{(1,3),(1,5),(2,3),(2,6),(3,4),(4,5),(4,6)})

    def test_analytical_reference_and_zero_optimum(self):
        g,a=study.analytical('orientation'); c=set(g)-a
        rows=study.analytical_records('orientation',g,a,self.cfg)
        self.assertTrue(all(row['ms']==row['expected_ms']==0 for row in rows))
        ref={s:0 for s in study.subsets(c)}
        pair=study.paired(g,a,2,100,ref)
        self.assertIsNone(pair['ratio']); self.assertEqual(pair['sequence'],[min(c),sorted(c)[1]])
        self.assertEqual(pair['greedy_value'],pair['lazy_value'])
