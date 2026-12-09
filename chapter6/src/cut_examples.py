"""Independent exhaustive and seeded examples for the Chapter 6 cut bounds."""
from __future__ import annotations
from itertools import combinations
import math
import random

Edge = tuple[str, str, int]

def all_subsets(nodes: list[str]):
    for mask in range(1 << len(nodes)):
        yield {v for i, v in enumerate(nodes) if mask & (1 << i)}

def cut_value(edges: list[Edge], B: set[str]) -> int:
    return sum(c for u, v, c in edges if (u in B) != (v in B))

def cut_min(nodes: list[str], edges: list[Edge], predicate):
    best, witness = math.inf, None
    for B in all_subsets(nodes):
        if predicate(B):
            value = cut_value(edges, B)
            if value < best:
                best, witness = value, sorted(B)
    return best, witness

def pairwise(nodes, edges, s, a):
    return cut_min(nodes, edges, lambda B: s in B and a not in B)[0]

def bottleneck(nodes, edges, s, A):
    return cut_min(nodes, edges, lambda B: s in B and not A <= B)[0]

def collective(nodes, edges, s, anchors):
    return cut_min(nodes, edges, lambda B: s in B and not (B & anchors))[0]

def examples():
    result = {}
    nodes = ['s1','u1','a','u2','s2','v2','b','v1']
    edges = [('s1','u1',1),('s1','v1',1),('u1','a',1),('v1','b',1),
             ('a','u2',3),('b','v2',3),('u2','s2',3),('v2','s2',3)]
    A = {'a','b'}
    result['figure_6_1'] = {}
    for s, expected in [('s1',2),('s2',4)]:
        row = {a: pairwise(nodes, edges, s, a) for a in sorted(A)}
        val, witness = cut_min(nodes, edges, lambda B: s in B and not A <= B)
        assert val == expected and val == min(row.values())
        result['figure_6_1'][s] = {'pairwise_values': row, 'IRBC': val, 'minimum_cut_source_side': witness}
    result['figure_6_1']['at_rate_2'] = 'Both candidates pass the Chapter 6 cut threshold.'
    result['figure_6_1']['at_rate_3'] = 's1 fails; s2 passes the Chapter 6 cut threshold.'

    base_nodes, base_edges = ['s','a'], [('s','a',1)]
    nodes_aug = base_nodes + ['t*']
    wrong_edges = base_edges + [('s','t*',2),('a','t*',2)]
    corrected_edges = base_edges + [('a','t*',2)]
    wrong = pairwise(nodes_aug, wrong_edges, 's', 't*')
    corrected = pairwise(nodes_aug, corrected_edges, 's', 't*')
    assert wrong == 3 and corrected == 1
    result['self_anchor_example'] = {'M':2, 'without_removal':wrong,'with_removal':corrected,
        'contradictory_cut_family_value': 'infinity'}

    empty_col = pairwise(nodes_aug, base_edges, 's', 't*')
    assert empty_col == 0
    result['empty_anchors'] = {'isolated_supersink_value':empty_col,
        'pairwise_empty_minimum': 'infinity', 'ordering_requires_nonempty_anchors':True}

    # Star: a numerical upper bound is not sufficient for multicast feasibility.
    star_n, star_e = ['s','a','b'], [('s','a',1),('s','b',100)]
    assert bottleneck(star_n, star_e,'s', {'a','b'}) == 1
    assert collective(star_n, star_e,'s', {'a','b'}) == 101
    result['collective_vs_multicast_star'] = {'pairwise_min':1,'collective':101,'rate_2_multicast_feasible':False}

    # Verify both the cut identity and candidate-independence for every unweighted
    # simple graph on 2--4 vertices and every recipient subset of size >= 2.
    graph_count, cases = 0, 0
    for n in range(2,5):
        ns = [str(i) for i in range(n)]
        pairs = list(combinations(ns, 2))
        for mask in range(1 << len(pairs)):
            es = [(u,v,1) for j,(u,v) in enumerate(pairs) if mask & (1<<j)]
            graph_count += 1
            for terminals in all_subsets(ns):
                if len(terminals) < 2:
                    continue
                terminal_cut, _ = cut_min(ns, es, lambda B: bool(B & terminals) and bool(terminals - B))
                vals = {s: bottleneck(ns, es, s, terminals) for s in terminals}
                assert set(vals.values()) == {terminal_cut}
                assert terminal_cut == min(pairwise(ns,es,u,v) for u,v in combinations(sorted(terminals),2))
                for s in terminals:
                    assert vals[s] == min(pairwise(ns,es,s,a) for a in terminals - {s})
                cases += 1
    result['all_graphs_2_to_4'] = {'graphs':graph_count,'graph_recipient_set_cases':cases,'passed':True}

    rng = random.Random(20261014)
    weighted_cases = 0
    for _ in range(200):
        n = rng.randint(3,8)
        ns = [str(i) for i in range(n)]
        es = [(u,v,rng.randint(0,9)) for u,v in combinations(ns,2) if rng.random()<0.5]
        terminals = set(rng.sample(ns, rng.randint(2,n)))
        vals = {s:bottleneck(ns,es,s,terminals) for s in terminals}
        assert len(set(vals.values()))==1
        for s in ns:
            eligible=[a for a in terminals if a!=s]
            anchors=set(rng.sample(eligible,rng.randint(1,len(eligible))))
            pws=[pairwise(ns,es,s,a) for a in anchors]
            col=collective(ns,es,s,anchors)
            assert bottleneck(ns,es,s,terminals) <= min(pws) <= max(pws) <= col
        weighted_cases+=1
    result['random_nonnegative_weighted_graphs']={'cases':weighted_cases,'passed':True}

    # Triangle with a single shared unit capacity on each undirected edge:
    # sum of the two sink-incut constraints implies 2R <= 3. Three
    # rate-1/2 multicast trees attain R=3/2; every pairwise min-cut is 2.
    tri_n, tri_e=['s','a','b'], [('s','a',1),('s','b',1),('a','b',1)]
    assert bottleneck(tri_n,tri_e,'s',{'a','b'}) == 2
    result['shared_capacity_triangle']={'pairwise_min_cut':2,
        'common_orientation_multicast_rate':1.5,
        'certificate':'Upper bound 2R<=3; routing 1/2 on each of the three spanning trees is feasible.'}
    return result
