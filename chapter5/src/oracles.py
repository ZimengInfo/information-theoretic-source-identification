"""Definition 12 on ordinary directed graphs with disjoint terminal sets."""
from itertools import combinations
from numbers import Integral
import networkx as nx
from scipy.optimize import linprog


def subsets(nodes):
    nodes = tuple(sorted(nodes))
    for k in range(len(nodes) + 1):
        yield from map(frozenset, combinations(nodes, k))


def _problem(g, receivers):
    if not g.is_directed() or g.is_multigraph():
        raise ValueError('expected ordinary directed graph')
    v, a = frozenset(g), frozenset(receivers)
    if not a or not a <= v:
        raise ValueError('nonempty receivers must be graph nodes')
    edges = []
    for u, w, data in g.edges(data=True):
        c = data.get('capacity')
        if isinstance(c, bool) or not isinstance(c, Integral) or c < 1:
            raise ValueError('expected a positive integer edge capacity')
        edges.append((u, w, int(c)))
    def source(s):
        s = frozenset(s)
        if not s <= v - a:
            raise ValueError('sources must lie in V minus A')
        return s
    return v, a, edges, source


def make_uc(g, receivers):
    """Each call solves a fresh exact directed flow; no value/residual cache."""
    v, a, edges, source = _problem(g, receivers)
    m = 1 + sum(c for _, _, c in edges)
    s0, t0 = object(), object()
    base = nx.DiGraph()
    base.add_nodes_from([*v, s0, t0]); base.add_weighted_edges_from(edges, weight='capacity')
    base.add_weighted_edges_from(((w, t0, m) for w in a), weight='capacity')
    def value(s):
        s = source(s)
        if not s:
            return 0
        h = base.copy()
        h.add_weighted_edges_from(((s0, u, m) for u in s), weight='capacity')
        return nx.maximum_flow_value(h, s0, t0, flow_func=nx.algorithms.flow.edmonds_karp)
    return value


def _out(edges, b):
    return sum(c for u, w, c in edges if u in b and w not in b)


def make_uc_cuts(g, receivers):
    """Independent definition: minimize outgoing cut over S <= B <= V-A."""
    v, a, edges, source = _problem(g, receivers)
    cuts = [(b, _out(edges,b)) for b in subsets(v-a)]
    def value(s):
        s = source(s)
        return min(c for b,c in cuts if s <= b)
    return value


def make_ss(g, receivers):
    """Source cooperation only: separate S from at least one receiver."""
    v, a, edges, source = _problem(g, receivers)
    cuts = [(b, _out(edges,b)) for b in subsets(v) if not a <= b]
    def value(s):
        s = source(s)
        return min(c for b,c in cuts if s <= b)
    return value


def make_ms(g, receivers):
    """Small-instance LP. Every separating cut enters, including zero cuts."""
    v, a, edges, source = _problem(g, receivers)
    cuts = [(b, _out(edges,b)) for b in subsets(v) if not a <= b]
    def value(s):
        cols = sorted(source(s))
        if not cols:
            return 0.0
        result = linprog([-1]*len(cols), A_ub=[[int(u in b) for u in cols] for b,_ in cuts],
                         b_ub=[c for _,c in cuts], bounds=(0,None), method='highs',
                         options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
        if not result.success:
            raise RuntimeError(f'cut LP failed: {result.message}')
        return -float(result.fun) if result.fun != 0 else 0.0
    return value
