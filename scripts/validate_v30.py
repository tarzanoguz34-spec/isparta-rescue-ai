"""Validate actual district graphs with the application's own graph functions."""
import ast
import math
import os
from pathlib import Path
from datetime import datetime
from typing import Any
import networkx as nx
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import graph_model as gm
import osmnx as ox

ROOT = Path(__file__).resolve().parents[1]
tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
names = {"haversine_m", "_load_graph", "route_length", "model_edge_seconds", "estimate_eta", "response_route"}
nodes = []
for node in tree.body:
    if isinstance(node, ast.FunctionDef) and node.name in names:
        node.decorator_list = []
        nodes.append(node)
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "DISTRICTS" for t in node.targets):
        nodes.append(node)
env = dict(globals(), __file__=str(ROOT / "app.py"))
exec(compile(ast.Module(body=nodes, type_ignores=[]), "app.py", "exec"), env)
ox.settings.requests_timeout = 45
ox.settings.use_cache = True

def test_route():
    g = nx.MultiDiGraph()
    g.add_edge(1, 2, length=100, highway="residential")
    g.add_edge(2, 3, length=100, highway="residential")
    g.add_edge(1, 3, length=180, highway="service")
    assert env["response_route"](g, 1, 3, "Araç", 1, None, None) == [1, 2, 3]
    assert env["route_length"](g, [1, 2, 3]) == 200
    g.remove_edge(2, 3, 0)
    assert env["response_route"](g, 1, 3, "Araç", 1, None, None) == [1, 3]
    g.remove_edge(1, 3, 0)
    try:
        env["response_route"](g, 1, 3, "Araç", 1, None, None)
    except nx.NetworkXNoPath:
        pass
    else:
        raise AssertionError("Disconnected route incorrectly accepted")
    print("PASS: weighted Dijkstra and closures")

def test_district(slug, mode):
    name, (_, lat, lon) = next((n, d) for n, d in env["DISTRICTS"].items() if d[0] == slug)
    g = env["_load_graph"](mode, 5000, slug, (lat, lon))
    assert isinstance(g, nx.MultiDiGraph) and g.number_of_edges() > 0
    for u, v, d in g.edges(data=True):
        assert math.isfinite(float(d["length"])) and float(d["length"]) >= 0
    u, v = next((u, v) for u, v in g.edges() if u != v)
    transport = "Araç" if mode == "drive" else "Yaya"
    route = env["response_route"](g, u, v, transport, 1, None, None)
    assert route[0] == u and route[-1] == v
    assert env["estimate_eta"](g, route, transport, 1) >= 0
    print(f"PASS: {name} {mode}: {g.number_of_nodes()} nodes, {g.number_of_edges()} edges; {g.graph.get('rescue_data_source')}")

if __name__ == "__main__":
    test_route()
    if os.environ.get("DISTRICT"):
        test_district(os.environ["DISTRICT"], os.environ["MODE"])

