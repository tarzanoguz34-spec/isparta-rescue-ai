"""Paired, reproducible 13-district graph experiment; closures are simulated."""
import csv, hashlib, json, math, random, sys
from pathlib import Path
from statistics import mean
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from command_model import DISTRICTS, load_graphml, costs, route, hav
def run(graph, district, center):
    rng=random.Random(f'2026-12-31:{district}')
    local=sorted([n for n,p in graph.nodes.items() if hav(p,center)<=2000])
    if len(local)<2: local=sorted(graph.nodes)
    target,_=graph.nearest(center)
    sources=[n for n in local if n!=target]
    assert sources
    rows=[]
    for kind in ('Deprem','Sel / Taşkın','Heyelan / Eğim'):
        start=rng.choice(sources)
        candidate=sorted([e.id for e in graph.edges if hav(graph.nodes[e.u],graph.nodes[target])<=1500 or hav(graph.nodes[e.v],graph.nodes[target])<=1500])
        rng.shuffle(candidate)
        for severity,frac in enumerate((0,.01,.03,.05,.10),1):
            closed=set(candidate[:round(frac*len(candidate))])
            p=dict(kind=kind,severity=severity,alpha=.35,beta=.40,gamma=.55)
            w=costs(graph,target,**p)
            # At fixed severity the remaining weights are unchanged; reuse graph.
            adj,scale=w
            blocked=({n:[item for item in items if item[0].id not in closed] for n,items in adj.items()},scale)
            base=route(graph,w,start,target,'dijkstra')
            d=route(graph,blocked,start,target,'dijkstra')
            a=route(graph,blocked,start,target,'astar')
            agree=a['found']==d['found'] and (not a['found'] or math.isclose(a['cost'],d['cost'],rel_tol=1e-9,abs_tol=1e-9))
            assert agree,(district,kind,severity)
            monotonic=(not a['found']) or (base['found'] and a['cost']+1e-9>=base['cost'])
            assert monotonic,(district,kind,severity)
            rows.append(dict(district=district,hazard=kind,severity=severity,source=start,target=target,candidates=len(candidate),closed=len(closed),control_reachable=base['found'],reachable=a['found'],match=agree,monotonic=monotonic,control_cost=base['cost'],closed_cost=a['cost'],control_eta=base['eta'],closed_eta=a['eta'],astar_expanded=a['expanded'],dijkstra_expanded=d['expanded']))
    return rows
def summary(rows):
    return dict(n=len(rows),control=sum(x['control_reachable'] for x in rows),reachable=sum(x['reachable'] for x in rows),match=sum(x['match'] for x in rows),monotonic=sum(x['monotonic'] for x in rows),astar_expanded=sum(x['astar_expanded'] for x in rows),dijkstra_expanded=sum(x['dijkstra_expanded'] for x in rows))
def main():
    allrows=[]
    for district,(slug,lat,lon) in DISTRICTS.items():
        path=root/'data'/f'{slug}_drive.graphml'
        g=load_graphml(path)
        rows=run(g,district,(lat,lon));allrows.extend(rows)
        print('DISTRICT_RESULT '+json.dumps(dict(district=district,nodes=len(g.nodes),edges=len(g.edges),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),**summary(rows)),ensure_ascii=False),flush=True)
    print('TOTAL_RESULT '+json.dumps(summary(allrows)),flush=True)
    print('SEVERITY_RESULT '+json.dumps({str(s):summary([r for r in allrows if r['severity']==s]) for s in range(1,6)}),flush=True)
    out=root/'submission_results.csv'
    with out.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(allrows[0]));w.writeheader();w.writerows(allrows)
if __name__=='__main__': main()
