"""Historical graph generation, diffusion and source ranking."""

import math
import random

import networkx as nx
import pandas as pd

def build_graph(kind: str, n: int, seed: int) -> nx.Graph:
    if kind == "BA":
        G = nx.barabasi_albert_graph(n=n, m=2, seed=seed)
    elif kind == "ER":
        G = nx.erdos_renyi_graph(n=n, p=0.05, seed=seed)
        if not nx.is_connected(G):
            cc = max(nx.connected_components(G), key=len)
            G = G.subgraph(cc).copy()
    elif kind == "WS":
        G = nx.watts_strogatz_graph(n=n, k=4, p=0.15, seed=seed)
        if not nx.is_connected(G):
            cc = max(nx.connected_components(G), key=len)
            G = G.subgraph(cc).copy()
    else:
        raise ValueError(f"Unknown graph kind: {kind}")

    for u, v in G.edges():
        G[u][v]["capacity"] = 1.0
    return G

def simulate_ic_diffusion(
    G: nx.Graph,
    source,
    p: float = 0.2,
    max_steps: int = 8,
    rng: random.Random | None = None,
):
    if rng is None:
        rng = random.Random(0)

    infected = {source}
    frontier = {source}
    snapshots = [set(infected)]

    for _ in range(max_steps):
        new_frontier = set()
        for u in frontier:
            for v in G.neighbors(u):
                if v in infected:
                    continue
                if rng.random() < p:
                    infected.add(v)
                    new_frontier.add(v)
        if not new_frontier:
            break
        frontier = new_frontier
        snapshots.append(set(infected))

    return snapshots, infected

def simple_base_scorer(G: nx.Graph, infected):
    scores = {}
    for u in G.nodes():
        infected_nbrs = sum(1 for v in G.neighbors(u) if v in infected)
        deg = max(1, G.degree[u])
        ratio = infected_nbrs / deg
        is_infected = 1.0 if u in infected else 0.0
        scores[u] = 0.7 * ratio + 0.3 * is_infected
    return scores

def top_m_nodes(scores, M: int):
    return [n for n, _ in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:M]]

def rank_of_true_source(scores, true_source):
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    for idx, (node, _) in enumerate(ranked, start=1):
        if node == true_source:
            return idx
    return len(scores) + 1

def hit_at_k(scores, true_source, k: int):
    topk = set(n for n, _ in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:k])
    return int(true_source in topk)

def select_anchors(
    G: nx.Graph,
    infected_nodes,
    mode: str = "core_boundary",
    q_core: int = 2,
    q_boundary: int = 2,
):
    infected = [u for u in infected_nodes if u in G]
    if not infected:
        return []

    if mode == "core":
        return sorted(infected, key=lambda u: G.degree[u], reverse=True)[:q_core]

    if mode == "boundary":
        try:
            H = G.subgraph(infected).copy()
            closeness = nx.closeness_centrality(H)
            center = max(closeness, key=closeness.get)
        except Exception:
            center = max(infected, key=lambda u: G.degree[u])
        lengths = nx.single_source_shortest_path_length(G, center)
        return sorted(infected, key=lambda u: lengths.get(u, -1), reverse=True)[:q_boundary]

    if mode == "core_boundary":
        core = select_anchors(G, infected, mode="core", q_core=q_core, q_boundary=q_boundary)
        boundary = select_anchors(G, infected, mode="boundary", q_core=q_core, q_boundary=q_boundary)
        return list(dict.fromkeys(core + boundary))

    raise ValueError(f"Unknown anchor mode: {mode}")

def irbc_anchor_score(G: nx.Graph, candidate, anchors):
    best = float("inf")
    for a in anchors:
        if a == candidate:
            continue
        cut_value, _ = nx.minimum_cut(G, candidate, a, capacity="capacity")
        best = min(best, float(cut_value))
    return 0.0 if best == float("inf") else best

def score_candidates_irbc(G: nx.Graph, candidates, anchors):
    return {i: irbc_anchor_score(G, i, anchors) for i in candidates}

def normalize_scores(scores, eps: float = 1e-12):
    if not scores:
        return {}
    vals = list(scores.values())
    lo, hi = min(vals), max(vals)
    if hi - lo < eps:
        return {k: 0.0 for k in scores}
    return {k: (v - lo) / (hi - lo + eps) for k, v in scores.items()}

def get_trial_set(
    graph_kind: str,
    n: int = 100,
    target_trials: int = 30,
    start_seed: int = 0,
    p_diff: float = 0.2,
    max_steps: int = 8,
):
    """
    Generate and freeze a trial set for fair comparison across settings.
    """
    trials = []
    seed = start_seed
    while len(trials) < target_trials and seed < start_seed + 4000:
        rng = random.Random(seed)
        G = build_graph(graph_kind, n, seed)
        true_source = rng.choice(list(G.nodes()))
        snapshots, infected = simulate_ic_diffusion(
            G,
            true_source,
            p=p_diff,
            max_steps=max_steps,
            rng=rng,
        )

        if 6 <= len(infected) <= int(0.6 * G.number_of_nodes()):
            trials.append((seed, G, true_source, infected))

        seed += 1

    return trials, seed

