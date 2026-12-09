"""Historical replay and corrected evaluation on matched cascades."""
import csv
import itertools
import json
import random
import tempfile
import traceback
from pathlib import Path

import networkx as nx

from .historical import (build_graph, build_supersink_graph, normalize_scores,
                        score_candidates_supersink, select_anchors, simple_base_scorer,
                        simulate_ic_diffusion, top_m_nodes, evaluate_soft_rerank_trials)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'config.json').read_bytes())
EPS = CONFIG['eps']
ARM_NAMES = ('H', 'A', 'N', 'AN', 'I', 'C')
CANDIDATE_FIELDS = ('trial_id family seed evaluation arm candidate infected anchor in_top20 '
                    'baseline_raw baseline_used baseline_rank prior_raw prior_normalized final_score rank').split()
METRIC_FIELDS = ('trial_id family seed evaluation arm prior_type beta beta_used status failure fallback '
                 'domain_count prior_count source source_is_anchor source_in_top20 base_rank final_rank rank_gain '
                 'base_hit1 final_hit1 base_hit5 final_hit5 improved worse tied '
                 'baseline_V_min baseline_V_max baseline_P_min baseline_P_max baseline_A_min baseline_A_max '
                 'prior_min prior_max super_sink_M eps').split()


def write_csv(path, fields, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        writer.writerows(rows)


def freeze_case(family, seed, graph, source, infected, pool_size):
    baseline = simple_base_scorer(graph, infected)
    anchors = select_anchors(graph, list(infected), mode=CONFIG['anchor_mode'],
                             q_core=CONFIG['q_core'], q_boundary=CONFIG['q_boundary'])
    return {'trial_id': f'{family}-{seed}', 'family': family, 'seed': seed,
            'nodes': list(graph), 'edges': [[u, v, d['capacity']] for u,v,d in graph.edges(data=True)],
            'adjacency': [list(graph[v]) for v in graph], 'source': source, 'infected': list(infected),
            'anchors': anchors, 'baseline': list(baseline.items()), 'pool': top_m_nodes(baseline, pool_size)}


def restore(case):
    graph = nx.Graph()
    graph.add_nodes_from(case['nodes'])
    graph.add_weighted_edges_from(case['edges'], weight='capacity')
    # An edge list alone cannot preserve both endpoints' original adjacency insertion order.
    for v, order in zip(case['nodes'], case['adjacency'], strict=True):
        adj = graph._adj[v]
        assert len(order) == len(adj) and set(order) == set(adj)
        graph._adj[v] = {u: adj[u] for u in order}
    return graph


def collect(family, start_seed, target, attempt_limit, pool_size):
    # Mirrors the loop in the extracted get_trial_set; records only, no extra RNG calls.
    trials, attempts = [], []
    seed = start_seed
    while len(trials) < target and seed < start_seed + attempt_limit:
        rng = random.Random(seed)
        graph = build_graph(family, CONFIG['n'], seed)
        source = rng.choice(list(graph.nodes()))
        _, infected = simulate_ic_diffusion(graph, source, p=CONFIG['p_diff'],
                                             max_steps=CONFIG['max_steps'], rng=rng)
        n_nodes = graph.number_of_nodes()
        accepted = 6 <= len(infected) <= int(0.6 * n_nodes)
        reason = '' if accepted else ('infected_below_min' if len(infected) < 6 else 'infected_above_max')
        attempts.append(dict(family=family, sequence_position=seed-start_seed+1, seed=seed,
                             graph_size=n_nodes, infected_size=len(infected), accepted=accepted,
                             exclusion_reason=reason))
        if accepted:
            trials.append(freeze_case(family, seed, graph, source, infected, pool_size))
        seed += 1
    return trials, attempts, seed


def freeze(out):
    if out.exists():
        raise FileExistsError(f'Refusing to replace a freeze: {out}')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='freeze_', dir=out.parent) as temp:
        staged = Path(temp) / 'frozen'
        staged.mkdir()
        cursor, ledger, cases, cursors = CONFIG['initial_seed'], [], [], []
        for family in CONFIG['family_order']:
            start = cursor
            accepted, attempts, cursor = collect(family, start, CONFIG['target'],
                                                 CONFIG['attempt_limit'], CONFIG['pool_size'])
            ledger.extend(attempts)
            cases.extend(accepted)
            cursors.append(dict(family=family, start_seed=start, next_seed=cursor, attempted=len(attempts),
                                accepted=len(accepted), target_reached=len(accepted)==CONFIG['target'],
                                limit_exhausted=len(attempts)==CONFIG['attempt_limit']))
            print('Frozen:', cursors[-1], flush=True)
        write_csv(staged / 'attempt_ledger.csv', list(ledger[0]), ledger)
        write_csv(staged / 'family_cursors.csv', list(cursors[0]), cursors)
        with (staged / 'frozen_trials.jsonl').open('w', encoding='utf-8', newline='\n') as f:
            for case in cases:
                f.write(json.dumps(case, separators=(',', ':'), allow_nan=False) + '\n')
        staged.rename(out)


