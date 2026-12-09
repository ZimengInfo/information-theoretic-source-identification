import unittest
try:
    from src import algorithms as a
except ImportError:
    a = None


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(a, 'revised selection algorithms not implemented')

    def test_irredundant_is_not_minimum(self):
        # Coverage: 0 covers both elements; 1 and 2 cover one each.
        f = lambda s: 2 if 0 in s else len(s)
        self.assertEqual(a.backward([2,1,0],2,f), {1,2})
        seen=[]
        self.assertIsNone(a.backward([2,1,0],3,lambda s: seen.append(s) or f(s)))
        self.assertEqual(len(seen),1)

    def test_zero_gain_does_not_end_plain_greedy(self):
        # Node 0 wins the singleton tie. Nodes 1 and 2 only help jointly.
        self.assertEqual(a.forward([2,0,1],3,lambda s: int({1,2}<=s)), ((0,1,2),1))

    def test_ties_after_refresh_and_singleton_count(self):
        weights=[{1,2},{1,2},{2,3},{4}]
        f=lambda s: len(set().union(*(weights[i] for i in s)))
        for k in range(1,5):
            full=[]; lazy=[]
            x=a.forward(range(4),k,lambda s: full.append(s) or f(s))
            y=a.lazy(range(4),k,lambda s: lazy.append(s) or f(s))
            self.assertEqual(x,y)
            self.assertEqual(x[0],(0,2,3,1)[:k]); self.assertEqual(len(full),k*4-k*(k-1)//2)
            self.assertLessEqual(len(lazy),len(full))
            if k==1: self.assertEqual(len(lazy),4)

    def test_invalid_budget_or_rate(self):
        for k in [0,3,1.5,True]:
            for f in [a.forward,a.lazy]:
                with self.assertRaises(ValueError): f([0,1],k,len)
        for r in [0,-1,float('nan')]:
            with self.assertRaises(ValueError): a.backward([0,1],r,len)
