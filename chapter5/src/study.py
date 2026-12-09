"""Frozen benchmark. Verification failures are exceptions, never filtered trials."""
from __future__ import annotations
import hashlib
import json
import math
import platform
import sys
from importlib import metadata
from pathlib import Path
from time import perf_counter_ns
import networkx as nx
from .algorithms import backward, forward, lazy
from .oracles import make_uc, make_uc_cuts, make_ss, make_ms, subsets

ROOT = Path(__file__).resolve().parents[1]
CONFIG_HASH = 'c891998219adfcc5a8bd25d8b8a8c4b07c12410429f58a2d0a916190f3e5b6ba'


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, allow_nan=False)+'\n', encoding='utf-8')


def graph_specs(cf):
    for f in cf['small_families']:
        for seed in cf['seeds']:
            yield f, cf['small_n'], seed
    for n in cf['scale_n']:
        for seed in cf['seeds']:
            yield cf['scale_family'], n, seed


def generated(cf, family, n, seed):
    constructors = {'BA': lambda: nx.barabasi_albert_graph(n, cf['ba_m'], seed=seed),
                    'WS': lambda: nx.watts_strogatz_graph(n, cf['ws_k'], cf['ws_p'], seed=seed),
                    'ER': lambda: nx.gnp_random_graph(n, cf['er_p'], seed=seed)}
    graph = nx.DiGraph(); graph.add_nodes_from(range(n))
    graph.add_weighted_edges_from(((min(u,v),max(u,v),cf['edge_capacity']) for u,v in constructors[family]().edges()),weight='capacity')
    return graph, {n-2,n-1}


def analytical(name):
    if name == 'butterfly':
        data = json.loads((ROOT/'inputs/entropy_butterfly.json').read_text())
        nodes = range(1,data['node_count']+1)
        edges=[(u+1,v+1) for u,v in data['edges_0based']]; a={x+1 for x in data['receivers_0based']}
        check(set(edges)=={(1,3),(2,3),(3,4),(4,5),(4,6),(1,5),(2,6)} and a=={5,6}, 'butterfly edge list or receiver set differs')
    elif name == 'split':
        nodes=range(4); edges=[(0,2),(1,3)]; a={2,3}
    elif name == 'orientation':
        nodes=range(5); edges=[(0,1),(1,2),(2,3),(3,4)]; a={0,1}
    else:
        raise ValueError(name)
    g=nx.DiGraph(); g.add_nodes_from(nodes); g.add_weighted_edges_from(((u,v,1) for u,v in edges),weight='capacity')
    return g,a


def graph_record(g,a,ident,**meta):
    return dict(id=ident,**meta,nodes=sorted(g),receivers=sorted(a),edges=sorted([u,v,d['capacity']] for u,v,d in g.edges(data=True)))


def restore(d):
    g=nx.DiGraph(); g.add_nodes_from(d['nodes']); g.add_weighted_edges_from(d['edges'],weight='capacity')
    return g,set(d['receivers'])


def analytical_records(name,g,a,cf):
    ms,ss,uc,cut = (f(g,a) for f in (make_ms,make_ss,make_uc,make_uc_cuts))
    rows=[]
    for s in subsets(set(g)-a):
        expect=(2 if {1,2}<=s else int(bool(s))) if name=='butterfly' else 0
        x,y,z,w=ms(s),ss(s),uc(s),cut(s)
        check(abs(x-expect)<=cf['lp_absolute_tolerance'] and z==w,(name,s,x,y,z,w))
        if name=='split': check(y==int(len(s)==2) and z==len(s),(name,s,y,z))
        if name=='orientation': check(y==z==0,(name,s,y,z))
        rows.append(dict(id=name,sources=sorted(s),ms=x,expected_ms=expect,ss=y,uc=z,uc_cut=w))
    return rows


class Counter:
    def __init__(self,fn): self.fn=fn; self.calls=0
    def __call__(self,s):
        self.calls+=1
        return self.fn(s)


def eliminate(g,a,cf,ref,maker,model):
    c=frozenset(g)-a
    for r in sorted(set(cf['base_rates'])|{ref[c]+1}):
        oracle=Counter(maker(g,a)); s=backward(c,r,oracle)
        feasible=[t for t,v in ref.items() if v>=r]
        witness=min(feasible,key=lambda t:(len(t),sorted(t))) if feasible else None
        proper=None if s is None else sum(t<s for t in feasible)
        check((s is None)==(not feasible),('None certificate',r,s,witness))
        if s is not None: check(s<=c and ref[s]>=r and proper==0,('minimality',r,s))
        check(oracle.calls==(1 if s is None else len(c)+1),('backward calls',r,oracle.calls))
        yield dict(model=model,rate=r,full_capacity=ref[c],selected=None if s is None else sorted(s),
                   capacity=None if s is None else ref[s],proper_feasible_subsets=proper,feasible_sets=len(feasible),
                   minimum_size=None if witness is None else len(witness),minimum_example=None if witness is None else sorted(witness),calls=oracle.calls)


def exact_fields(ref,k,seq,val):
    s=frozenset(seq)
    witness=min((t for t in ref if len(t)<=k),key=lambda t:(-ref[t],len(t),sorted(t)))
    opt=ref[witness]
    check(len(s)==len(seq)==k and ref[s]==val and val<=opt,('optimum',k,s,val,opt))
    return dict(optimum=opt,optimal_example=sorted(witness),gap=opt-val,ratio=val/opt if opt>0 else None)


