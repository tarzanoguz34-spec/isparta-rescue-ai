"""Repeatable scenario measurements on the supplied, unchanged OSM topology.

No result is hardcoded. All locations and teams must be documented model inputs.
"""
from __future__ import annotations
import time
import graph_model as gm

def _evaluate(graph, start_nodes, target, mode, factor, point, profile, alpha):
    fast, short = [], []
    cache={}
    for name, start in start_nodes:
        try:
            route = gm.shortest_route(graph,start,target,mode,factor,point,profile,"time",alpha,cache)
            vals = gm.metrics(graph,route,mode,factor,point,profile)
            fast.append((vals[1],name,route,vals))
            route = gm.shortest_route(graph,start,target,mode,factor,point,profile,"distance",alpha)
            vals = gm.metrics(graph,route,mode,factor,point,profile)
            short.append((vals[0],name,route,vals))
        except gm.NoRoute:
            continue
    best_fast = min(fast,key=lambda v:(v[0],v[1])) if fast else None
    best_short = min(short,key=lambda v:(v[0],v[1])) if short else None
    risk = None
    if best_fast:
        try:
            route=gm.shortest_route(graph,best_fast[2][0],target,mode,factor,point,profile,"risk",alpha,cache)
            risk=gm.metrics(graph,route,mode,factor,point,profile)
        except gm.NoRoute:
            pass
    return fast,best_fast,best_short,risk

def run(graph, starts, points, base_profile, mode, factor, alpha, close_graph,
        team_total, district, hazard, severities=(1,2,3,4,5), progress=None):
    """Compare matched open/closed cases; each row is one measured scenario."""
    results=[]
    severities=tuple(severities)
    total=len(points)*len(severities)*2
    if not total or not team_total or not starts:
        raise ValueError("At least one valid starting node and target is required")
    if not 0 < len(points) <= 3:
        raise ValueError("One to three targets are supported")
    source=graph.graph.get("rescue_data_source","OpenStreetMap / GraphML")
    stamp=graph.graph.get("rescue_snapshot_timestamp","unknown")
    for point,target in points:
        for severity in severities:
            profile=gm.scaled_profile(base_profile,severity)
            for apply in (False,True):
                t0=time.perf_counter()
                active,closed=close_graph(graph,point,profile,severity) if apply else (graph,[])
                reachable,fast,short,risk=_evaluate(active,starts,target,mode,factor,point,profile,alpha)
                row={
                    "İlçe":district,"Afet":hazard,"Şiddet":severity,"Kapanma":"Açık" if apply else "Kapalı",
                    "Hedef düğümü":str(target),"Enlem":point[0],"Boylam":point[1],
                    "Ekip sayısı":team_total,"Ağa bağlanan ekip":len(starts),"Ulaşabilen ekip":len(reachable),
                    "Erişim (%)":100*len(reachable)/team_total,
                    "Temel kenar":graph.number_of_edges(),"Aktif kenar":active.number_of_edges(),
                    "Kapanan yönlü kenar":len(closed),
                    "Kapanan düğüm çifti":len({frozenset((d["u"],d["v"])) for d in closed}),
                    "En hızlı ekip":fast[1] if fast else None,
                    "En hızlı ETA (dk)":fast[0]/60 if fast else None,
                    "En hızlı mesafe (m)":fast[3][0] if fast else None,
                    "En kısa ekip":short[1] if short else None,
                    "En kısa mesafe (m)":short[0] if short else None,
                    "En kısa rotanın ETA (dk)":short[3][1]/60 if short else None,
                    "Model süre kazancı (dk)":(short[3][1]-fast[0])/60 if fast and short else None,
                    "Risk ağırlıklı rota (m)":risk[0] if risk else None,
                    "Risk rotası ETA (dk)":risk[1]/60 if risk else None,
                    "Risk rotası ortalama risk":risk[2]/risk[0] if risk and risk[0] else None,
                    "Risk katsayısı":alpha,"Ulaşım":mode,"Trafik katsayısı":factor,
                    "Veri kaynağı":source,"Veri tarihi":stamp,"Model sürümü":"V33",
                }
                row["Hesaplama (ms)"]=(time.perf_counter()-t0)*1000
                results.append(row)
                if progress: progress(len(results)/total)
    return results

def critical_edges(graph, starts, target, primary_route, mode, factor, point, profile, limit=5):
    """Single directed edge removal on the current recommended route only."""
    rows=[]
    before=sum(1 for _,node in starts if _reachable(graph,node,target,mode,factor,point,profile))
    edges=sorted(gm.route_edges(graph,primary_route),key=lambda e:float(e[3]["length"]),reverse=True)[:limit]
    for u,v,key,data in edges:
        temp=graph.copy()
        temp.remove_edge(u,v,key)
        after=0; etas=[]
        for _,node in starts:
            try:
                r=gm.shortest_route(temp,node,target,mode,factor,point,profile)
                etas.append(gm.metrics(temp,r,mode,factor,point,profile)[1]/60); after+=1
            except gm.NoRoute: pass
        rows.append({"Başlangıç":str(u),"Bitiş":str(v),"Kenar anahtarı":str(key),
                     "Uzunluk (m)":float(data["length"]),"Önce erişen":before,"Sonra erişen":after,
                     "Erişim kaybı":before-after,"En iyi yeni ETA (dk)":min(etas) if etas else None})
    return rows

def _reachable(graph,start,target,mode,factor,point,profile):
    try: gm.shortest_route(graph,start,target,mode,factor,point,profile); return True
    except gm.NoRoute: return False
