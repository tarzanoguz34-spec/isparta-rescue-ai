"""Shared directed multigraph model. Educational parameters, not field predictions."""
from __future__ import annotations
from heapq import heappop, heappush
from itertools import count
from math import asin, cos, isfinite, radians, sin, sqrt, ceil

DEFAULT_ALPHA = 4.0
SPEEDS = {"motorway": 60, "trunk": 60, "primary": 50, "secondary": 40,
          "tertiary": 30, "residential": 25, "living_street": 15, "service": 15,
          "unclassified": 25}

class NoRoute(ValueError):
    pass

class Route(list):
    """Node path plus exact chosen parallel-edge keys, for all outputs."""
    def __init__(self, nodes, edge_keys=()):
        super().__init__(nodes)
        self.edge_keys = tuple(edge_keys)
        if len(self.edge_keys) != max(0, len(self)-1):
            raise ValueError("Route edge-key count mismatch")

def distance_m(a, b):
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2
    return 2 * 6371000 * asin(sqrt(min(1.0, max(0.0, h))))

def node_point(graph, node):
    d = graph.nodes[node]
    return float(d["y"]), float(d["x"])

def edge_points(graph, u, v, data):
    a, b = node_point(graph, u), node_point(graph, v)
    geom = data.get("geometry")
    if getattr(geom, "geom_type", None) == "LineString":
        points = [(float(y), float(x)) for x, y in geom.coords]
        if points and distance_m(points[0], a) > distance_m(points[-1], a):
            points.reverse()
        points = [a] + points + [b]
    else:
        points = [a, b]
    return [p for i,p in enumerate(points) if not i or p != points[i-1]]

def exposure(graph, u, v, data, incident, profile):
    """Length-weighted radial exposure sampled along actual edge geometry."""
    if incident is None or profile is None:
        return 0.0
    radius = float(profile["radius"])
    if radius <= 0:
        raise ValueError("Radius must be positive")
    points = edge_points(graph, u, v, data)
    weighted = total = 0.0
    for a,b in zip(points, points[1:]):
        length = distance_m(a,b)
        if length <= 0:
            continue
        # Triangle inequality: entire segment lies outside the radius.
        if min(distance_m(a,incident),distance_m(b,incident)) >= radius+length:
            total += length
            continue
        n = min(64, max(1, ceil(length / 150.0)))
        step = length/n
        for i in range(n):
            f = (i+.5)/n
            p = (a[0]+(b[0]-a[0])*f, a[1]+(b[1]-a[1])*f)
            weighted += step*max(0., 1.-distance_m(p,incident)/radius)
        total += length
    return weighted/total if total else max(0., 1.-distance_m(points[0],incident)/radius)

def edge_values(graph, u, v, data, mode, traffic_factor, incident=None, profile=None):
    length = float(data["length"])
    if not isfinite(length) or length < 0:
        raise ValueError("Invalid edge length")
    highway = data.get("highway", "residential")
    if not isinstance(highway, (list, tuple)):
        highway = [highway]
    walk = mode == "Yaya"
    speed = 4.5 if walk else min((SPEEDS.get(str(h),25) for h in highway), default=25)
    factor = 1.0 if walk else float(traffic_factor)
    if not isfinite(factor) or factor <= 0:
        raise ValueError("Invalid traffic factor")
    exp = exposure(graph,u,v,data,incident,profile)
    risk = exp*float(profile["risk"]) if profile is not None else 0.
    delay = 1+exp*float(profile["delay"]) if profile is not None else 1.
    return length, length/(speed/3.6)*factor*delay, length*risk

def cost(values, objective, alpha=DEFAULT_ALPHA):
    if objective == "distance":
        return values[0]
    if objective == "time":
        return values[1]
    if objective == "risk":
        if not isfinite(alpha) or alpha < 0:
            raise ValueError("Risk weight must be nonnegative")
        return values[0] + alpha*values[2]
    raise ValueError("Unknown route objective")

def shortest_route(graph, start, target, mode="Araç", factor=1.0, incident=None,
                   profile=None, objective="time", alpha=DEFAULT_ALPHA, cache=None):
    """Dijkstra over individual directed edges; exact predecessor edge retained."""
    if start not in graph or target not in graph:
        raise NoRoute("Missing start or target node")
    if start == target:
        return Route([start])
    serial = count()
    queue = [(0., next(serial), start)]
    dist = {start: 0.}
    parent = {}
    while queue:
        d, _, u = heappop(queue)
        if d != dist[u]:
            continue
        if u == target:
            nodes, keys = [u], []
            while u != start:
                u, key = parent[u]
                nodes.append(u); keys.append(key)
            return Route(reversed(nodes), reversed(keys))
        for v, edges in graph.adj[u].items():
            for key, data in edges.items():
                if objective == "distance":
                    w = float(data["length"])
                else:
                    identity=(u,v,key)
                    if cache is not None:
                        if identity not in cache:
                            cache[identity]=edge_values(graph,u,v,data,mode,factor,incident,profile)
                        vals=cache[identity]
                    else:
                        vals=edge_values(graph,u,v,data,mode,factor,incident,profile)
                    w = cost(vals, objective, alpha)
                if not isfinite(w) or w < 0:
                    raise ValueError("Dijkstra requires nonnegative finite weights")
                nd = d + w
                if nd < dist.get(v, float("inf")):
                    dist[v] = nd; parent[v] = (u,key)
                    heappush(queue,(nd,next(serial),v))
    raise NoRoute("No directed route")

def from_nodes(graph, nodes, weight="length"):
    """Explicit edge-key conversion for a third-party node path."""
    nodes = list(nodes)
    keys = [min(graph.get_edge_data(u,v), key=lambda k: float(graph.get_edge_data(u,v)[k][weight]))
            for u,v in zip(nodes,nodes[1:])]
    return Route(nodes, keys)

def route_edges(graph, route):
    keys = getattr(route,"edge_keys",None)
    for i,(u,v) in enumerate(zip(route,route[1:])):
        edges = graph.get_edge_data(u,v)
        key = keys[i] if keys is not None else min(edges, key=lambda k: float(edges[k]["length"]))
        yield u,v,key,edges[key]

def length_m(graph, route):
    return sum(float(data["length"]) for _,_,_,data in route_edges(graph,route))

def coordinates(graph, route):
    if not route:
        return []
    points = [node_point(graph,route[0])]
    for u,v,_,data in route_edges(graph,route):
        for p in edge_points(graph,u,v,data):
            if points[-1] != p:
                points.append(p)
    return points

def metrics(graph, route, mode="Araç", factor=1., incident=None, profile=None):
    totals = [0.,0.,0.]
    for u,v,_,data in route_edges(graph,route):
        for i,value in enumerate(edge_values(graph,u,v,data,mode,factor,incident,profile)):
            totals[i] += value
    return totals

def scaled_profile(base, severity):
    if severity not in range(1,6):
        raise ValueError("Severity must be 1–5")
    f = .4+.2*severity
    return {**base, "radius": round(base["radius"]*f), "risk": min(1.,base["risk"]*f),
            "delay": base["delay"]*f}
