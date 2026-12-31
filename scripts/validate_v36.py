"""Run with python scripts/validate_v36.py from the repository."""
import math,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from command_model import model_graph, compare, mc, load_graphml, DISTRICTS
def check(r):
    a,d=r['astar'],r['dijkstra']
    assert a['found']==d['found']
    if a['found']:assert math.isclose(a['cost'],d['cost'],rel_tol=1e-9,abs_tol=1e-9)
p=dict(severity=3,kind='Deprem',alpha=.35,beta=.40,gamma=.55)
g=model_graph()
for s in g.nodes:
    for t in g.nodes:check(compare(g,s,t,p))
for n in (100,500,1000):
    outcomes=mc(g,'M4','T1',p,n)
    assert len(outcomes)==n and all(x['match'] for x in outcomes)
assert not compare(g,'M4','T1',p,['M4>D1','M4>T1'])['astar']['found']
for district,(slug,lat,lon) in DISTRICTS.items():
    path=root/'data'/f'{slug}_drive.graphml'
    assert path.is_file(),path
    graph=load_graphml(path)
    goal,_=graph.nearest((lat,lon));start,_=graph.nearest((lat+.004,lon-.004))
    check(compare(graph,start,goal,p))
    print(district,len(graph.nodes),len(graph.edges))
print('V36 directed graph, A*, closure, Monte Carlo and 13 district GraphML passed.')
