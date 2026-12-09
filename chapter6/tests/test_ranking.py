import itertools
import unittest
import json

import networkx as nx

from src.evaluation import collect, corrected_collective, evaluate, freeze_case, restore, ranks, spec_norm
from src.historical import get_trial_set, normalize_scores, score_candidates_supersink, evaluate_soft_rerank_trials


def cut_by_enumeration(graph, source, anchors):
    other = [v for v in graph if v != source and v not in anchors]
    return min(sum(d['capacity'] for u, v, d in graph.edges(data=True)
                   if (u in side) != (v in side))
               for k in range(len(other) + 1) for subset in itertools.combinations(other, k)
               for side in [set(subset) | {source}])


def labeled_graph():
    g = nx.Graph()
    g.add_nodes_from([10, 31, 7, 80])
    g.add_weighted_edges_from([(31, 80, 3), (10, 7, 2), (10, 31, 1), (80, 7, 4)], weight='capacity')
    return g


class RankingTests(unittest.TestCase):
    def test_corrected_collective_and_identity_against_independent_enumeration(self):
        graph = labeled_graph()
        M = 1 + sum(d['capacity'] for _, _, d in graph.edges(data=True))
        for anchors in ([10, 80], [31, 80, 7], [10]):
            actual = corrected_collective(graph, list(graph), anchors, M)
            historical = score_candidates_supersink(graph, list(graph), anchors)
            for v in graph:
                effective = set(anchors) - {v}
                if effective:
                    expected = cut_by_enumeration(graph, v, effective)
                    self.assertEqual(expected, actual[v])
                    self.assertEqual(historical[v], expected + M * (v in anchors))
                else:
                    self.assertEqual(0, actual[v])
        self.assertEqual(dict.fromkeys(graph, 0.0), corrected_collective(graph, list(graph), [], M))

    def test_boundary_and_constant_normalization(self):
        g = labeled_graph()
        for infected in [[10], [10, 80]]:
            trial = freeze_case('BA', 123, g, 10, infected, 2)
            for anchors in [[], [10]]:
                trial['anchors'] = anchors
                c = evaluate(trial, 'super_sink', .1)['C']
                self.assertTrue(c['fallback'])
                self.assertFalse(c['raw_prior'])
                self.assertEqual(c['baseline'], c['final'])
                self.assertEqual(c['base_ranks'], c['ranks'])
        self.assertEqual(spec_norm({17: .3, 44: .3}), {17: 0, 44: 0})
        self.assertEqual(normalize_scores({17: .3, 44: .3}), {17: 0, 44: 0})

    def test_labels_order_and_replay_from_serialization(self):
        g = labeled_graph()
        self.assertEqual(ranks(dict.fromkeys(g, 1)), {10: 1, 31: 2, 7: 3, 80: 4})
        f = freeze_case('BA', 1, g, 31, [31, 80, 7], 2)
        copied = json.loads(json.dumps(f))
        h = restore(copied)
        self.assertEqual(list(g), list(h))
        self.assertEqual([list(g[v]) for v in g], [list(h[v]) for v in h])
        self.assertEqual(evaluate(f, 'super_sink', .1), evaluate(copied, 'super_sink', .1))

    def test_pairwise_and_beta_zero_invariants(self):
        g = labeled_graph()
        f = freeze_case('ER', 4, g, 7, [7, 80, 10], 2)
        arms = evaluate(f, 'pairwise', .25)
        self.assertEqual(arms['H'], arms['A'])
        self.assertEqual(arms['N'], arms['AN'])
        zero = evaluate(f, 'pairwise', 0)
        for arm in ('H', 'A', 'N', 'AN', 'I'):
            self.assertEqual(zero[arm]['ranks'], zero['H']['base_ranks'])
        self.assertEqual(set(arms['N']['baseline']), set(g))
        self.assertEqual(set(arms['N']['raw_prior']), set(f['pool']))
        for v in set(g) - set(f['pool']):
            self.assertEqual(arms['N']['final'][v], arms['N']['baseline'][v])

    def test_instrumented_generation_and_historical_pipeline(self):
        for family, mode, beta, start in [('BA', 'super_sink', .1, 10000), ('ER', 'pairwise', .25, 11000), ('WS', 'super_sink', .5, 12000)]:
            raw, end = get_trial_set(family, target_trials=3, start_seed=start)
            observed, attempts, cursor = collect(family, start, 3, 4000, 20)
            self.assertEqual(cursor, end)
            self.assertEqual(len(attempts), end - start)
            self.assertEqual([a['seed'] for a in attempts if a['accepted']], [t[0] for t in raw])
            expected = evaluate_soft_rerank_trials(raw, score_type=mode, beta=beta)
            for i, case in enumerate(observed):
                seed, graph, source, infected = raw[i]
                self.assertEqual((case['seed'], case['source'], case['infected']), (seed, source, list(infected)))
                self.assertEqual(case['nodes'], list(graph))
                h = evaluate(case, mode, beta)['H']
                self.assertEqual(h['ranks'][source], expected.iloc[i].final_rank)
                self.assertEqual(h['base_ranks'][source], expected.iloc[i].base_rank)


if __name__ == '__main__':
    unittest.main()
