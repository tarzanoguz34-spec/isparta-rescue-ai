"""Evidence registry and independent OD journey validation; never synthetic observations."""
from pathlib import Path
from collections import defaultdict
from datetime import date
import csv, io, json, math, re
from command_model import hav, route, DISTRICTS

COLUMNS = ("measurement_id","date","district","start_lat","start_lon","end_lat","end_lon","observed_minutes")
TEMPLATE = ",".join(COLUMNS)+"\r\n"

def registry():
    return json.loads((Path(__file__).parent / "data" / "official_facilities.json").read_text(encoding="utf-8"))

def read_measurements(data, district):
    if len(data)>200_000: raise ValueError("CSV en fazla 200 KB olabilir.")
    reader=csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    if tuple(reader.fieldnames or ())!=COLUMNS: raise ValueError("CSV başlıkları şablonla aynı olmalıdır.")
    seen=set(); rows=[]
    for i,row in enumerate(reader,2):
        if i>101: raise ValueError("Bir dosyada en fazla 100 ölçüm.")
        try:
            key=row["measurement_id"]
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}",key or "") or key in seen: raise ValueError
            seen.add(key)
            dt=date.fromisoformat(row["date"])
            if dt>date.today(): raise ValueError
            if row["district"]!=district or district not in DISTRICTS: raise ValueError
            vals=[float(row[k]) for k in COLUMNS[3:]]
            if not all(math.isfinite(v) for v in vals): raise ValueError
            slat,slon,elat,elon,minutes=vals
            if not (36<=slat<=39 and 29<=slon<=33 and 36<=elat<=39 and 29<=elon<=33 and 0<minutes<=300): raise ValueError
            if row.get(None): raise ValueError
            rows.append((key,dt.isoformat(),(slat,slon),(elat,elon),minutes))
        except (ValueError,TypeError,KeyError):
            raise ValueError(f"{i}. satır: benzersiz ölçüm kodu, tarih, seçili ilçe, geçerli koordinat ve pozitif süre gerekli.") from None
    return rows

def baseline_weights(g):
    adj=defaultdict(list); k=math.inf
    for e in g.edges:
        if not math.isfinite(e.t) or e.t<=0: continue
        adj[e.u].append((e,e.t,0.,e.t))
        dist=hav(g.nodes[e.u],g.nodes[e.v])
        if dist>0: k=min(k,e.t/dist)
    return adj, max(0,k)*(1-1e-12) if math.isfinite(k) else 0.

def evaluate(g, rows):
    weighted=baseline_weights(g); accepted=[]; excluded=[]
    for key,dt,p,q,obs in rows:
        u,snap1=g.nearest(p); v,snap2=g.nearest(q)
        if max(snap1,snap2)>100 or u==v:
            excluded.append({"measurement_id":key,"reason":"Yol düğümü uzaklığı >100 m veya başlangıç ve hedef aynı düğüm"});continue
        r=route(g,weighted,u,v,"astar")
        if not r["found"]:
            excluded.append({"measurement_id":key,"reason":"Kayıtlı yönlü ağda rota bulunamadı"});continue
        pred=r["eta"]
        accepted.append(dict(measurement_id=key,date=dt,observed_minutes=obs,baseline_eta_min=pred,error_min=pred-obs,
            distance_m=r["distance"],start_snap_m=snap1,end_snap_m=snap2))
    return accepted,excluded

def metrics(rows):
    if not rows:return None
    err=[r["error_min"] for r in rows]; n=len(err)
    return {"n":n,"MAE":sum(abs(x) for x in err)/n,"RMSE":math.sqrt(sum(x*x for x in err)/n),"bias":sum(err)/n}
