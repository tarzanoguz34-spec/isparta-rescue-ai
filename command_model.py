"""V36: directed graph, explicit provenance, reproducible educational scenario."""
from dataclasses import dataclass
from pathlib import Path
import math, heapq, random, re, xml.etree.ElementTree as ET
from collections import defaultdict

DISTRICTS = {
"Merkez": ("isparta",37.7648,30.5566),"Aksu":("aksu",37.798,31.071),"Atabey":("atabey",37.950,30.638),"Eğirdir":("egirdir",37.874,30.850),"Gelendost":("gelendost",38.120,31.016),"Gönen":("gonen",37.956,30.511),"Keçiborlu":("keciborlu",37.942,30.302),"Senirkent":("senirkent",38.104,30.548),"Sütçüler":("sutculer",37.496,30.984),"Şarkikaraağaç":("sarkikaraagac",38.079,31.366),"Uluborlu":("uluborlu",38.086,30.450),"Yalvaç":("yalvac",38.295,31.177),"Yenişarbademli":("yenisarbademli",37.707,31.386)}
REGIONS = {"Uluborlu":("Uluborlu","Keçiborlu","Senirkent"),"Eğirdir":("Eğirdir","Atabey","Gönen"),"Yalvaç":("Yalvaç","Gelendost","Şarkikaraağaç"),"Sütçüler":("Sütçüler","Aksu","Yenişarbademli")}
def hav(a,b):
    p,q=map(math.radians,(a[0],b[0])); dp=q-p; dl=math.radians(b[1]-a[1])
    z=math.sin(dp/2)**2+math.cos(p)*math.cos(q)*math.sin(dl/2)**2
    return 12742000*math.asin(math.sqrt(max(0,min(1,z))))
@dataclass(frozen=True)
class Edge:
    id:str; u:str; v:str; d:float; t:float; geometry:tuple; base:float=0.0
@dataclass
class Graph:
    nodes:dict; edges:list; source:str
    def nearest(self,p):
        n=min(self.nodes,key=lambda n:hav(self.nodes[n],p))
        return n,hav(self.nodes[n],p)

def model_graph():
    nodes={'M1':(37.786,30.556),'M2':(37.772,30.582),'M3':(37.768,30.532),'M4':(37.752,30.558),'H1':(37.766,30.566),'H2':(37.758,30.576),'H3':(37.775,30.542),'H4':(37.782,30.552),'D1':(37.744,30.562),'T1':(37.762,30.555)}
    raw=[('M1','H4',1450,3.2,.14),('H4','H3',1280,2.9,.18),('H4','T1',2150,4.8,.20),('M3','H3',1120,2.5,.15),('H3','T1',1640,3.7,.22),('M2','H1',1520,3.4,.23),('M2','H2',1390,3.1,.34),('H1','T1',1180,2.8,.24),('H2','H1',1050,2.6,.34),('H2','D1',1780,4.5,.47),('M4','D1',1220,3.0,.39),('M4','T1',1540,3.6,.24),('D1','T1',2240,5.4,.48)]
    edges=[Edge(f'{a}>{b}',a,b,d,t,(nodes[a],nodes[b]),r) for u,v,d,t,r in raw for a,b in [(u,v),(v,u)]]
    return Graph(nodes,edges,"V35 temsili Merkez grafı (10 düğüm, 26 yönlü kenar)")

