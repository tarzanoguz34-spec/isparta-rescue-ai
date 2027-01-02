"""ISPARTA RESCUE AI — V36 Geographic Intelligence Command Center."""
from pathlib import Path
import streamlit as st
# Keep full V34 features available without rewriting or losing the older research tools.
if st.query_params.get('legacy') == '1':
    import runpy
    runpy.run_path(str(Path(__file__).with_name('legacy_v34.py')),run_name='__main__')
    st.stop()

import io, json, math, urllib.parse, urllib.request
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit.components.v1 as components
import folium
from folium.plugins import TimestampedGeoJson
from command_model import DISTRICTS, REGIONS, hav, model_graph, load_graphml, compare, costs, route, mc, wilson, local_grade_cost
from facility_query import query_facilities, FacilityQueryError
from field_validation import registry, TEMPLATE, read_measurements, evaluate, metrics
from risk_validation import RISK_TEMPLATE, read_road_observations, calibrate_risk, calibrate_eta
from datetime import datetime,timedelta,timezone

st.set_page_config(page_title="ISPARTA RESCUE AI | V36",page_icon="🧭",layout="wide",initial_sidebar_state="collapsed")
st.markdown("""<style>
.stApp{background:#07111f;color:#e8f2ff}
[data-testid="stSidebar"]{background:#0c1a2b;border-right:1px solid #233d54}
[data-testid="stHeader"]{background:#07111f}
.block-container{max-width:1450px;padding-top:2rem;padding-bottom:2rem}
[data-testid="stMetric"]{background:#0e2135;border:1px solid #244359;border-radius:12px;padding:15px;min-width:0}
[data-testid="stMetricValue"]{color:#49e0d3;font-size:1.65rem}
h1,h2,h3{letter-spacing:-.025em;color:#eff9ff!important} [data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p{color:#b6c9d9!important}
div.stButton>button,div.stDownloadButton>button{border-color:#29bcb1;color:#d8fffa;background:#102c3b}
@media(max-width:680px){.block-container{padding-top:1.4rem;padding-left:1rem;padding-right:1rem}.stApp h1{font-size:1.6rem}}
</style>""",unsafe_allow_html=True)
@st.cache_resource(show_spinner=False,max_entries=3)
def get_graph(district,mode):
    if mode=='Model laboratuvarı':return model_graph()
    slug=DISTRICTS[district][0]
    return load_graphml(Path(__file__).resolve().parent/'data'/f'{slug}_drive.graphml')
@st.cache_data(show_spinner=False,ttl=1800)
def facilities(lat,lon,radius):return query_facilities(lat,lon,radius=radius)
@st.cache_data(show_spinner=False,ttl=86400)
def terrain(lat,lon):
    # Public Open-Meteo Elevation API; no fabricated fallback.
    lats=np.linspace(lat-.025,lat+.025,7);lons=np.linspace(lon-.025,lon+.025,7)
    X,Y=np.meshgrid(lons,lats)
    q=urllib.parse.urlencode({'latitude':','.join(f'{x:.6f}' for x in Y.ravel()),'longitude':','.join(f'{x:.6f}' for x in X.ravel())})
    with urllib.request.urlopen('https://api.open-meteo.com/v1/elevation?'+q,timeout=12) as res:
        z=np.array(json.load(res)['elevation'],dtype=float).reshape(X.shape)
    if not np.isfinite(z).all():raise ValueError('Eksik yükseklik')
    dy=hav((lats[0],lon),(lats[1],lon));dx=hav((lat,lons[0]),(lat,lons[1]))
    gy,gx=np.gradient(z,dy,dx);slope=np.degrees(np.arctan(np.hypot(gx,gy)))
    return X,Y,z,slope
PANELS=['Ana kontrol merkezi','Coğrafi analiz','Akıllı navigasyon','Afet simülasyonu','Matematik laboratuvarı','Bilimsel deneyler','Rapor merkezi','Proje hakkında']
st.sidebar.title('ISPARTA RESCUE AI')
st.sidebar.caption('V36 / Geographic Intelligence Command Center')
panel=st.sidebar.radio('Komuta paneli',PANELS,label_visibility='collapsed')
mode=st.sidebar.radio('Veri kaynağı',['OSM yol ağı','Model laboratuvarı'])
district=st.sidebar.selectbox('İlçe',list(DISTRICTS),disabled=mode=='Model laboratuvarı')
st.sidebar.markdown('[V34 kapsamlı operasyon modülü ↗](?legacy=1&page=home)')
st.sidebar.caption('13 ilçe: Merkez ve 12 çevre ilçe. Gerçek yol verisi; risk ve ekipler modeldir.')
with st.sidebar.expander('Gelişmiş senaryo ayarları'):
    kind=st.selectbox('Afet türü',['Deprem','Sel / Taşkın','Heyelan / Eğim'])
    severity=st.slider('Model şiddeti (1–5)',1,5,3)
    alpha=st.slider('Mesafe ağırlığı α',0.,2.,.35,.05)
    beta=st.slider('Süre ağırlığı β',0.,2.,.40,.05)
    gamma=st.slider('Risk ağırlığı γ',0.,3.,.55,.05)
params=dict(kind=kind,severity=severity,alpha=alpha,beta=beta,gamma=gamma)
st.title('ISPARTA RESCUE AI')
st.caption('GEOGRAPHIC INTELLIGENCE COMMAND CENTER / V36')
st.warning('Eğitim amaçlı afet simülasyonu. Gerçek olay takibi, resmi rota veya 112 sevk sistemi değildir.',icon='⚠️')
try: g=get_graph(district,mode)
except Exception as e:
    st.error(f'Yol ağı yüklenemedi: {type(e).__name__}. Veri uydurulmadı; model laboratuvarını seçebilirsiniz.')
    st.stop()
