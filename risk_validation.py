"""Chronological external validation of model risk scores using observed road states.
No observation data is bundled; the existing routing model is not changed.
"""
import csv, io, math, re
from datetime import date
from collections import defaultdict
from statistics import median
from command_model import hav

RISK_COLUMNS = ('event_id','date','district','hazard','severity','center_lat','center_lon','edge_id','closed')
RISK_TEMPLATE = ','.join(RISK_COLUMNS)+'\r\n'
HAZARDS={'Deprem':(1500,.9),'Sel / Taşkın':(1000,.95),'Heyelan / Eğim':(350,.85)}

def risk_score(g,e,center,hazard,severity):
    radius, boost=HAZARDS[hazard]
    factor=.4+.2*severity
    exposure=sum(max(0,1-hav(g.nodes[u],center)/(radius*factor)) for u in (e.u,e.v))/2
    return min(1,(e.base+boost*exposure)*factor)

def read_road_observations(data,g,district):
    if len(data)>500_000:raise ValueError('Yol gözlem CSV dosyası en fazla 500 KB.')
    reader=csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
    if tuple(reader.fieldnames or ())!=RISK_COLUMNS:raise ValueError('CSV başlıkları yol gözlem şablonuyla aynı olmalıdır.')
    edges={e.id:e for e in g.edges}; seen=set(); events={}; records=[]
    for i,row in enumerate(reader,2):
        if i>1001:raise ValueError('En fazla 1000 yol gözlemi.')
        try:
            eid=row['event_id']; dt=date.fromisoformat(row['date']); edge=row['edge_id']
            hazard=row['hazard']; sev=int(row['severity']); lat=float(row['center_lat']); lon=float(row['center_lon']); y=int(row['closed'])
            assert re.fullmatch(r'[A-Za-z0-9_-]{1,40}',eid or '') and dt<=date.today()
            assert row['district']==district and hazard in HAZARDS and 1<=sev<=5 and y in (0,1)
            assert math.isfinite(lat) and math.isfinite(lon) and 36<=lat<=39 and 29<=lon<=33
            assert edge in edges and (eid,edge) not in seen and not row.get(None)
            ctx=(dt,hazard,sev,lat,lon)
            assert eid not in events or events[eid]==ctx
            events[eid]=ctx;seen.add((eid,edge))
            records.append(dict(event=eid,date=dt.isoformat(),edge=edge,score=risk_score(g,edges[edge],(lat,lon),hazard,sev),closed=y))
        except (AssertionError,KeyError,ValueError,TypeError,OverflowError):
            raise ValueError(f'{i}. satır: olay kodu, tarih, ilçe, afet türü, şiddet, kamusal olay koordinatı, ağda geçerli kenar kimliği ve 0/1 gözlemi gerekli.') from None
    return records

def chronological_split(rows,key='date'):
    dates=sorted({x[key] for x in rows})
    if len(dates)<3:raise ValueError('En az üç farklı gözlem günü gerekli.')
    cutoff=dates[max(1,min(len(dates)-1,int(len(dates)*.7)))]
    return [r for r in rows if r[key]<cutoff],[r for r in rows if r[key]>=cutoff],cutoff

def sigmoid(x):
    return 1/(1+math.exp(-max(-60,min(60,x))))

def brier(rows,predict):
    return sum((predict(r)-r['closed'])**2 for r in rows)/len(rows)

def auc(rows):
    positives=[r['score'] for r in rows if r['closed']]
    negatives=[r['score'] for r in rows if not r['closed']]
    return sum((p>n)+.5*(p==n) for p in positives for n in negatives)/(len(positives)*len(negatives))

def calibrate_risk(rows):
    train,test,cutoff=chronological_split(rows)
    # A real event must not cross the chronological holdout.
    if {r['event'] for r in train}&{r['event'] for r in test}:raise ValueError('Aynı afet olayı eğitim ve sınama verilerine bölünemez.')
    if len({r['event'] for r in train})<3 or len({r['event'] for r in test})<2:
        raise ValueError('En az üç eğitim ve iki bağımsız sınama olayı gereklidir.')
    for part in (train,test):
        if min(sum(r['closed'] for r in part),sum(not r['closed'] for r in part))<10:
            raise ValueError('Her iki bölümde de en az 10 kapalı ve 10 açık kenar gözlemi gerekli.')
    prevalence=sum(r['closed'] for r in train)/len(train)
    # Fixed monotonic slope grid and fitted intercept: no test-label tuning.
    options=[]
    for slope in (0,1,2,4,8,16):
        lo,hi=-80.,80.
        for _ in range(60):
            mid=(lo+hi)/2
            if sum(sigmoid(mid+slope*r['score']) for r in train)/len(train)<prevalence:lo=mid
            else:hi=mid
        intercept=(lo+hi)/2
        loss=brier(train,lambda r:sigmoid(intercept+slope*r['score']))
        options.append((loss,slope,intercept))
    _,slope,intercept=min(options)
    pred=lambda r:sigmoid(intercept+slope*r['score'])
    return {'train_n':len(train),'test_n':len(test),'train_events':len({r['event'] for r in train}),
            'test_events':len({r['event'] for r in test}),'holdout_start':cutoff,
            'intercept':intercept,'slope':slope,'holdout_auc':auc(test),
            'holdout_brier':brier(test,pred),'baseline_brier':brier(test,lambda r:prevalence),
            'train_prevalence':prevalence}

def calibrate_eta(rows):
    train,test,cutoff=chronological_split(rows)
    if min(len(train),len(test))<5:raise ValueError('En az beş eğitim ve beş ileri tarihli sınama yolculuğu gerekli.')
    if any(r['baseline_eta_min']<=0 for r in rows):raise ValueError('Sıfır model süreli kayıt bulunamaz.')
    factor=median(r['observed_minutes']/r['baseline_eta_min'] for r in train)
    def score(f):
        errors=[f*r['baseline_eta_min']-r['observed_minutes'] for r in test]
        return {'MAE':sum(abs(e) for e in errors)/len(errors),'RMSE':math.sqrt(sum(e*e for e in errors)/len(errors))}
    return {'factor':factor,'train_n':len(train),'test_n':len(test),'holdout_start':cutoff,
            'baseline':score(1),'calibrated':score(factor)}
