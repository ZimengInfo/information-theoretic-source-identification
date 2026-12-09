"""Aggregate the directed benchmark at the precision used in Chapter 5."""
import csv
import json
from statistics import mean, median


def reduction(rows):
    return 100*(1-sum(x['lazy_calls'] for x in rows)/sum(x['greedy_calls'] for x in rows))


def tables(results, destination):
    destination.mkdir(parents=True, exist_ok=True)
    read = lambda n: json.loads((results/(n+'.json')).read_bytes())
    pairs, deletions = read('greedy_pairs'), read('backward')
    def save(name, rows):
        with (destination/(name+'.csv')).open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f,list(rows[0]),lineterminator='\n'); writer.writeheader(); writer.writerows(rows)
    backward = []
    for family in ('BA', 'ER', 'WS', 'Total'):
        group = [r for r in deletions if r['model']=='uc' and (family=='Total' or r['id'].startswith(family+'-'))]
        feasible = [r for r in group if r['selected'] is not None]
        backward.append(dict(graph=family,cases=len(group),feasible=len(feasible),infeasible=len(group)-len(feasible),
                             nonminimum_size=sum(len(r['selected'])>r['minimum_size'] for r in feasible)))
    save('backward_elimination', backward)
    forward=[]
    for k in sorted({r['k'] for r in pairs if 'optimum' in r}):
        rows = [r for r in pairs if r['k']==k and 'optimum' in r]
        forward.append(dict(budget=k,mean_greedy=f"{mean(r['greedy_value'] for r in rows):.2f}",
                            mean_optimal=f"{mean(r['optimum'] for r in rows):.2f}",
                            matches=f"{sum(r['gap']==0 for r in rows)}/{len(rows)}"))
    save('forward_greedy',forward)
    scale=[]
    for size in sorted({r['n'] for r in pairs if 'optimum' not in r}):
        rows=[r for r in pairs if r['n']==size and 'optimum' not in r]
        scale.append(dict(nodes=size,full_calls=sum(r['greedy_calls'] for r in rows),lazy_calls=sum(r['lazy_calls'] for r in rows),
                          reduction_pct=f'{reduction(rows):.1f}',full_ms=f"{median(r['greedy_ns'] for r in rows)/1e6:.2f}",
                          lazy_ms=f"{median(r['lazy_ns'] for r in rows)/1e6:.2f}"))
    save('greedy_scaling',scale)