slug,lat,lon=DISTRICTS['Merkez' if mode=='Model laboratuvarı' else district]
st.caption(f'Kaynak: {g.source} | {len(g.nodes):,} düğüm · {len(g.edges):,} yönlü kenar')
with st.sidebar.expander('Başlangıç ve olay noktası'):
    if mode=='Model laboratuvarı':
        start=st.selectbox('Varsayımsal ekip',list(g.nodes),index=3)
        goal=st.selectbox('Olay düğümü',list(g.nodes),index=9)
        starts=['M1','M2','M3','M4']
    else:
        target_lat=st.number_input('Olay enlemi',value=lat,format='%.5f',key='lat_'+slug)
        target_lon=st.number_input('Olay boylamı',value=lon,format='%.5f',key='lon_'+slug)
        goal,snap=g.nearest((target_lat,target_lon))
        st.caption(f'Olay noktası ağdan {snap:.0f} m uzakta')
        if snap>300:
            st.error('Olay noktası yoldan 300 m’den uzak.')
            st.stop()
        starts=list(dict.fromkeys(g.nearest((lat+a,lon+b))[0] for a,b in [(-.009,-.010),(.009,-.010),(-.009,.010),(.009,.010)] if g.nearest((lat+a,lon+b))[1]<=1000))
        if not starts:starts=[goal]
        start=st.selectbox('Varsayımsal ekip düğümü',starts,format_func=lambda n:f'Ekip {starts.index(n)+1} / {n}')
    st.caption('Ekip noktaları varsayımsaldır; kurum konumu veya hazır ekip anlamına gelmez.')
with st.sidebar.expander('Yol kapanması'):
    close_count=st.slider('Modelde kapanacak yönlü kenar',0, min(20,len(g.edges)),0)
    close_seed=st.number_input('Kapanma tohumu',value=2026,min_value=0,step=1)
import random
closed=set(random.Random(close_seed).sample([e.id for e in g.edges],close_count))
results=compare(g,start,goal,params,closed)
weighted=costs(g,goal,closed=closed,**params)
teams=[(n,route(g,weighted,n,goal,'astar')) for n in starts]
reachable=[(n,r) for n,r in teams if r['found']]
recommended=min(reachable,key=lambda x:x[1]['eta']) if reachable else None
labels={'distance':'En kısa mesafe','dijkstra':'Risk ağırlıklı Dijkstra','astar':'Risk ağırlıklı A*'}
color={'distance':'#4aa8ff','dijkstra':'#ffc857','astar':'#37e5b7'}
a=results['astar']; d=results['dijkstra']; s=results['distance']
equal=a['found']==d['found'] and (not a['found'] or math.isclose(a['cost'],d['cost'],rel_tol=1e-9,abs_tol=1e-9))
fmt=lambda v,unit='':f'{v:,.2f}{unit}' if v is not None else 'Ulaşılamaz'
def rows():
    return pd.DataFrame([{'Algoritma':labels[k],'Durum':'Ulaşılabilir' if v['found'] else 'Rota yok','Mesafe (m)':v['distance'],'ETA (dk)':v['eta'],'Risk yükü (m)':v['risk_m'],'Maliyet':v['cost'],'Açılan düğüm':v['expanded']} for k,v in results.items()])
def chart(fig):
    fig.update_layout(template='plotly_dark',paper_bgcolor='#0e2135',plot_bgcolor='#0e2135',margin=dict(l=15,r=15,t=28,b=20),font=dict(color='#d8e8f3'))
    st.plotly_chart(fig,use_container_width=True)
with st.sidebar.expander('Kritik yol analizi'):
    enable_critical = st.checkbox('Seçili rotada kapanma etkisini hesapla', value=False)
critical_result = None
if enable_critical:
    from critical_roads import critical_roads
    if len(a['edges']) <= 80 and len(g.edges) <= 30000:
        with st.spinner('Kritik bağlantılar hesaplanıyor...'):
            critical_result = critical_roads(g, start, goal, params, closed)
        st.sidebar.caption('Tek yönlü kenar kapanması; gerçek hasar tahmini değildir.')
    else:
        st.sidebar.warning('Analiz sınırı: 80 rota kenarı ve 30.000 ağ kenarı.')
