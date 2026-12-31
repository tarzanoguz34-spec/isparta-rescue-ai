"""Reproduce the Aksu V33 model measurements using the actual repository GraphML."""
import ast, csv, sys, math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import graph_model as gm
import research_experiments as research
import osmnx as ox
g=ox.load_graphml(ROOT/"data"/"aksu_drive.graphml")
g.graph["rescue_data_source"]="Local GraphML: aksu_drive.graphml"
center=(37.798,31.071)
g=g.subgraph([node for node in g.nodes if gm.distance_m(center,gm.node_point(g,node))<=5000]).copy()
def nearest(p): return min(g.nodes,key=lambda n:(gm.distance_m(p,gm.node_point(g,n)),str(n)))
target=nearest(center)
starts=[(f"Ekip {i}",nearest((center[0]+a,center[1]+b))) for i,(a,b) in enumerate(((.01,0),(-.01,0),(0,.01),(0,-.01)),1)]
tree=ast.parse((ROOT/"legacy_v34.py").read_text(encoding="utf-8"))
nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ("disaster_exposure","simulate_road_closures")]
env={"gm":gm};exec(compile(ast.Module(body=nodes,type_ignores=[]),"legacy_v34.py","exec"),env)
rows=research.run(g,starts,[(gm.node_point(g,target),target)],{"radius":1500,"risk":.9,"delay":.4},"Araç",1.25,4,env["simulate_road_closures"],4,"Aksu","Deprem")
assert len(rows)==10
assert all(r["Aktif kenar"]+r["Kapanan yönlü kenar"]==g.number_of_edges() for r in rows)
assert all(r["Model süre kazancı (dk)"] is None or r["Model süre kazancı (dk)"]>=-1e-8 for r in rows)
for s in range(1,6):
    control,closed=rows[(s-1)*2:s*2]
    assert control["Kapanan yönlü kenar"]==0
    assert closed["Ulaşabilen ekip"]<=control["Ulaşabilen ekip"]
# Compare versioned, measured sample (do not compare hardware-dependent timing).
with (ROOT/"experiments"/"aksu_v33_model_measurements.csv").open(encoding="utf-8-sig",newline="") as f:
    expected=list(csv.DictReader(f))
for result,reference in zip(rows,expected):
    for k in ("Şiddet","Kapanan yönlü kenar","Ulaşabilen ekip","Temel kenar","Aktif kenar"):
        assert int(result[k])==int(reference[k]),(k,result[k],reference[k])
    if result["En hızlı ETA (dk)"] is not None:
        assert math.isclose(result["En hızlı ETA (dk)"], float(reference["En hızlı ETA (dk)"]),rel_tol=1e-8,abs_tol=1e-8)
    else: assert not reference["En hızlı ETA (dk)"]
print(f"PASS: reproducible Aksu GraphML, {len(g)} nodes, {g.number_of_edges()} directed edges, 10 matched scenarios")
for row in rows:
    print(row["Şiddet"],row["Kapanma"],row["Kapanan yönlü kenar"],row["Ulaşabilen ekip"],row["En hızlı ETA (dk)"])
