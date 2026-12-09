"""Reconstruct ranks, confidence intervals and comparisons from exported records."""
from collections import Counter, defaultdict
import csv
import itertools
import json
import math
from pathlib import Path
from statistics import mean, stdev
from .records import open_csv

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'config.json').read_bytes())
ARMS = ('H', 'A', 'N', 'AN', 'I', 'C')


def read_csv(path):
    with open_csv(path if path.exists() else path.with_suffix('.csv.gz')) as f:
        yield from csv.DictReader(f)


def write_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def verify_frozen(root):
    with (root/'frozen_trials.jsonl').open(encoding='utf-8') as f:
        cases = [json.loads(line) for line in f]
    indices = {c['trial_id']:c for c in cases}
    assert len(indices)==len(cases)
    ledger = list(read_csv(root/'attempt_ledger.csv'))
    cursors = list(read_csv(root/'family_cursors.csv'))
    assert [r['family'] for r in cursors] == CONFIG['family_order']
    cursor = CONFIG['initial_seed']
    totals = Counter()
    for c in cursors:
        family = c['family']
        attempts = [r for r in ledger if r['family']==family]
        assert int(c['start_seed'])==cursor and len(attempts)==int(c['attempted'])
        for j,r in enumerate(attempts, 1):
            assert (int(r['seed']), int(r['sequence_position']))==(cursor+j-1, j)
            n,a = int(r['graph_size']), int(r['infected_size'])
            expected = 'infected_below_min' if a<6 else 'infected_above_max' if a>int(.6*n) else ''
            assert r['exclusion_reason']==expected
            assert (r['accepted']=='True')==(not expected)
            if not expected:
                case = indices[f'{family}-{r["seed"]}']
                assert n==len(case['nodes']) and a==len(case['infected'])
                assert set(case['anchors']) <= set(case['infected']) <= set(case['nodes'])
                assert case['source'] in case['infected']
                raw = dict(case['baseline'])
                assert list(raw)==case['nodes']
                assert sorted(raw,key=raw.get,reverse=True)[:CONFIG['pool_size']]==case['pool']
                totals[family]+=1
        cursor+=len(attempts)
        assert int(c['next_seed'])==cursor and int(c['accepted'])==totals[family]
        assert len(attempts)<=CONFIG['attempt_limit']
        assert c['limit_exhausted']==str(len(attempts)==CONFIG['attempt_limit'])
        assert c['target_reached']==str(totals[family]==CONFIG['target'])
    assert len(cases)==sum(totals.values())
    return indices, totals, len(ledger)