def make_map(animate=False):
    # OSM tiles do not require a CARTO API key. Local road geometry remains visible even if tiles fail.
    m=folium.Map(location=g.nodes[goal],zoom_start=13,tiles='OpenStreetMap' if mode=='OSM yol ağı' else None,control_scale=True)
    if mode=='OSM yol ağı':
        # A bounded preview of actual cached road shapes near the selected route.
        coords=[g.nodes[start],g.nodes[goal]]
        for r in results.values():
            for e in r['edges']:coords.extend(e.geometry)
        lo_lat=min(p[0] for p in coords)-.008;hi_lat=max(p[0] for p in coords)+.008
        lo_lon=min(p[1] for p in coords)-.008;hi_lon=max(p[1] for p in coords)+.008
        geom=[];seen=set()
        for e in g.edges:
            p=g.nodes[e.u];q=g.nodes[e.v]
            if not (lo_lat<=p[0]<=hi_lat and lo_lon<=p[1]<=hi_lon or lo_lat<=q[0]<=hi_lat and lo_lon<=q[1]<=hi_lon):continue
            key=tuple(sorted((e.u,e.v)))
            if key in seen:continue
            seen.add(key);geom.append([[x[1],x[0]] for x in e.geometry])
            if len(geom)>=3000:break
        if geom:
            layer=folium.FeatureGroup(name='Kayıtlı OSM yol geometrileri (yerel önizleme)')
            folium.GeoJson({'type':'Feature','geometry':{'type':'MultiLineString','coordinates':geom},'properties':{}},style_function=lambda _: {'color':'#45647d','weight':1.4,'opacity':.65}).add_to(layer)
            layer.add_to(m)
    else:
        folium.GeoJson({'type':'Feature','geometry':{'type':'MultiLineString','coordinates':[[[x[1],x[0]] for x in e.geometry] for e in g.edges]},'properties':{}},name='Temsili model grafı',style_function=lambda _: {'color':'#45647d','weight':2,'opacity':.8}).add_to(m)
    for e in g.edges:
        if e.id in closed:folium.PolyLine(e.geometry,color='#ff647c',weight=4,opacity=.8,tooltip='Model kapalı yön').add_to(m)
    # Real route geometry stays directed and retains the chosen parallel edge.
    for k in ['distance','dijkstra','astar']:
        r=results[k]
        if r['found']:
            group=folium.FeatureGroup(name=labels[k])
            for e in r['edges']:folium.PolyLine(e.geometry,color=color[k],weight=7 if k=='distance' else 4,opacity=.85,dash_array='7 8' if k=='distance' else None).add_to(group)
            group.add_to(m)
    folium.CircleMarker(g.nodes[goal],radius=9,color='#ff647c',fill=True,tooltip='Olay düğümü').add_to(m)
    for i,n in enumerate(starts):folium.CircleMarker(g.nodes[n],radius=6,color='#e8f2ff',fill=True,tooltip=f'Varsayımsal ekip {i+1}').add_to(m)
    if animate and a['found']:
        coords=[]
        for e in a['edges']:coords.extend(e.geometry)
        if not coords:coords=[g.nodes[goal]]
        if len(coords)>120:coords=[coords[round(i*(len(coords)-1)/119)] for i in range(120)]
        base=datetime(2026,1,1,tzinfo=timezone.utc)
        feats=[{'type':'Feature','geometry':{'type':'Point','coordinates':[p[1],p[0]]},'properties':{'times':[(base+timedelta(seconds=i)).isoformat()],'icon':'circle','iconstyle':{'fillColor':'#37e5b7','fillOpacity':1,'radius':8,'stroke':True},'popup':'Hedefe ulaştı (model)' if i==len(coords)-1 else 'Varsayımsal ekip ilerliyor'}} for i,p in enumerate(coords)]
        TimestampedGeoJson({'type':'FeatureCollection','features':feats},period='PT1S',duration='PT1S',transition_time=150,auto_play=True,loop=False,add_last_point=True).add_to(m)
    if critical_result:
        layer = folium.FeatureGroup(name='Kritik bağlantılar (model)')
        for item in critical_result['roads']:
            delta = item['cost_increase']
            if delta is None or delta > 1e-9:
                tip = 'Alternatif yok' if delta is None else f'Maliyet artışı: {delta:.3f}'
                folium.PolyLine(item['geometry'], color='#ff334f' if delta is None else '#ff9933', weight=8, opacity=.85, tooltip=tip).add_to(layer)
        layer.add_to(m)
    folium.LayerControl().add_to(m)
    positions=[g.nodes[start],g.nodes[goal]]
    if len(set(positions))>1:m.fit_bounds(positions)
    return m
def show_map(animate=False):components.html(make_map(animate).get_root().render(),height=510)
def display_summary():
    c=st.columns(4)
    c[0].metric('Erişebilen ekip',f'{len(reachable)}/{len(teams)}')
    c[1].metric('Önerilen model ETA',fmt(recommended[1]['eta'],' dk') if recommended else 'Rota yok')
    c[2].metric('Kapalı yönlü kenar',f'{len(closed)}')
    gain=(s['cost']-a['cost'])/s['cost']*100 if s['found'] and a['found'] and s['cost'] else None
    c[3].metric('Maliyet farkı',fmt(gain,'%') if gain is not None else '—')
def official_registry_panel():
    evidence=registry(); rec=evidence['records']
    ambulance=[r for r in rec if r['type']=='112 ASHİ']
    st.subheader('Resmî kurum kayıtları')
    c=st.columns(3)
    c[0].metric('112 istasyon kaydı',len(ambulance))
    c[1].metric('Kapsanan ilçe',len({r['district'] for r in ambulance}))
    c[2].metric('AFAD il müdürlüğü',len(rec)-len(ambulance))
    st.caption('İl Ambulans Servisi Başhekimliği dizini: 21.07.2026; denetim: 02.01.2027. Bunlar istasyon adları ve adres kayıtlarıdır; faal araç, ekip veya doğrulanmış GPS koordinatı değildir.')
    selection=st.radio('Resmî kayıtlar',['Seçili ilçe','Tüm il'],horizontal=True,key='register_filter')
    show=[r for r in rec if selection=='Tüm il' or r['district']==district]
    df=pd.DataFrame(show).rename(columns={'name':'Tesis','district':'İlçe','type':'Tür','address':'Adres','source':'Resmî kaynak','note':'Durum'})
    st.dataframe(df[['Tesis','İlçe','Tür','Adres','Resmî kaynak','Durum']],hide_index=True,use_container_width=True,column_config={'Resmî kaynak':st.column_config.LinkColumn('Resmî kaynak',display_text='Kaydı aç')})
    st.caption('Merkez 9 ve 10 numaralı; Sütçüler 1 ve 3 numaralı kayıtlar kendi aralarında aynı adresi bildirmektedir. Ayrı fiziksel üs sayısı çıkarılmaz. AFAD’ın yeni hizmet binasının işletmeye alınma durumu doğrulanmadı.')
    st.markdown(' · '.join([f'[112 dizini {i}]({url})' for i,url in enumerate(evidence['registry_pages'],1)])+f" · [AFAD]({evidence['afad_url']}) · [Yeni bina duyurusu]({evidence['afad_new_building_url']})")
    st.download_button('Resmî kurum dizini CSV',pd.DataFrame(rec).to_csv(index=False).encode('utf-8-sig'),'isparta_resmi_kurumlar.csv','text/csv')
    st.info('Aşağıdaki OSM sorgusu konum adaylarını ayrıca verir. Kurum kimliği ve koordinatı eşleştirilmeden resmî istasyon rotası olarak kullanılmaz.')