def load_cases(path):
    with path.open(encoding='utf-8') as f:
        return [json.loads(line) for line in f]


def ranks(scores):
    return {v: i for i,v in enumerate(sorted(scores, key=scores.__getitem__, reverse=True), 1)}


def spec_norm(scores):
    low, high = min(scores.values()), max(scores.values())
    return {v: (s-low)/(high-low+EPS) for v,s in scores.items()}


def corrected_collective(graph, vertices, anchors, M):
    # Nonanchors share the same augmentation. For an anchor, exclude only its sink edge.
    if not anchors:
        return dict.fromkeys(vertices, 0.0)
    augmented, sink = build_supersink_graph(graph, anchors, big_M=M)
    values = {}
    for v in vertices:
        if v not in anchors:
            h = augmented
        else:
            effective = [a for a in anchors if a != v]
            if not effective:
                values[v] = 0.0
                continue
            h, _ = build_supersink_graph(graph, effective, big_M=M)
        values[v] = float(nx.minimum_cut(h, v, sink, capacity='capacity')[0])
    return values


def pairwise(graph, vertices, anchors):
    cache, scores = {}, {}
    for v in vertices:
        cuts = []
        for a in anchors:
            if a == v:
                continue
            key = frozenset((v,a))
            if key not in cache:
                cache[key] = float(nx.minimum_cut(graph, v, a, capacity='capacity')[0])
            cuts.append(cache[key])
        scores[v] = min(cuts, default=0.0)
    return scores


def arm_result(raw_baseline, baseline, raw_prior, prior, beta, fallback=False):
    final = dict(baseline)
    for v, score in prior.items():
        final[v] += beta * score
    return {'baseline': baseline, 'raw_prior': raw_prior, 'prior': prior, 'final': final,
            'base_ranks': ranks(raw_baseline), 'ranks': ranks(final), 'fallback': fallback}


def evaluate(case, prior_type, beta):
    graph = restore(case)
    infected, anchors, pool = set(case['infected']), case['anchors'], case['pool']
    raw = dict(case['baseline'])
    assert list(raw) == list(graph) and case['source'] in infected
    domain = {v:s for v,s in raw.items() if v in infected}
    vertices = list(dict.fromkeys(pool+list(domain)))
    fallback = not anchors or (len(anchors)==1 and anchors[0] in domain)
    if prior_type == 'pairwise':
        corrected = pairwise(graph, vertices, anchors)
        historical = {v: corrected[v] for v in pool}
    elif prior_type == 'super_sink':
        M = 1 + sum(d['capacity'] for _,_,d in graph.edges(data=True))
        corrected = corrected_collective(graph, vertices, anchors, M)
        # If the candidate is itself an anchor, any optimum cuts that specific
        # sink edge (source and sink are fixed on opposite sides). All other
        # anchor edges remain on the sink side because M exceeds all original capacity.
        if len(anchors) >= 2:
            historical = {v: corrected[v] + M*(v in anchors) for v in pool}
        else:
            historical = score_candidates_supersink(graph, pool, anchors)
    else:
        raise ValueError(prior_type)
    corrected_pool = {v: corrected[v] for v in pool}
    indicator = {v: int(v in anchors) for v in pool}
    norm_v = normalize_scores(raw, eps=EPS)
    nh, nc = normalize_scores(historical, eps=EPS), normalize_scores(corrected_pool, eps=EPS)
    results = {name:arm_result(raw, baseline, prior, normalized, beta) for name,baseline,prior,normalized in [
        ('H', raw, historical, nh), ('A', raw, corrected_pool, nc),
        ('N', norm_v, historical, nh), ('AN', norm_v, corrected_pool, nc),
        ('I', raw, indicator, normalize_scores(indicator, eps=EPS))]}
    if fallback:
        results['C'] = arm_result(domain, domain, {}, {}, 0.0, fallback=True)
    else:
        prior = {v: corrected[v] for v in domain}
        results['C'] = arm_result(domain, spec_norm(domain), prior, spec_norm(prior), beta)
    if prior_type == 'pairwise':
        assert results['H']==results['A'] and results['N']==results['AN']
    return results


