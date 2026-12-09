import unittest
from itertools import combinations
import networkx as nx
try:
    from src import oracles as o
except ImportError:
    o = None


def graph(edges, nodes=()):
    g = nx.DiGraph()
    g.add_nodes_from(nodes)
    g.add_weighted_edges_from(edges, weight='capacity')
    return g


class CapacityTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(o, 'corrected capacity module not implemented')

    def test_split_receivers_distinguish_all_three_models(self):
        g = graph([(0, 2, 1), (1, 3, 1)])
        for f, value in [(o.make_uc, 2), (o.make_uc_cuts, 2), (o.make_ss, 1), (o.make_ms, 0)]:
            self.assertEqual(f(g, {2, 3})({0, 1}), value)

    def test_butterfly_all_source_sets_and_marginals(self):
        g = graph([(u,v,1) for u,v in [(1,3),(1,5),(2,3),(2,6),(3,4),(4,5),(4,6)]])
        f = o.make_ms(g,{5,6})
        for i in range(5):
            for vs in combinations(range(1,5),i):
                s = set(vs)
                self.assertAlmostEqual(f(s), 2 if {1,2} <= s else int(bool(s)))
        self.assertEqual((f({2,3})-f({3}), f({1,2,3})-f({1,3})), (0,1))

    def test_orientation_disconnection_cycles_and_weights(self):
        g = graph([(0,1,5),(1,2,2),(0,2,1),(2,1,1)], range(4))
        for f in (o.make_uc, o.make_uc_cuts, o.make_ms, o.make_ss):
            self.assertEqual(f(g,{2})({0}),3)
            self.assertEqual(f(g,{0})({2}),0)
            self.assertEqual(f(g,{3})({0}),0)
            self.assertEqual(f(g,{2})(set()),0)

    def test_domain_and_weight_validation(self):
        g = graph([(1,2,1)])
        for f in (o.make_uc, o.make_uc_cuts, o.make_ms, o.make_ss):
            for a in [set(), {3}]:
                with self.assertRaises(ValueError): f(g,a)
            for s in [{2},{3}]:
                with self.assertRaises(ValueError): f(g,{2})(s)
            for c in [0,-1,0.5,True,None]:
                with self.assertRaises(ValueError): f(graph([(1,2,c)]),{2})
            with self.assertRaises(ValueError): f(nx.Graph(g),{2})
            with self.assertRaises(ValueError): f(nx.MultiDiGraph(g),{2})