def field_validation_panel():
    st.subheader('Gerçek veri ile dış doğrulama')
    b=registry()['benchmark']
    c1,c2=st.columns(2)
    c1.metric('2024 yayımlanan şehir merkezi ortalaması','5 dk 10 sn')
    c2.metric('Bu oturumdaki model ETA',fmt(a['eta'],' dk'))
    st.markdown(f"**Dış kaynak:** Isparta 112 Acil Çağrı Merkezi müdürünün 30.01.2025 tarihli [DHA açıklaması]({b['source']}).")
    st.caption('İlk değer 2024 gerçek vakalarının yayımlanan toplu ortalamasıdır; ikincisi seçilen, varsayımsal model senaryosudur. Süre tanımları, olay konumları ve örnekler eşleşmez. Aradaki fark hata ölçüsü veya kalibrasyon kanıtı değildir.')
    with st.expander('2026 intikal ve çağrı ayrımı',expanded=True):
        benchmarks=registry()['benchmarks_2026']
        c1,c2,c3=st.columns(3)
        c1.metric('2026 şehir içi','7 dk 32 sn')
        c2.metric('2026 şehir içi + dışı','9 dk 48 sn')
        c3.metric('İlk görüşme → hareket','1 dk 40 sn')
        st.markdown(f"Kaynak: Isparta 112 Acil Çağrı Merkezi müdürünün [25.10.2026 tarihli açıklaması]({benchmarks[0]['source']}); intikal değerleri 1 Eylül itibarıyla.")
        st.caption('Bu üç toplulaştırılmış değer ayrı kapsamlardadır; birbirine eklenmez, 2024 ile eğilim hesabı yapılmaz. Ham vaka ve güzergâh kayıtları yayımlanmadığından model doğrulama örnekleri değildir.')
    st.markdown('**Eşleştirilmiş güvenli yolculuk ölçümleri**')
    st.write('Gerçek afet müdahale verisi bulunmadığından, izinli ve normal trafik kurallarına uygun araç yolculuklarıyla başlangıç-hedef süre tahmini ayrı sınanabilir. Sadece kamusal başlangıç/hedef konumları ve anonim ölçüm kodu girin; hasta, ihbar veya kişisel adres verisi yüklemeyin. Acil hizmetleri deney için aramayın.')
    st.download_button('Boş ölçüm şablonu CSV',TEMPLATE.encode('utf-8-sig'),'saha_olcum_sablonu.csv','text/csv')
    if mode!='OSM yol ağı':
        st.info('Rota süre doğrulaması için OSM yol ağı ve ölçülen ilçeyi seçin.');return
    upload=st.file_uploader('Ölçülen yolculuklar (CSV; dakika, ISO tarih, WGS84)',type='csv')
    confirm=st.checkbox('Ölçümler gerçek, anonim, izinli ve normal trafik koşullarında alınmıştır; sentetik veri yoktur.')
    if upload is None or not confirm:
        st.caption('Eşleştirilmiş saha verisi yüklenmedi: MAE, RMSE ve hata ortalaması hesaplanmadı.');return
    if st.button('Ölçülen yolculukları doğrula'):
        try:
            measurements=read_measurements(upload.getvalue(),district)
            with st.spinner('Açık ağda en düşük model süreleri hesaplanıyor…'):
                valid,excluded=evaluate(g,measurements)
            m=metrics(valid)
            if m:
                c=st.columns(4)
                c[0].metric('Eşleşen OD ölçümü',m['n'])
                c[1].metric('MAE',fmt(m['MAE'],' dk'))
                c[2].metric('RMSE',fmt(m['RMSE'],' dk'))
                c[3].metric('Ort. imzalı hata',fmt(m['bias'],' dk'))
                st.dataframe(pd.DataFrame(valid),hide_index=True,use_container_width=True)
                st.download_button('Doğrulama CSV',pd.DataFrame(valid).to_csv(index=False).encode('utf-8-sig'),'olcum_dogrulama.csv','text/csv')
                try:
                    cal=calibrate_eta(valid)
                    st.markdown('**İleri tarihli bağımsız sınama**')
                    st.caption(f"Eğitim {cal['train_n']} / sınama {cal['test_n']}; sınama başlangıcı: {cal['holdout_start']}. Eğitim medyan süre oranı: {cal['factor']:.3f}.")
                    st.dataframe(pd.DataFrame([{'Yöntem':'Özgün süre modeli',**cal['baseline']},{'Yöntem':'Eğitimde ölçeklenen süre',**cal['calibrated']}]),hide_index=True,use_container_width=True)
                    st.caption('Ölçek yalnızca eğitim yolculuklarından çıkarıldı. Sınama verisine uyarlanmadı; afet ve ambulans koşullarını kanıtlamaz. Canlı rota maliyetleri otomatik değiştirilmez.')
                except ValueError as e:st.info(f'Bağımsız süre kalibrasyonu henüz yapılamadı: {e}')
            else:st.warning('Kullanılabilir eşleşmiş ölçüm yok; hata oranı hesaplanmadı.')
            if excluded:st.dataframe(pd.DataFrame(excluded),hide_index=True,use_container_width=True)
            st.caption('Model: afet cezası ve kapanma olmadan, kayıtlı OSM kenar hız varsayımları ile minimum süre. Başlangıç ve hedef 100 m içinde ayrı yol düğümlerine bağlanır. Hata = model süresi − gözlem. Eşleşen başlangıç/hedefler, ölçülen güzergâhın birebir aynı olduğu anlamına gelmez. Ambulans ve afet koşulları doğrulanmış sayılmaz.')
        except (ValueError,UnicodeError) as e:st.error(str(e))