def rerank_with_variant(
    base_scores: dict,
    variant_scores: dict,
    beta: float = 1.0,
):
    norm_variant = normalize_scores(variant_scores)
    final_scores = dict(base_scores)
    for node, val in norm_variant.items():
        final_scores[node] = final_scores.get(node, 0.0) + beta * val
    return final_scores

def build_supersink_graph(
    G: nx.Graph,
    anchors,
    capacity_attr: str = "capacity",
    supersink_name="__super_sink__",
    big_M: float | None = None,
):
    """
    Return a copy of G with a super-sink connected to all anchors.

    Each anchor a in anchors gets an edge (a, supersink_name) with very large capacity.
    """
    H = G.copy()

    if supersink_name in H:
        raise ValueError(f"Supersink name {supersink_name} already exists in graph")

    H.add_node(supersink_name)

    if big_M is None:
        # Safe default: larger than total graph capacity
        total_cap = 0.0
        for _, _, data in H.edges(data=True):
            total_cap += float(data.get(capacity_attr, 1.0))
        big_M = total_cap + 1.0

    for a in anchors:
        if a not in H:
            continue
        H.add_edge(a, supersink_name)
        H[a][supersink_name][capacity_attr] = big_M

    return H, supersink_name

def score_candidates_supersink(
    G: nx.Graph,
    candidates,
    anchors,
    capacity_attr: str = "capacity",
    supersink_name="__super_sink__",
    big_M: float | None = None,
):
    """
    Compute collective anchor-set bottleneck scores:
        SSBC(c; A') = mincut(c, t*)
    where t* is the super-sink attached to anchors.
    """
    if not anchors:
        return {c: 0.0 for c in candidates}

    H, t_star = build_supersink_graph(
        G,
        anchors=anchors,
        capacity_attr=capacity_attr,
        supersink_name=supersink_name,
        big_M=big_M,
    )

    scores = {}
    cut_cache = {}

    for c in candidates:
        if c == t_star:
            scores[c] = 0.0
            continue

        if c not in H:
            scores[c] = 0.0
            continue

        if c not in cut_cache:
            cut_value, _ = nx.minimum_cut(H, c, t_star, capacity=capacity_attr)
            cut_cache[c] = float(cut_value)

        scores[c] = cut_cache[c]

    return scores

def evaluate_soft_rerank_trials(
    trials,
    score_type="pairwise",
    beta=0.25,
    M=20,
    anchor_mode="core_boundary",
    q_core=2,
    q_boundary=2,
):
    rows = []

    for _, G, true_source, infected in trials:
        base_scores = simple_base_scorer(G, infected)
        candidates = top_m_nodes(base_scores, M=M)

        anchors = select_anchors(
            G,
            list(infected),
            mode=anchor_mode,
            q_core=q_core,
            q_boundary=q_boundary,
        )

        if score_type == "pairwise":
            flow_scores = score_candidates_irbc(G, candidates, anchors)
        elif score_type == "super_sink":
            flow_scores = score_candidates_supersink(G, candidates, anchors)
        else:
            raise ValueError(f"Unknown score_type: {score_type}")

        final_scores = rerank_with_variant(base_scores, flow_scores, beta=beta)

        base_rank = rank_of_true_source(base_scores, true_source)
        final_rank = rank_of_true_source(final_scores, true_source)

        rows.append({
            "base_rank": base_rank,
            "final_rank": final_rank,
            "rank_gain": base_rank - final_rank,
            "improved": int(final_rank < base_rank),
            "worse": int(final_rank > base_rank),
            "base_hit1": hit_at_k(base_scores, true_source, 1),
            "final_hit1": hit_at_k(final_scores, true_source, 1),
            "base_hit5": hit_at_k(base_scores, true_source, 5),
            "final_hit5": hit_at_k(final_scores, true_source, 5),
        })

    return pd.DataFrame(rows)

def summarize_stability(df, graph_name, score_type, beta):
    n = len(df)

    rank_gain_mean = df["rank_gain"].mean()
    rank_gain_se = df["rank_gain"].std(ddof=1) / math.sqrt(n) if n > 1 else 0.0
    rank_gain_ci95 = 1.96 * rank_gain_se

    return {
        "graph": graph_name,
        "score_type": score_type,
        "beta": beta,
        "trials": n,
        "avg_base_rank": df["base_rank"].mean(),
        "avg_final_rank": df["final_rank"].mean(),
        "rank_gain": rank_gain_mean,
        "rank_gain_ci95": rank_gain_ci95,
        "improved_pct": 100 * df["improved"].mean(),
        "worse_pct": 100 * df["worse"].mean(),
        "base_hit1": 100 * df["base_hit1"].mean(),
        "final_hit1": 100 * df["final_hit1"].mean(),
        "base_hit5": 100 * df["base_hit5"].mean(),
        "final_hit5": 100 * df["final_hit5"].mean(),
        "hit1_gain": 100 * (df["final_hit1"].mean() - df["base_hit1"].mean()),
        "hit5_gain": 100 * (df["final_hit5"].mean() - df["base_hit5"].mean()),
    }
