"""Revised Algorithms 1–3. Oracles accept source sets; they do not count here."""
import heapq
import math


def _ordered(domain, k=None):
    c = sorted(set(domain))
    if not c:
        raise ValueError('nonempty admissible domain required')
    if k is not None and (type(k) is not int or not 1 <= k <= len(c)):
        raise ValueError('budget must be an integer in [1, |C|]')
    return c


def backward(domain, r, oracle):
    c = _ordered(domain)
    if not (math.isfinite(r) and r > 0):
        raise ValueError('expected finite positive rate')
    s = frozenset(c)
    if oracle(s) < r:
        return None
    for u in c:
        reduced = s - {u}
        if oracle(reduced) >= r:
            s = reduced
    return s


def forward(domain, k, oracle):
    c = _ordered(domain, k)
    s, order, value = frozenset(), [], 0
    for _ in range(k):
        # Max is stable: ascending traversal resolves equal capacities.
        value, u = max(((oracle(s | {w}), w) for w in c if w not in s), key=lambda p:p[0])
        s |= {u}; order.append(u)
    return tuple(order), value


def lazy(domain, k, oracle):
    """Exact on a normalized monotone submodular objective; not for general MS."""
    c = _ordered(domain,k)
    queue = [(-oracle(frozenset({u})), u, 0) for u in c]
    heapq.heapify(queue)
    s, order, value = frozenset(), [], 0
    while len(s) < k:
        negative_gain, u, stamp = heapq.heappop(queue)
        if stamp == len(s):
            value -= negative_gain
            order.append(u); s |= {u}
        else:
            gain = oracle(s | {u}) - value
            heapq.heappush(queue, (-gain, u, len(s)))
    return tuple(order), value