def risk_validation_panel():
    with st.expander('AFAD kanıtları ve bağımsız risk doğrulaması'):
        inv=registry()['afad_inventory']
        c1,c2=st.columns(2)
        c1.metric('İRAP maruz bölge kaydı',inv['areas'])
        c2.metric('Heyelan alanı',f"{inv['field_confirmed_landslide_areas']}/{inv['suspected_landslide_areas']}")
        st.markdown(f"[Isparta İl Afet Risk Azaltma Planı]({inv['source']}) · Tablo 1.24 ve bölüm 2.5.1.2")
        st.dataframe(pd.DataFrame([{'Afet türü':k,'Kayıt sayısı':v} for k,v in inv['types'].items()]),hide_index=True,use_container_width=True)
        st.caption('134/155: AFAD saha incelemesi sonucunda heyelan alanı olarak belirlenen yerler. Tarihsel envanter, afet türlerinin yerel önemini destekler. Yol bazında kapanma etiketi veya kapanma olasılığı sağlamaz; modele otomatik katsayı olarak aktarılmaz.')
        st.markdown('**Gözlenen yol durumlarıyla risk kalibrasyonu**')
        st.write('Yetkili veya kamuya açık kayıtlarla aynı afet olayındaki açık ve kapalı yönlü yol kenarlarını kaydedin. İleri tarihli bağımsız olaylar eğitimden ayrı kalır; monoton olasılık kalibrasyonu eğitimde öğrenilir, sınamada AUC ve Brier puanı ile değerlendirilir.')
        st.download_button('Boş yol gözlem şablonu CSV',RISK_TEMPLATE.encode('utf-8-sig'),'yol_risk_gozlem_sablonu.csv','text/csv')
        if mode!='OSM yol ağı':
            st.info('Gözlemsel doğrulama için OSM yol ağı ve ilgili ilçe gerekli.');return
        if st.button('Kenar eşleştirme tablosunu hazırla'):
            table=pd.DataFrame([{'edge_id':e.id,'from_lat':g.nodes[e.u][0],'from_lon':g.nodes[e.u][1],'to_lat':g.nodes[e.v][0],'to_lon':g.nodes[e.v][1]} for e in g.edges])
            st.download_button('OSM kenar eşleştirme CSV',table.to_csv(index=False).encode('utf-8-sig'),'osm_kenar_eslestirme.csv','text/csv')
        st.caption('Olay kodu anonim, tarih ISO biçiminde, şiddet model ölçeğinde 1–5, açık=0, kapalı=1. Kamusal koordinatlar dışında kişisel bilgi yüklemeyin. Eksik gözlem, açık yol olarak kodlanmamalıdır.')
        data=st.file_uploader('Gözlenen yol durumları (CSV)',type='csv',key='road_risk_obs')
        ok=st.checkbox('Kayıtlar gerçek, anonim, izinli ve gözlenmiş açık/kapalı yol durumlarıdır.',key='risk_obs_confirm')
        if data is None or not ok:
            st.caption('Yol bazında saha gözlemi yüklenmedi; risk katsayıları kalibre edilmiş değildir.');return
        if st.button('Risk modelini bağımsız veride sınayın'):
            try:
                results=calibrate_risk(read_road_observations(data.getvalue(),g,district))
                c1,c2,c3=st.columns(3)
                c1.metric('Sınama AUC',f"{results['holdout_auc']:.3f}")
                c2.metric('Sınama Brier',f"{results['holdout_brier']:.3f}")
                c3.metric('Sabit oran Brier',f"{results['baseline_brier']:.3f}")
                st.write(f"Eğitim: {results['train_events']} olay / {results['train_n']} kenar; sınama: {results['test_events']} olay / {results['test_n']} kenar.")
                st.caption(f"Sınama başlangıcı: {results['holdout_start']}. Kalibre eşleme p=1/(1+exp(−(a+br))); a={results['intercept']:.3f}, b={results['slope']:.3f}. Brier düşük, AUC yüksek olması tercih edilir.")
                st.download_button('Risk doğrulama özeti CSV',pd.DataFrame([results]).to_csv(index=False).encode('utf-8-sig'),'risk_dogrulama_ozeti.csv','text/csv')
                st.warning('Kalibrasyon yalnızca girilen örneklem içindir. Kapanma olasılığı ve karar ağırlığı γ farklıdır. Mevcut rota modeline otomatik uygulanmaz.')
            except (ValueError,UnicodeError) as e:st.warning(str(e))

def facility_panel():
    official_registry_panel()
    st.subheader('OSM tesisleri: AFAD, ambulans ve toplanma alanları')
    radius=st.selectbox('Sorgu yarıçapı (m)',[2000,5000,10000])
    sig=(district,g.nodes[goal],radius)
    if st.button('OSM kayıtlarını sorgula'):
        try:
            with st.spinner('OpenStreetMap kayıtları sorgulanıyor…'):
                st.session_state['v36fac']=(sig,facilities(*g.nodes[goal],radius))
        except Exception as e:
            st.session_state.pop('v36fac',None);st.error(f'OSM sorgusu başarısız: {type(e).__name__}. Boş sonuç değildir.')
    current=st.session_state.get('v36fac')
    if current and current[0]==sig:
        records,provider,timestamp=current[1]; st.caption(f'{provider} | {timestamp} | OSM kaydı, tesisin faal/uygun olduğu doğrulanmadı.')
        table=[]
        for dist,name,kind,p,typ,oid in records:
            node,snap=g.nearest(p)
            rr=route(g,weighted,node,goal,'astar') if snap<=300 else None
            table.append({'Tesis':name or 'İsimsiz OSM kaydı','Tür':kind,'OSM kimliği':f'{typ}/{oid}','Kuş uçuşu (m)':round(dist),'Ağa uzaklık (m)':round(snap),'Model ETA (dk)':rr['eta'] if rr and rr['found'] else None})
        st.dataframe(pd.DataFrame(table),use_container_width=True)
        if not table:st.info('Sorgu başarılı, uygun kayıt yok.')