def load_graphml(path):
    root=ET.parse(path).getroot()
    ns={'g':'http://graphml.graphdrawing.org/xmlns'}
    keys={x.attrib['id']:x.attrib.get('attr.name',x.attrib['id']) for x in root.findall('g:key',ns)}
    def attrs(el):return {keys.get(x.attrib['key'],x.attrib['key']):x.text for x in el.findall('g:data',ns)}
    g=root.find('g:graph',ns)
    if g is None or g.attrib.get('edgedefault')!='directed':raise ValueError('Yönlü GraphML gerekli')
    nodes={}
    for n in g.findall('g:node',ns):
        a=attrs(n);nodes[n.attrib['id']]=(float(a['y']),float(a['x']))
    speed={'motorway':60,'trunk':60,'primary':50,'secondary':40,'tertiary':35,'residential':30,'service':15,'living_street':15}
    edges=[]
    for i,e in enumerate(g.findall('g:edge',ns)):
        u,v=e.attrib['source'],e.attrib['target'];a=attrs(e)
        try:d=float(a['length'])
        except (ValueError,KeyError,TypeError):continue
        if not math.isfinite(d) or d<=0 or u not in nodes or v not in nodes:continue
        road=a.get('highway','');k=next((k for k in speed if k in road),None);t=d/(speed.get(k,25)*1000/60)
        # OSMnx geometry is WKT lon lat. Do not create network links to fill gaps.
        coords=tuple((float(y),float(x)) for x,y in re.findall(r'(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)',a.get('geometry') or ''))
        if len(coords)<2:coords=(nodes[u],nodes[v])
        elif hav(coords[0],nodes[u])>hav(coords[-1],nodes[u]):coords=coords[::-1]
        edges.append(Edge(f'{u}>{v}:{e.attrib.get("id",i)}:{i}',u,v,d,t,coords))
    if not nodes or not edges:raise ValueError('Geçerli GraphML bulunamadı')
    return Graph(nodes,edges,f"OpenStreetMap / yerel GraphML: {Path(path).name}")

def costs(graph,target,severity=3,kind='Deprem',alpha=.35,beta=.40,gamma=.55,closed=()):
    """Cost units normalized; hazard is model, not observed damage."""
    if not 1<=severity<=5 or min(alpha,beta,gamma)<0:raise ValueError('Parametre aralığı')
    radius,boost={'Deprem':(1500,.9),'Sel / Taşkın':(1000,.95),'Heyelan / Eğim':(350,.85)}[kind]
    center=graph.nodes[target]; radius*=.4+.2*severity; factor=.4+.2*severity
    closed=set(closed); adj=defaultdict(list); scale=math.inf
    for e in graph.edges:
        if e.id in closed:continue
        # model proximity: average of endpoint exposure, not a surveyed hazard band.
        exposure=sum(max(0,1-hav(p,center)/radius) for p in (graph.nodes[e.u],graph.nodes[e.v]))/2
        r=min(1,(e.base+boost*exposure)*factor)
        t=e.t*(1+.55*(severity-1)/4+.45*r)
        c=alpha*e.d/1500+beta*t/4+gamma*r*e.d/1500
        adj[e.u].append((e,t,r,c))
        chord=hav(graph.nodes[e.u],graph.nodes[e.v])
        if chord>0:scale=min(scale,c/chord)
    return adj,0 if not math.isfinite(scale) else max(0,scale)*(1-1e-12)

def route(graph,weighted,start,goal,mode='astar'):
    adj,scale=weighted
    if start not in graph.nodes or goal not in graph.nodes:raise ValueError('Bilinmeyen düğüm')
    def h(n):return scale*hav(graph.nodes[n],graph.nodes[goal]) if mode=='astar' else 0
    best={start:0.}; prev={}; queue=[(h(start),0.,start)];expanded=0
    while queue:
        _,g,u=heapq.heappop(queue)
        if g!=best[u]:continue
        expanded+=1
        if u==goal:
            trail=[];v=u
            while v!=start:
                p,item=prev[v];trail.append(item);v=p
            trail.reverse()
            return {'found':True,'path':[start]+[i[0].v for i in trail],'edges':[i[0] for i in trail],
                    'distance':sum(i[0].d for i in trail),'eta':sum(i[1] for i in trail),
                    'risk_m':sum(i[0].d*i[2] for i in trail),'cost':sum(i[3] for i in trail),'expanded':expanded}
        for item in adj.get(u,()):
            e,t,r,c=item; step=e.d if mode=='distance' else c; ng=g+step
            if ng<best.get(e.v,math.inf):
                best[e.v]=ng;prev[e.v]=(u,item);heapq.heappush(queue,(ng+h(e.v),ng,e.v))
    return {'found':False,'path':[],'edges':[],'distance':None,'eta':None,'risk_m':None,'cost':None,'expanded':expanded}