def verify_results(path, cases):
    metrics = list(read_csv(path/'trial_metrics.csv'))
    keyed = {(r['trial_id'],r['arm']):r for r in metrics}
    assert set(keyed)=={(trial,arm) for trial in cases for arm in ARMS} and len(keyed)==len(metrics)
    verified, n_rows = set(), 0
    with open_csv(path/'candidate_scores.csv' if (path/'candidate_scores.csv').exists() else path/'candidate_scores.csv.gz') as f:
        for key, group in itertools.groupby(csv.DictReader(f), lambda r:(r['trial_id'],r['arm'])):
            assert key not in verified
            verified.add(key)
            trial, arm = key
            case, m = cases[trial], keyed[key]
            raw = dict(case['baseline'])
            infected, anchors, pool = (set(case[k]) for k in ['infected','anchors','pool'])
            assert m['status']=='ok'
            expected_domain = [v for v in raw if arm!='C' or v in infected]
            expected_prior = {v for v in expected_domain if (v in infected if arm=='C' else v in pool)}
            if m['fallback']=='1':
                assert arm=='C' and any(not anchors-{v} for v in infected)
                expected_prior = set()
            rows = {int(r['candidate']):r for r in group}
            n_rows += len(rows)
            assert list(rows)==expected_domain
            assert int(m['prior_count'])==len(expected_prior)
            assert int(m['domain_count'])==len(rows)
            assert float(m['super_sink_M'])==1+sum(edge[2] for edge in case['edges'])
            for name, ss in [('V',raw), ('P',pool), ('A',infected)]:
                vals = [raw[v] for v in ss]
                assert float(m[f'baseline_{name}_min'])==min(vals) and float(m[f'baseline_{name}_max'])==max(vals)
            eps = float(m['eps'])
            prior_values = [float(rows[v]['prior_raw']) for v in expected_prior]
            if prior_values:
                low_p, high_p = min(prior_values), max(prior_values)
                assert (low_p, high_p)==(float(m['prior_min']),float(m['prior_max']))
            b_values = [raw[v] for v in rows]
            low_b, high_b = min(b_values), max(b_values)
            used = {v:float(r['baseline_used']) for v,r in rows.items()}
            final = {v:float(r['final_score']) for v,r in rows.items()}
            for v,r in rows.items():
                assert int(r['infected'])==int(v in infected) and int(r['anchor'])==int(v in anchors) and int(r['in_top20'])==int(v in pool)
                assert raw[v]==float(r['baseline_raw'])
                scaled = arm in ('N','AN') or (arm=='C' and m['fallback']=='0')
                expected_base = (raw[v]-low_b)/(high_b-low_b+eps) if scaled and (arm=='C' or high_b-low_b>=eps) else 0.0 if scaled else raw[v]
                assert used[v]==expected_base
                if v in expected_prior:
                    p = (float(r['prior_raw'])-low_p)/(high_p-low_p+eps) if arm=='C' or high_p-low_p>=eps else 0.0
                    assert float(r['prior_normalized'])==p
                    assert final[v]==expected_base+float(m['beta_used'])*p
                    if arm=='I':
                        assert int(v in anchors)==float(r['prior_raw'])
                else:
                    assert r['prior_raw']==r['prior_normalized']=='' and final[v]==expected_base
            order = {v:i for i,v in enumerate(expected_domain)}
            for scores, field in [(raw,'baseline_rank'), (final,'rank')]:
                ranked = sorted(expected_domain,key=lambda v:(-scores[v],order[v]))
                assert all(int(rows[v][field])==i for i,v in enumerate(ranked,1))
            source = case['source']
            rs = rows[source]
            assert int(m['source'])==source and int(m['source_is_anchor'])==int(source in anchors) and int(m['source_in_top20'])==int(source in pool)
            b,y = int(rs['baseline_rank']),int(rs['rank'])
            for label, value in dict(base_rank=b, final_rank=y, rank_gain=b-y, base_hit1=b==1, final_hit1=y==1, base_hit5=b<=5, final_hit5=y<=5, improved=b>y, worse=b<y, tied=b==y).items():
                assert int(m[label])==int(value)
    failures = {k for k,r in keyed.items() if r['status']!='ok'}
    assert verified == set(keyed)-failures
    return metrics, n_rows


def sample_stats(vals):
    return mean(vals), CONFIG['ci_multiplier']*stdev(vals)/math.sqrt(len(vals)) if len(vals)>1 else 0.0


def summarize(rows):
    good = [r for r in rows if r['status']=='ok']
    n = len(good)
    def vals(key):
        return [int(r[key]) for r in good]
    head = {'requested_on_frozen':len(rows), 'trials':n, 'failures':len(rows)-n,
            'fallbacks':sum(vals('fallback'))}
    if not n:
        return {**head, **dict.fromkeys('avg_base_rank avg_final_rank rank_gain rank_gain_ci95 ci_low ci_high base_hit1 final_hit1 hit1_gain base_hit5 final_hit5 hit5_gain improved_pct worse_pct tied_pct'.split())}
    gain,half = sample_stats(vals('rank_gain'))
    hits = {}
    for k in (1,5):
        b,f = vals(f'base_hit{k}'), vals(f'final_hit{k}')
        hits.update({f'base_hit{k}':100*mean(b),f'final_hit{k}':100*mean(f),f'hit{k}_gain':100*mean([j-i for i,j in zip(b,f,strict=True)])})
    return {**head, 'avg_base_rank':mean(vals('base_rank')), 'avg_final_rank':mean(vals('final_rank')),
            'rank_gain':gain,'rank_gain_ci95':half,'ci_low':gain-half, 'ci_high':gain+half,
            **hits, **{key+'_pct':100*mean(vals(key)) for key in ['improved','worse','tied']}}