def paired(g,a,k,seed,ref=None):
    c=frozenset(g)-a
    order=('full','lazy') if (seed+k)%2==0 else ('lazy','full')
    runs={}
    for name in order:
        fn=forward if name=='full' else lazy
        oracle=Counter(make_uc(g,a))
        start=perf_counter_ns(); seq,val=fn(c,k,oracle); elapsed=perf_counter_ns()-start
        runs[name]=(seq,val,oracle.calls,elapsed)
    seq,val,count,ns=runs['full']; other,val2,count2,ns2=runs['lazy']
    check(seq==other and val==val2 and len(set(seq))==k and set(seq)<=c,('lazy/full',seq,other,val,val2))
    check(count==k*len(c)-k*(k-1)//2 and count2<=count,('calls',count,count2))
    check(make_uc(g,a)(seq)==val,('final independent run',seq,val))
    rec=dict(k=k,sequence=list(seq),selected=sorted(seq),lazy_sequence=list(other),lazy_selected=sorted(other),greedy_value=val,lazy_value=val2,
             greedy_calls=count,lazy_calls=count2,call_reduction=1-count2/count,greedy_ns=ns,lazy_ns=ns2,timed_first=order[0])
    if ref is not None:
        rec.update(exact_fields(ref,k,seq,val))
        check(rec['ratio'] is None or rec['ratio']>=1-1/math.e,('unicast approximation',rec))
    return rec


def run(out, cf):
    check(hashlib.sha256(json.dumps(cf, sort_keys=True, separators=(',', ':')).encode()).hexdigest()==CONFIG_HASH,'frozen config changed')
    rows=[]; e1=[]; ms_forward=[]; pair=[]; subrows=[]; domains=[]; analytical_graphs=[]
    for name in cf['analytical']:
        g,a=analytical(name); c=frozenset(g)-a
        analytical_graphs.append(graph_record(g,a,name))
        rr=analytical_records(name,g,a,cf); rows.extend(rr)
        ref={frozenset(t['sources']):t['expected_ms'] for t in rr}
        e1.extend(dict(id=name,**r) for r in eliminate(g,a,cf,ref,make_ms,'ms'))
        for k in range(1,min(4,len(c))+1):
            oracle=Counter(make_ms(g,a)); seq,val=forward(c,k,oracle)
            check(oracle.calls==k*len(c)-k*(k-1)//2,('MS calls',name,k))
            ms_forward.append(dict(id=name,k=k,sequence=list(seq),selected=sorted(seq),value=val,calls=oracle.calls,**exact_fields(ref,k,seq,val)))
    bf={frozenset(t['sources']):t['ms'] for t in rows if t['id']=='butterfly'}
    gains=[bf[frozenset(s)|{2}]-bf[frozenset(s)] for s in ([3],[1,3])]; check(gains==[0,1],gains)
    save(out/'results/analytical.json',dict(graphs=analytical_graphs,subsets=rows,butterfly_gains=gains,ms_forward=ms_forward))
    # Check the analytical controls before generating random graphs.
    graphs=[]
    for f,n,seed in graph_specs(cf):
        g,a=generated(cf,f,n,seed); graphs.append(graph_record(g,a,f'{f}-{n}-{seed}',family=f,n=n,seed=seed))
    path=ROOT/'inputs/graphs.json'
    stored=json.loads(path.read_text()); check(stored==graphs,'regeneration disagrees with frozen ordered graph records'); graphs=stored
    save(out/'inputs/graphs.json',graphs)
    for d in graphs:
        ident=d['id']; g,a=restore(d); c=frozenset(g)-a; ref=None
        if d['n']==cf['small_n']:
            flow,enum=make_uc(g,a),make_uc_cuts(g,a); ref={}
            for s in subsets(c):
                x,y=flow(s),enum(s); check(x==y and 0<=x<math.inf,(ident,s,x,y))
                ref[s]=y; subrows.append(dict(id=ident,sources=sorted(s),flow=x,cut=y))
            # Local one-element inequalities imply all diminishing-returns comparisons.
            mono=dr=0
            for s in ref:
                for u in c-s:
                    check(ref[s|{u}]>=ref[s],('monotonicity',ident,s,u)); mono+=1
                    for w in c-s-{u}:
                        if u<w:
                            check(ref[s|{u}]+ref[s|{w}]>=ref[s]+ref[s|{u,w}],('submodularity',ident,s,u,w)); dr+=1
            domains.append(dict(id=ident,subsets=len(ref),monotone_checks=mono,elementary_submodular_checks=dr,full_capacity=ref[c],weakly_connected=nx.is_weakly_connected(g)))
            e1.extend(dict(id=ident,**r) for r in eliminate(g,a,cf,ref,make_uc,'uc'))
        budgets=cf['small_budgets'] if ref is not None else [cf['scale_k']]
        for k in budgets:
            pair.append(dict(id=ident,family=d['family'],n=d['n'],seed=d['seed'],**paired(g,a,k,d['seed'],ref)))
    for name,obj in [('subset_oracles',subrows),('domain_checks',domains),('backward',e1),('greedy_pairs',pair)]: save(out/f'results/{name}.json',obj)
    save(out/'results/environment.json',dict(python=platform.python_version(),implementation=platform.python_implementation(),os=platform.platform(),cpu=platform.processor() or platform.machine(),
         packages={line.split('==')[0]:metadata.version(line.split('==')[0]) for line in (ROOT/'requirements.txt').read_text().splitlines() if line},clock='time.perf_counter_ns',timing=cf['timing'],))
    return rows,e1,ms_forward,pair,domains
