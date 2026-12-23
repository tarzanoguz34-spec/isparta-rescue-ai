"""Fast dependency-free tests; actual OSM integration is covered by V30–V32 CI."""
from pathlib import Path
import sys, math
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import graph_model as gm

class Graph:
    def __init__(self):
        self.nodes={}; self.adj={}
    def __contains__(self, n):return n in self.nodes
    def add(self,u,v,key,length,highway="residential",**kwargs):
        for n in (u,v):
            self.nodes.setdefault(n,{"x":30.+n*.001,"y":37.})
            self.adj.setdefault(n,{})
        self.adj[u].setdefault(v,{})[key]={"length":length,"highway":highway,**kwargs}
    def get_edge_data(self,u,v):return self.adj[u][v]

g=Graph()
g.add(1,2,"short",100,"service")
g.add(1,2,"fast",150,"primary")
g.add(2,3,0,100)
short=gm.shortest_route(g,1,3,objective="distance")
fast=gm.shortest_route(g,1,3,objective="time")
assert short.edge_keys==("short",0)
assert fast.edge_keys==("fast",0)
assert gm.length_m(g,fast)==250
assert gm.metrics(g,fast)[1] < gm.metrics(g,short)[1]
assert gm.coordinates(g,fast)[-1]==gm.node_point(g,3)
assert gm.shortest_route(g,1,1)==[1]
try: gm.shortest_route(g,3,1)
except gm.NoRoute: pass
else: raise AssertionError("Direction ignored")
del g.adj[1][2]["fast"]
assert gm.shortest_route(g,1,3).edge_keys==("short",0)
del g.adj[1][2]["short"]
try: gm.shortest_route(g,1,3)
except gm.NoRoute: pass
else: raise AssertionError("Closed path invented")
p=gm.scaled_profile({"radius":1500,"risk":.9,"delay":.4},3)
assert p["radius"]==1500 and math.isclose(p["risk"],.9)
assert gm.scaled_profile(p,5)["risk"] <= 1
assert gm.cost((100,20,25),"risk",4)==200
print("PASS: exact parallel-edge Dijkstra, ETA, distance, geometry, direction, closures, risk and severity")