def context_fields(case):
    family = case['family']
    mode, beta = CONFIG['families'][family]
    source = case['source']
    raw = dict(case['baseline'])
    iv = [raw[v] for v in case['infected']]
    pv = [raw[v] for v in case['pool']]
    common = {k:case[k] for k in ('trial_id','family','seed')}
    return {**common, 'prior_type':mode, 'beta':beta, 'source':source,
            'source_is_anchor':int(source in case['anchors']), 'source_in_top20':int(source in case['pool']),
            'baseline_V_min':min(raw.values()), 'baseline_V_max':max(raw.values()),
            'baseline_P_min':min(pv), 'baseline_P_max':max(pv),
            'baseline_A_min':min(iv), 'baseline_A_max':max(iv),
            'super_sink_M':1+sum(edge[2] for edge in case['edges']), 'eps':EPS}


def arm_kind(arm):
    return {'C':'revised_spec_diagnostic','I':'anchor_indicator_control'}.get(arm, 'historical_domain')


def rows_for_case(case):
    context = context_fields(case)
    source = context['source']
    common = {k:context[k] for k in ('trial_id','family','seed')}
    try:
        arms = evaluate(case, context['prior_type'], context['beta'])
    except Exception:
        trace = traceback.format_exc()
        return ([{**context, 'evaluation':arm_kind(arm), 'arm':arm, 'status':'failure', 'failure':trace}
                 for arm in ARM_NAMES], [])
    candidate_rows, metric_rows = [], []
    infected, anchors, pool = set(case['infected']), set(case['anchors']), set(case['pool'])
    raw = dict(case['baseline'])
    for name, arm in arms.items():
        evaluation = {'evaluation':arm_kind(name), 'arm':name}
        base, final = arm['base_ranks'][source], arm['ranks'][source]
        prior = arm['raw_prior']
        metric_rows.append({**context, **evaluation, 'status':'ok', 'fallback':int(arm['fallback']),
                            'beta_used':0 if arm['fallback'] else context['beta'],
                            'domain_count':len(arm['baseline']), 'prior_count':len(prior),
                            'prior_min':min(prior.values(), default=None), 'prior_max':max(prior.values(), default=None),
                            'base_rank':base, 'final_rank':final, 'rank_gain':base-final,
                            'base_hit1':int(base==1), 'final_hit1':int(final==1),
                            'base_hit5':int(base<=5), 'final_hit5':int(final<=5),
                            'improved':int(base>final), 'worse':int(base<final), 'tied':int(base==final)})
        for v in arm['baseline']:
            candidate_rows.append({**common, **evaluation, 'candidate':v, 'infected':int(v in infected),
                                   'anchor':int(v in anchors), 'in_top20':int(v in pool), 'baseline_raw':raw[v],
                                   'baseline_used':arm['baseline'][v], 'baseline_rank':arm['base_ranks'][v],
                                   'prior_raw':prior.get(v), 'prior_normalized':arm['prior'].get(v),
                                   'final_score':arm['final'][v], 'rank':arm['ranks'][v]})
    return metric_rows, candidate_rows


def pilot(cases):
    for family in CONFIG['family_order']:
        subset = list(itertools.islice((c for c in cases if c['family']==family), 3))
        assert len(subset)==3
        prior, beta = CONFIG['families'][family]
        originals = evaluate_soft_rerank_trials([(c['seed'],restore(c),c['source'],c['infected']) for c in subset], score_type=prior, beta=beta)
        for i, c in enumerate(subset):
            arms = evaluate(c, prior, beta)
            cand = c['source']
            assert arms['H']['ranks'][cand] == originals.iloc[i].final_rank
            if prior == 'super_sink':
                raw = score_candidates_supersink(restore(c), c['pool'], c['anchors'])
                assert raw == arms['H']['raw_prior']
            assert evaluate(json.loads(json.dumps(c)), prior, beta) == arms
        print(f'Pilot {family}: {len(subset)} saved cases, original scorer and historical replay agree.', flush=True)