def sensitivity():
    out=[]
    for gamma in np.linspace(0,3,13):
        p=dict(params,gamma=float(gamma)); r=route(g,costs(g,goal,closed=closed,**p),start,goal,'astar')
        out.append({'gamma':float(gamma),'Maliyet':r['cost'],'ETA (dk)':r['eta'],'Risk yükü (m)':r['risk_m'],'Mesafe (m)':r['distance']})
    return pd.DataFrame(out)
sig=(g.source,start,goal,tuple(params.items()),tuple(sorted(closed)))
if panel==PANELS[0]:
    st.header('Ana kontrol merkezi')
    display_summary();show_map()
    left,right=st.columns([3,2])
    with left:
        st.subheader('Algoritma karşılaştırması')
        chart(go.Figure(go.Bar(x=list(labels.values()),y=[r['cost'] for r in results.values()],marker_color=list(color.values()),name='Maliyet')))
    with right:
        st.subheader('Ekip erişilebilirliği')
        st.dataframe(pd.DataFrame([{'Ekip':f'Ekip {i+1}','ETA (dk)':r['eta'],'Maliyet':r['cost']} for i,(_,r) in enumerate(teams)]),use_container_width=True,hide_index=True)
        st.caption('Rota maliyeti ile ETA farklı ölçütlerdir; öneri erişebilen ekiplerin model ETA’sına göre yapılır.')
elif panel==PANELS[1]:
    st.header('Coğrafi analiz')
    show_map()
    st.subheader('Ölçülmüş yükseklik verisi ve eğim')
    if st.button('Gerçek yükselti örneklerini getir'):
        try:
            X,Y,Z,S=terrain(lat,lon);st.session_state['v36terrain']=(district,X,Y,Z,S)
        except Exception as e:st.error(f'Yükselti servisi yanıt vermedi: {type(e).__name__}. Sentetik sayılarla doldurulmadı.')
    data=st.session_state.get('v36terrain')
    if data and data[0]==district:
        _,X,Y,Z,S=data
        terrain_view=st.radio('Arazi görünümü',['2D yükselti ve eğim (tüm tarayıcılar)','3D arazi (WebGL)'],horizontal=True)
        stats=st.columns(3)
        stats[0].metric('En düşük örnek',f'{Z.min():.0f} m')
        stats[1].metric('En yüksek örnek',f'{Z.max():.0f} m')
        stats[2].metric('En büyük örnek eğim',f'{S.max():.1f}°')
        if terrain_view.startswith('3D'):
            chart(go.Figure(go.Surface(x=X,y=Y,z=Z,surfacecolor=S,colorscale='Turbo',colorbar=dict(title='Eğim °'))).update_layout(scene=dict(xaxis_title='Boylam',yaxis_title='Enlem',zaxis_title='Yükseklik (m)'),height=510))
        else:
            h1,h2=st.columns(2)
            with h1:
                st.markdown('**Yükselti (m)**')
                chart(go.Figure(go.Heatmap(x=X[0],y=Y[:,0],z=Z,colorscale='Viridis',colorbar=dict(title='m'))).update_layout(xaxis_title='Boylam',yaxis_title='Enlem',height=340))
            with h2:
                st.markdown('**Eğim (°)**')
                chart(go.Figure(go.Heatmap(x=X[0],y=Y[:,0],z=S,colorscale='YlOrRd',colorbar=dict(title='°'))).update_layout(xaxis_title='Boylam',yaxis_title='Enlem',height=340))
        st.caption('Open-Meteo Elevation API, 7×7 örnek; eğim sonlu farkla hesaplanır. Yüzey ara değerleri ve risk modelsel olup yol eğimi veya zemin etüdü değildir.')
        if mode=='OSM yol ağı':
            with st.expander('Deneysel yükselti ağırlıklı rota',expanded=False):
                st.write('Aynı yerel ağda yükselti farkı cezası eklenmeden ve eklenerek A* karşılaştırılır. Şebeke dışında kalan bağlantılar iki hesapta da çıkarılır; gerçek yol eğimi ve sürüş hızı ölçümü değildir.')
                lam=st.slider('Topoğrafya ağırlığı λ',0.,2.,.5,.1,key='grade_lambda')
                grade_sig=(sig,district,lam)
                if st.button('Yerel topoğrafya deneyini hesapla'):
                    base,graded,count=local_grade_cost(g,weighted,Y[:,0],X[0],Z,lam)
                    rr=[route(g,base,start,goal,'astar'),route(g,graded,start,goal,'astar'),route(g,graded,start,goal,'dijkstra')]
                    match=rr[1]['found']==rr[2]['found'] and (not rr[1]['found'] or math.isclose(rr[1]['cost'],rr[2]['cost'],rel_tol=1e-9,abs_tol=1e-9))
                    st.session_state['grade_result']=(grade_sig,count,rr,match)
                gr=st.session_state.get('grade_result')
                if gr and gr[0]==grade_sig:
                    _,count,rr,match=gr
                    st.caption(f'Yerel kapsamdaki aktif yönlü kenarlar: {count:,}. Maliyet sütunu her satırın kendi amaç fonksiyonuna aittir; ETA saha tahmini değildir.')
                    st.dataframe(pd.DataFrame([{'Yöntem':label,'Durum':'Rota bulundu' if r['found'] else 'Yerel ağda rota yok','Mesafe (m)':r['distance'],'Model maliyeti':r['cost'],'ETA (dk)':r['eta'],'Açılan düğüm':r['expanded']} for label,r in zip(('Eğim cezasız A*','Topoğrafyalı A*','Topoğrafyalı Dijkstra'),rr)]),hide_index=True,use_container_width=True)
                    st.write('A* / Dijkstra eşleşmesi: '+('Evet' if match else 'Hayır'))
                    st.latex(r'c^\prime_e=c_e+\lambda\,(d_e/1500)\min(1, |z_u-z_v|/(0.30\max(1,d_H(u,v))))')
    if mode=='OSM yol ağı':facility_panel()
    with st.expander('Resmî afet geçmişi ve veri kaynağı'):
        st.markdown('[Isparta İl Afet Risk Azaltma Planı (İRAP)](https://isparta.afad.gov.tr/kurumlar/isparta.afad/ispartairap/isparta_irap_.pdf#page=86) · [AFAD toplanma alanı bilgisi](https://isparta.afad.gov.tr/toplanma-alanlari)')
        st.dataframe(pd.DataFrame([{'İlçe':'Senirkent','Kayıt tarihi':'13.07.1995','Afet':'Taşkın (İRAP Tablo 2.2)'},{'İlçe':'Sütçüler','Kayıt tarihi':'04.11.1995','Afet':'Taşkın (İRAP Tablo 2.2)'},{'İlçe':'Aksu / Karacahisar','Kayıt tarihi':'02.03.1998','Afet':'Heyelan (İRAP geçmiş olay tablosu)'}]),hide_index=True,use_container_width=True)
        st.caption('Resmî plan geçmiş olayları belgeliyor; bu olayların kapalı yol listesi ve müdahale süreleri elimizde yoktur. Günümüz ağındaki senaryolar tarihsel olayın yeniden ölçümü değildir.')