def compare(graph,start,goal,params,closed=()):
    weighted=costs(graph,goal,closed=closed,**params)
    return {k:route(graph,weighted,start,goal,k) for k in ('distance','dijkstra','astar')}

def mc(graph,start,goal,params,n,seed=2026,max_closed=2):
    rng=random.Random(seed); ids=[e.id for e in graph.edges];rows=[]; cache={}
    for i in range(n):
        k=min(rng.choices([0,1,2],[.25,.5,.25])[0],max_closed,len(ids))
        closures=rng.sample(ids,k); p=dict(params)
        p['severity']=max(1,min(5,p['severity']+rng.choice([-1,0,0,1])))
        level=p['severity']
        if level not in cache:cache[level]=costs(graph,goal,**p)
        base,scale=cache[level]; blocked=set(closures)
        weighted=({u:[item for item in items if item[0].id not in blocked] for u,items in base.items()},scale) if blocked else (base,scale)
        r={k:route(graph,weighted,start,goal,k) for k in ('distance','dijkstra','astar')}; a,d,s=r['astar'],r['dijkstra'],r['distance']
        equal=a['found']==d['found'] and (not a['found'] or math.isclose(a['cost'],d['cost'],rel_tol=1e-9,abs_tol=1e-9))
        rows.append({'scenario':i+1,'closed':k,'severity':p['severity'],'reachable':a['found'],'distance_eta':s['eta'],'astar_eta':a['eta'],'distance_cost':s['cost'],'astar_cost':a['cost'],'distance_risk_m':s['risk_m'],'astar_risk_m':a['risk_m'],'match':equal,'dijkstra_expanded':d['expanded'],'astar_expanded':a['expanded']})
    return rows

def wilson(success,n):
    if not n:return (None,None)
    p=success/n; z=1.96; q=1+z*z/n; c=(p+z*z/(2*n))/q; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/q
    return max(0,c-h),min(1,c+h)


def local_grade_cost(graph, weighted, lats, lons, heights, weight=0.5):
    """Optional nonnegative DEM proxy cost over the grid-covered subgraph.
    Bilinear heights; never extrapolate or assume missing elevations.
    Not a measurement of road slope or vehicle speed.
    """
    if len(lats)<2 or len(lons)<2 or weight<0:raise ValueError("Yükselti örneği/ağırlığı")
    import bisect
    def z(p):
        y,x=p
        if not (lats[0]<=y<=lats[-1] and lons[0]<=x<=lons[-1]):return None
        i=max(0,min(len(lats)-2,bisect.bisect_right(lats,y)-1))
        j=max(0,min(len(lons)-2,bisect.bisect_right(lons,x)-1))
        a=(y-lats[i])/(lats[i+1]-lats[i]);b=(x-lons[j])/(lons[j+1]-lons[j])
        return (1-a)*((1-b)*heights[i][j]+b*heights[i][j+1])+a*((1-b)*heights[i+1][j]+b*heights[i+1][j+1])
    vals={n:z(p) for n,p in graph.nodes.items()}
    adj,scale=weighted
    base=defaultdict(list);graded=defaultdict(list);count=0
    for u,items in adj.items():
        for e,t,r,c in items:
            zu,zv=vals[e.u],vals[e.v]
            if zu is None or zv is None or any(not(lats[0]<=p[0]<=lats[-1] and lons[0]<=p[1]<=lons[-1]) for p in e.geometry):continue
            chord=hav(graph.nodes[e.u],graph.nodes[e.v])
            grade=min(1,abs(zv-zu)/max(1.,chord)/.30)
            penalty=weight*grade*e.d/1500
            base[u].append((e,t,r,c));graded[u].append((e,t,r,c+penalty));count+=1
    # Old lower bound remains admissible because edges are removed and costs increase.
    return (base,scale),(graded,scale),count