def paired(h, other):
    assert h.keys()==other.keys()
    pairs = [(r,other[k]) for k,r in h.items() if r['status']=='ok' and other[k]['status']=='ok']
    differences = [int(a['final_rank'])-int(b['final_rank']) for a,b in pairs]
    value, half = sample_stats(differences) if differences else (None,None)
    paired_hits = {f'delta_hit{k}_pp':100*mean(int(b[f'final_hit{k}'])-int(a[f'final_hit{k}']) for a,b in pairs) if pairs else None for k in (1,5)}
    return dict(n_pairs=len(pairs), missing_pairs=len(h)-len(pairs), mean_rank_improvement=value,
                ci95_half_width=half, ci_low=None if half is None else value-half,
                ci_high=None if half is None else value+half, **paired_hits,
                better=sum(v>0 for v in differences), worse=sum(v<0 for v in differences), tied=sum(v==0 for v in differences))


def history_compare(summaries, out):
    results = []
    for row in read_csv(ROOT / 'data/references/historical_displays.csv'):
        value = summaries[row['family'], 'H'][row['metric']]
        token = row['reference_display']
        digits = len(token.partition('.')[2])
        shown = f'{value:.{digits}f}'
        match = float(shown) == float(token)
        results.append({**row, 'replay_unrounded': value, 'replay_at_reference_precision': shown,
                        'matches_display_precision': match})
        if not match:
            raise ValueError(f'Displayed result differs: {row} versus {shown}')
    write_csv(out/'historical_comparison.csv', results)


def report(metrics, totals, out):
    by_key = defaultdict(dict)
    for r in metrics:
        by_key[(r['family'],r['arm'])][r['trial_id']] = r
    summaries, pairs, details, subgroup_pairs = {}, [], [], []
    for family in CONFIG['family_order']:
        mode,beta = CONFIG['families'][family]
        h = by_key[(family,'H')]
        for arm in ARMS:
            group = by_key[(family,arm)]
            assert len(h)==len(group)==totals[family]
            stats = summarize(list(group.values()))
            summaries[family,arm] = dict(family=family,arm=arm,prior_type='membership_indicator' if arm=='I' else mode,beta=beta,**stats)
            for fields in [('source_is_anchor',),('source_in_top20',),('source_is_anchor','source_in_top20')]:
                bins = defaultdict(dict)
                for trial,r in group.items():
                    bins[tuple(r[field] for field in fields)][trial] = r
                for subkey, sub in sorted(bins.items()):
                    label = ', '.join(f'{field}={v}' for field,v in zip(fields,subkey,strict=True))
                    details.append(dict(family=family,arm=arm,subgroup=label,**summarize(list(sub.values()))))
                    if arm in ('A','N','AN','I'):
                        subgroup_pairs.append(dict(family=family,contrast='H_to_'+arm,subgroup=label,**paired({k:h[k] for k in sub},sub)))
            if arm in ('A','N','AN','I'):
                pairs.append(dict(family=family,contrast='H_to_'+arm,**paired(h,group)))
        if family=='ER':
            for arm1,arm2 in [('H','A'),('N','AN')]:
                assert all({k:v for k,v in r.items() if k!='arm'}=={k:v for k,v in by_key[family,arm2][t].items() if k!='arm'} for t,r in by_key[family,arm1].items())
    write_csv(out/'arm_summary.csv', list(summaries.values()))
    write_csv(out/'paired_corrections.csv', pairs)
    write_csv(out/'diagnostic_subgroups.csv', details)
    write_csv(out/'paired_diagnostic_subgroups.csv', subgroup_pairs)
    write_csv(out/'revised_specification_summary.csv', [s for s in summaries.values() if s['arm']=='C'])
    history_compare(summaries,out)