elif panel==PANELS[2]:
    st.header('Akıllı navigasyon')
    st.dataframe(rows(),use_container_width=True,hide_index=True)
    st.caption('Mavi: en kısa mesafe; sarı: risk Dijkstra; turkuaz: risk A*. Örtüşen hatlar aynı yolu gösterebilir.')
    show_map()
    if a['found'] and st.button('Simülasyon ekibini yola çıkar'):
        show_map(True);st.info('Animasyon son karesinde model varış bildirimi görünür; gerçek sevk yapılmaz.')
    if mode=='OSM yol ağı':facility_panel()
elif panel==PANELS[3]:
    st.header('Afet simülasyonu')
    display_summary();show_map()
    baseline=compare(g,start,goal,params)
    st.dataframe(pd.DataFrame([{'Durum':'Kapanmasız ağ','ETA (dk)':baseline['astar']['eta'],'Maliyet':baseline['astar']['cost']},{'Durum':'Kapanmalı ağ','ETA (dk)':a['eta'],'Maliyet':a['cost']}]),use_container_width=True)
    st.caption('Kapanmalar yönlü kenar örneklemesidir; saha hasarı veya sokağın iki yönde kapandığı bilgisi değildir.')
elif panel==PANELS[4]:
    st.header('Matematik laboratuvarı')
    st.latex(r'C(P)=\sum_{e\in P}[\alpha d_e/1500+\beta t_e/4+\gamma r_e d_e/1500]')
    st.latex(r'h(v)=k\,d_H(v,t),\quad k=\min_{e=(u,v):d_H(u,v)>0}\frac{c_e}{d_H(u,v)}')
    st.write('Ağırlıklar negatif değildir. Haversine üçgen eşitsizliği nedeniyle h(u) ≤ c(u,v)+h(v); hedefte h=0. Bu nedenle A* ve risk Dijkstra aynı en küçük maliyeti vermelidir. Coğrafi koordinat ile kenar uzunluğu uyuşmasa bile k bunu sınırlar.')
    st.metric('Bu senaryoda A*–Dijkstra', 'Eşleşti' if equal else 'UYUŞMAZLIK')
    st.dataframe(rows(),use_container_width=True)
    st.subheader('Risk ağırlığı duyarlılığı')
    se=sensitivity();chart(go.Figure(go.Scatter(x=se['gamma'],y=se['Risk yükü (m)'],mode='lines+markers',name='Risk yükü')))
    st.dataframe(se,use_container_width=True)
elif panel==PANELS[5]:
    st.header('Bilimsel deneyler')
    st.caption('Aynı kapanmalar ve şiddet değerleri iki algoritmaya uygulanır. OSM ağında büyük deneyler zaman alabilir; model laboratuvarı hızlı ve tekrar edilebilirdir.')
    n=st.selectbox('Senaryo sayısı',[100,500,1000])
    seed=int(st.number_input('Rastgelelik tohumu',min_value=0,value=2026,step=1))
    if st.button('Monte Carlo deneyini çalıştır'):
        with st.spinner('Deney hesaplanıyor…'):st.session_state['v36mc']=(sig,n,seed,pd.DataFrame(mc(g,start,goal,params,n,seed)))
    saved=st.session_state.get('v36mc')
    if saved and saved[:3]==(sig,n,seed):
        df=saved[3]; success=int(df.reachable.sum()); lo,hi=wilson(success,n)
        c=st.columns(3);c[0].metric('Erişim başarısı',f'{success}/{n}');c[1].metric('%95 Wilson aralığı',f'%{100*lo:.1f}–%{100*hi:.1f}');c[2].metric('A*–Dijkstra eşleşmesi',f'{int(df.match.sum())}/{n}')
        chart(go.Figure([go.Histogram(x=df.distance_eta,name='Mesafe rotası',opacity=.65),go.Histogram(x=df.astar_eta,name='Risk A*',opacity=.65)]).update_layout(barmode='overlay',xaxis_title='Ulaşılan senaryoların ETA (dk)'))
        st.dataframe(df,use_container_width=True)
    else:st.caption('Bu parametrelerle deney henüz çalıştırılmadı.')
    se=sensitivity();st.subheader('Duyarlılık');st.dataframe(se,use_container_width=True)
    field_validation_panel()
    risk_validation_panel()
