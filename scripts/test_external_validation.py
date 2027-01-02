"""Unit-test fixtures only. No fixture observations are real field data."""
import math, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from command_model import model_graph, costs, route, mc
from risk_validation import calibrate_risk, calibrate_eta, read_road_observations, RISK_TEMPLATE, risk_score, HAZARDS
g=model_graph()
count=0
for kind in HAZARDS:
    for severity in range(1,6):
        adj,_=costs(g,'T1',kind=kind,severity=severity)
        for items in adj.values():
            for e,t,r,c in items:
                assert math.isclose(r,risk_score(g,e,g.nodes['T1'],kind,severity))
                count+=1
print(f'PASS {count} exact risk-score equivalence checks')
# Independent relaxation oracle, rather than checking two shared routing implementations only.
checks=0
for kind in HAZARDS:
    for severity in (1,3,5):
        for goal in g.nodes:
            for blocked in ((),('M4>D1','M4>T1')):
                weighted=costs(g,goal,kind=kind,severity=severity,closed=blocked)
                adj,_=weighted
                best={v:math.inf for v in g.nodes};best[goal]=0.
                for _ in range(len(g.nodes)-1):
                    for u,edges in adj.items():
                        for e,t,r,c in edges:best[u]=min(best[u],c+best[e.v])
                for s in g.nodes:
                    r=route(g,weighted,s,goal,'astar')
                    assert r['found']==math.isfinite(best[s])
                    if r['found']:assert math.isclose(r['cost'],best[s],rel_tol=1e-9,abs_tol=1e-9)
                    checks+=1
print(f'PASS {checks} independent Bellman-Ford oracle checks')
scenarios=mc(g,'M4','T1',dict(severity=3,kind='Deprem',alpha=.35,beta=.4,gamma=.55),1000,2026)
assert len(scenarios)==1000 and all(r['match'] for r in scenarios)
print(f'PASS 1000 repeatable model scenarios: reachable={sum(x["reachable"] for x in scenarios)}, matching={sum(x["match"] for x in scenarios)}')
rows=[]
for day in range(1,6):
    for i in range(10):
        rows.append(dict(event=f'FIXTURE{day}',date=f'2025-01-{day:02}',score=.1,closed=0))
        rows.append(dict(event=f'FIXTURE{day}',date=f'2025-01-{day:02}',score=.9,closed=1))
risk=calibrate_risk(rows)
assert risk['train_events']==3 and risk['test_events']==2 and risk['holdout_auc']==1
assert risk['holdout_brier']<risk['baseline_brier']
assert risk['train_n']==60 and risk['test_n']==40
# Date holdout: known artificial scale factor.
journeys=[{'date':f'2025-01-{d:02}','baseline_eta_min':5.,'observed_minutes':10.} for d in range(1,21)]
eta=calibrate_eta(journeys)
assert eta['factor']==2 and eta['calibrated']['MAE']==0 and eta['baseline']['MAE']==5
for fn,arg in [(calibrate_risk,rows[:1]),(calibrate_eta,journeys[:2])]:
    try:fn(arg);raise AssertionError('insufficient data accepted')
    except ValueError:pass
e=next(iter(g.edges))
good=(RISK_TEMPLATE+f'FIXTURE1,2025-01-01,Merkez,Deprem,3,37.762,30.555,{e.id},1\r\n').encode()
assert len(read_road_observations(good,g,'Merkez'))==1
try:read_road_observations(good+good.splitlines()[1]+b'\n',g,'Merkez');raise AssertionError('duplicate accepted')
except ValueError:pass
print('PASS chronological event holdout, fixture ETA scaling, insufficient-input and duplicate rejection tests')
