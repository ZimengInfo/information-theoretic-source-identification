"""Format Chapter 6 tables at their reported precision."""
from collections import Counter
from .summaries import read_csv, write_csv


def thesis_tables(tables, metrics):
    rows = list(read_csv(tables / 'arm_summary.csv'))
    for code, filename in [('H', 'historical_replay'), ('C', 'corrected_evaluation')]:
        output = []
        for r in rows:
            if r['arm'] != code:
                continue
            f = lambda field, spec: format(float(r[field]), spec)
            row = dict(family=r['family'], trials=r['trials'], prior=r['prior_type'],
                       baseline_rank=f('avg_base_rank', '.2f'), final_rank=f('avg_final_rank', '.2f'))
            if code == 'H':
                row.update(gain=f('rank_gain', '.2f'), half_width=f('rank_gain_ci95', '.2f'))
            else:
                row.update(gain=f('rank_gain', '.3f'), ci_low=f('ci_low', '.3f'), ci_high=f('ci_high', '.3f'))
            output.append(dict(**row, hit1_change_pp=f('hit1_gain','+.2f'), hit5_change_pp=f('hit5_gain','+.2f')))
        write_csv(tables / (filename + '.csv'), output)
    ranks = {(r['trial_id'], r['arm']): r['final_rank'] for r in metrics}
    counts = Counter(r['family'] for r in metrics if r['arm']=='I' and r['final_rank']==ranks[r['trial_id'],'H'])
    write_csv(tables/'indicator_agreement.csv', [dict(family=r['family'], trials=r['trials'], same_source_rank=counts[r['family']]) for r in rows if r['arm']=='I'])