elif panel==PANELS[6]:
    st.header('Rapor merkezi')
    import zipfile
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    from xml.sax.saxutils import escape
    data=rows(); st.dataframe(data,use_container_width=True)
    st.download_button('Rota CSV',data.to_csv(index=False).encode('utf-8-sig'),'rota_v36.csv','text/csv')
    st.download_button('Resmî kurum dizini CSV',pd.DataFrame(registry()['records']).to_csv(index=False).encode('utf-8-sig'),'isparta_resmi_kurumlar.csv','text/csv')
    st.download_button('Saha ölçüm şablonu CSV',TEMPLATE.encode('utf-8-sig'),'saha_olcum_sablonu.csv','text/csv')
    st.download_button('Duyarlılık CSV',sensitivity().to_csv(index=False).encode('utf-8-sig'),'duyarlilik_v36.csv','text/csv')
    saved=st.session_state.get('v36mc')
    if saved and saved[0]==sig:
        st.download_button('Deney CSV',saved[3].to_csv(index=False).encode('utf-8-sig'),'deney_v36.csv','text/csv')
    st.download_button('Renkli rota haritası HTML',make_map().get_root().render(),'rota_v36.html','text/html')
    if st.button('PDF raporunu hazırla'):
        buf=io.BytesIO(); styles=getSampleStyleSheet()
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        fonts=[Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),Path(__file__).parent/'data'/'DejaVuSans.ttf']
        font=next((p for p in fonts if p.is_file()),None)
        if not font:st.error('Türkçe yazı tipi bulunamadı; CSV/HTML kullanılabilir.')
        else:
            pdfmetrics.registerFont(TTFont('V36TR',str(font)))
            for x in styles.byName.values():x.fontName='V36TR'
            story=[Paragraph('ISPARTA RESCUE AI V36 — Senaryo Raporu',styles['Title']),Paragraph(escape(g.source),styles['Normal']),Paragraph('Eğitim amaçlı model; gerçek operasyon verisi değildir.',styles['Normal']),Spacer(1,12),Paragraph(escape(str(params)),styles['Normal'])]
            tab=[['Algoritma','Mesafe (m)','ETA (dk)','Maliyet']]+[[labels[k],fmt(v['distance']),fmt(v['eta']),fmt(v['cost'])] for k,v in results.items()]
            t=Table(tab,colWidths=[155,90,90,90]);t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),'V36TR'),('FONTSIZE',(0,0),(-1,-1),9),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#15394a')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('GRID',(0,0),(-1,-1),.3,colors.grey)]));story.extend([Spacer(1,14),t,Spacer(1,12),Paragraph(f'A* ve Dijkstra maliyet eşleşmesi: {equal}',styles['Normal'])])
            if saved and saved[0]==sig:
                df=saved[3];story.append(Paragraph(f'Deney: {len(df)} senaryo; erişim: {int(df.reachable.sum())}; eşleşme: {int(df.match.sum())}; tohum: {saved[2]}.',styles['Normal']))
            # Route geometry sketch included in the PDF, with explicit educational provenance.
            from reportlab.graphics.shapes import Drawing, PolyLine, Circle, String
            pts=[p for r in results.values() for e in r['edges'] for p in e.geometry]
            if pts:
                minlat=min(p[0] for p in pts);maxlat=max(p[0] for p in pts)
                minlon=min(p[1] for p in pts);maxlon=max(p[1] for p in pts)
                def xy(p):return (20+370*(p[1]-minlon)/max(1e-9,maxlon-minlon),20+180*(p[0]-minlat)/max(1e-9,maxlat-minlat))
                draw=Drawing(420,235)
                for k,r in results.items():
                    for e in r['edges']:
                        draw.add(PolyLine([xy(p) for p in e.geometry],strokeColor=colors.HexColor(color[k]),strokeWidth=3 if k=='astar' else 2))
                for i,n in enumerate((start,goal)):
                    x,y=xy(g.nodes[n]);draw.add(Circle(x,y,5,fillColor=colors.HexColor('#ed6070' if i else '#1676bd'),strokeColor=None))
                draw.add(String(15,220,'Rota geometrisi (zemin haritası yok)',fontName='V36TR',fontSize=10));story.extend([Spacer(1,14),draw])
                story.append(Paragraph('Mavi: mesafe; sarı: Dijkstra; turkuaz: A*. Örtüşen hatlar aynı güzergâhtır.',styles['Normal']))
            SimpleDocTemplate(buf).build(story);st.session_state['v36pdf']=(sig,buf.getvalue())
    if st.session_state.get('v36pdf',(None,))[0]==sig:st.download_button('PDF indir',st.session_state['v36pdf'][1],'isparta_v36.pdf','application/pdf')
elif panel==PANELS[7]:
    st.header('Proje hakkında')
    st.write('**Ana alan: Matematik.** Amaç, yönlü ağırlıklı graf teorisiyle afet sonrası ulaşılabilirlik ve risk duyarlı rota optimizasyonunun incelenmesidir.')
    st.write('Oğuz Kağan Başaran · Mehmet Ali Çakmak')
    st.write('Merkez ve 12 çevre ilçe ayrı araç ağı seçimine sahiptir. Bölgesel 4 üs × 2 varsayımsal ekip planı:')
    st.table(pd.DataFrame([{'Merkez':hub,'İlçeler':', '.join(ds),'Model ekip':2} for hub,ds in REGIONS.items()]))
    st.markdown('[OpenStreetMap katkıcıları](https://www.openstreetmap.org/copyright) · [Open-Meteo](https://open-meteo.com/) · [Kaynak kodu](https://github.com/tarzanoguz34-spec/isparta-rescue-ai)')
    st.caption('V34 kapsamlı operasyon modülünde araç/yaya ağları, bölgesel sevk, tahliye kapasitesi ve önceki deneyler korunmuştur. V36 modeli farklı maliyet fonksiyonuyla sonuçları yeniden üretir.')
st.divider()
st.caption('ISPARTA RESCUE AI / V36 · OpenStreetMap katkıcıları · Bilimsel eğitim prototipi')
