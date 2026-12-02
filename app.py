from __future__ import annotations
from datetime import datetime
import math
import random
from typing import Any
from xml.sax.saxutils import escape
import base64
import folium
import networkx as nx
import osmnx as ox
# OSMnx bağlantı ayarları
ox.settings.requests_timeout = 120
ox.settings.use_cache = True
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium
from io import BytesIO
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)
# ------------------------------------------------------------
# ISPARTA RESCUE AI — Streamlit başlangıç sürümü
# Eğitim amaçlı simülasyondur; gerçek acil müdahale için kullanılamaz.
# ------------------------------------------------------------

st.set_page_config(
    page_title="ISPARTA RESCUE AI",
    page_icon="🚑",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# V10.1 — display-only localization; internal scenario keys remain Turkish.
import re as _i18n_re
_TRANSLATIONS = {'IŞIKKENT AİHL SPONSORLUĞUNDA': 'SPONSORED BY IŞIKKENT AİHL', 'Daha Güvenli Bir Isparta İçin...': 'For a Safer Isparta...', 'Eğitim amaçlı afet müdahale simülasyonu': 'Educational disaster response simulation', 'ISPARTA · AFET VE KURTARMA SİMÜLASYONU': 'ISPARTA · DISASTER AND RESCUE SIMULATION', 'Harita tabanlı ekip erişimi, rota optimizasyonu ve senaryo analizi': 'Map-based team access, route optimization and scenario analysis', 'Bu uygulama eğitim ve proje gösterimi için hazırlanmış bir simülasyondur. Veriler, yol durumu ve sonuçlar gerçek zamanlı doğrulanmadığından gerçek acil müdahalede kullanılmamalıdır.': 'This simulation is for education and project demonstration. Data, road conditions and results are not verified in real time and must not be used for actual emergency response.', 'Simülasyon ayarları': 'Simulation settings', 'Ekiplerin merkezden varsayımsal uzaklığı (km)': 'Assumed team distance from center (km)', 'Yol ağı indirme alanı': 'Road network area', 'Ulaşım ağı': 'Transport network', 'Haritaya tıklayarak afet noktasını değiştirebilirsin.': 'Click the map to change the incident location.', 'Varsayılan afet noktasına dön': 'Reset incident location', 'Afet senaryosu': 'Disaster scenario', 'Senaryo adı': 'Scenario name', 'Isparta afet senaryosu': 'Isparta disaster scenario', 'Afet türü': 'Disaster type', 'Deprem': 'Earthquake', 'Yangın': 'Fire', 'Sel': 'Flood', 'Heyelan': 'Landslide', 'Diğer': 'Other', 'Simülasyon afet şiddeti': 'Simulated disaster severity', 'Şiddet seviyesi:': 'Severity level:', 'Düşük': 'Low', 'Hafif': 'Mild', 'Orta': 'Moderate', 'Yüksek': 'High', 'Çok yüksek': 'Very high', 'Otomatik yol kapanma simülasyonu': 'Automatic road closure simulation', 'Eğitim amaçlı afet simülasyonu. Gerçek zamanlı tehlike verisi değildir.': 'Educational disaster simulation. Not real-time hazard data.', 'Simülasyon etki alanı': 'Simulated impact radius', 'Azami risk puanı': 'Maximum risk score', 'Azami ek gecikme': 'Maximum additional delay', 'Isparta operasyon haritası': 'Isparta operations map', 'Harita üzerinde bir noktaya tıklayarak varsayımsal afet konumunu seç.': 'Click the map to select a hypothetical incident location.', 'Senaryo özeti': 'Scenario summary', 'Kurtarma ekibi': 'Rescue teams', 'Dört ekip konumu simülasyon için varsayılmıştır.': 'Four hypothetical team locations are used in the simulation.', 'Afet noktası': 'Incident location', 'En yakın mahalle': 'Nearest neighborhood', 'Mahalle merkezine kuş uçuşu uzaklık:': 'Straight-line distance to neighborhood center:', 'Yaklaşık konum bilgisi; resmi mahalle sınırı değildir.': 'Approximate location; not an official neighborhood boundary.', 'Ekiplerin merkezden uzaklığı': 'Team distance from center', 'Ekip konumları': 'Team locations', 'Ekip ve rota analizi': 'Team and route analysis', 'Yol kapanması': 'Road closure', 'Risk analizi': 'Risk analysis', 'Ekip bölgeleri': 'Team zones', 'Alternatif ulaşım': 'Alternative transport', 'Araç': 'Vehicle', 'Yaya': 'Walking', 'Akıcı': 'Light', 'Normal': 'Normal', 'Yoğun': 'Heavy', 'Çok yoğun': 'Very heavy', 'En yakın ekibin yol ağına göre belirlenmesi': 'Nearest team by road network', 'Hesaplama, seçilen ulaşım ağı üzerinde OpenStreetMap yol verisiyle yapılır.': 'Calculations use OpenStreetMap data for the selected transport network.', 'Simülasyon trafik yoğunluğu': 'Simulated traffic intensity', 'Trafik katsayısı yaya ulaşımına uygulanmaz.': 'Traffic multiplier does not apply to walking.', 'Rota analizini çalıştır': 'Run route analysis', 'Isparta yol ağı indiriliyor... Lütfen bekleyin. İlk indirme internet bağlantısına göre zaman alabilir.': 'Loading the Isparta road network. Please wait.', 'Yol ağı alınamadı veya rota hesaplanamadı:': 'Unable to load network or calculate route:', 'İnternet bağlantısını kontrol edip yeniden deneyebilirsin. OpenStreetMap hizmeti geçici olarak yanıt vermiyor olabilir.': 'Check the connection and local road data, then try again.', 'Simülasyonda kapatılan yol bağlantısı (yönlü)': 'Simulated closed road links (directed)', 'Rotalar simüle edilen yol kapanmaları dikkate alınarak hesaplandı.': 'Routes account for simulated road closures.', 'Kapalı yol bağlantıları': 'Closed road links', 'Simüle edilen kapalı yollar haritası': 'Simulated road closures map', 'Ekip': 'Team', 'Mesafe (m)': 'Distance (m)', 'ETA (dk)': 'ETA (min)', 'Düğüm sayısı': 'Node count', 'Durum': 'Status', 'Rota bulundu': 'Route found', 'Bağlantı bulunamadı': 'No connection', 'Ekip Ulaşılabilirlik Analizi': 'Team accessibility analysis', 'Toplam ekip': 'Total teams', 'Ulaşabilen': 'Reachable', 'Ulaşamayan': 'Unreachable', 'Ulaşılabilirlik': 'Accessibility', 'KRİTİK ULAŞIM KESİNTİSİ:': 'CRITICAL ACCESS DISRUPTION:', 'Hiçbir ekip mevcut simülasyon koşullarında afet noktasına ulaşamıyor.': 'No team can reach the incident under current simulated conditions.', 'KISMİ ULAŞIM KESİNTİSİ:': 'PARTIAL ACCESS DISRUPTION:', 'ekip için rota bulunamadı.': 'teams have no route.', 'Tüm ekipler simülasyon koşullarında afet noktasına ulaşabiliyor.': 'All teams can reach the incident under simulated conditions.', 'Önerilen ekip': 'Recommended team', 'Tahmini ulaşım süresi': 'Estimated travel time', 'Trafik durumu': 'Traffic conditions', 'Simülasyonda en hızlı tahmini ulaşım:': 'Fastest estimated travel in simulation:', 'dakika': 'min', 'dk': 'min', 'ETA, hesaplanan en kısa rotanın yol türleri ve varsayımsal hızları üzerinden tahmin edilir. Canlı trafik veya gerçek müdahale süresi değildir.': 'ETA is estimated from road types and assumed speeds along the shortest route. It is not live traffic or actual response time.', 'Bu simülasyonda en kısa yol ağı mesafesi:': 'Shortest network distance in this simulation:', 'Mesafeler yol ağı uzunluğudur; trafik, ekip kapasitesi ve gerçek saha koşulları hesaba katılmaz.': 'Distances are network lengths; traffic, team capacity and actual field conditions are not included in distance calculations.', 'Profesyonel Simülasyon Raporu': 'Professional simulation report', 'PDF Raporunu Hazırla': 'Generate PDF report', 'Önce rota analizini çalıştırmalısın.': 'Run route analysis first.', 'Belirtilmemiş': 'Not specified', 'Belirlenemedi': 'Undetermined', 'AFET SİMÜLASYONU RAPORU': 'DISASTER SIMULATION REPORT', 'AFET SENARYOSU BİLGİLERİ': 'DISASTER SCENARIO DETAILS', 'Enlem': 'Latitude', 'Boylam': 'Longitude', 'Merkeze uzaklık': 'Distance to center', 'Konum doğruluğu': 'Location accuracy', 'Yaklaşık - kuş uçuşu': 'Approximate - straight line', 'Rapor tarihi': 'Report date', 'EN YAKIN EKİP ANALİZİ': 'NEAREST TEAM ANALYSIS', 'En kısa yol ağı mesafesine sahip ekip:': 'Team with shortest network distance:', 'Yol ağı mesafesi:': 'Network distance:', 'metre': 'meters', 'Rota bulunamadığı için en yakın ekip belirlenemedi.': 'No nearest team could be identified because no route was found.', 'KURTARMA EKİPLERİ ULAŞIM TABLOSU': 'RESCUE TEAM TRAVEL TABLE', 'Kurtarma Ekibi': 'Rescue team', 'TAHMİNİ MÜDAHALE SÜRESİ ANALİZİ': 'ESTIMATED RESPONSE TIME ANALYSIS', 'En düşük tahmini süreye sahip ekip:': 'Team with lowest estimated time:', 'Tahmini ulaşım:': 'Estimated travel:', 'Ulaşım türü': 'Transport mode', 'Trafik:': 'Traffic:', 'Uygulanmaz': 'Not applicable', 'Süreler varsayımsal hızlara dayanır. Gerçek müdahale süreleri değildir.': 'Times use assumed speeds, not actual response times.', 'AFET ETKİSİ VE ULAŞILABİLİRLİK': 'DISASTER IMPACT AND ACCESSIBILITY', 'Afet şiddeti': 'Disaster severity', 'Etki yarıçapı': 'Impact radius', 'Azami model risk puanı': 'Maximum model risk score', 'Otomatik yol kapanması': 'Automatic road closures', 'Aktif': 'Enabled', 'Pasif': 'Disabled', 'Kapalı yol bağlantısı (yönlü)': 'Closed road links (directed)', 'Ulaşabilen ekip': 'Reachable teams', 'Ulaşamayan ekip': 'Unreachable teams', 'Mevcut simülasyonda hiçbir ekip için afet noktasına bağlantı bulunamadı.': 'No team has a connection to the incident in this simulation.', 'ekip için bağlantı bulunamadı.': 'teams have no connection.', 'Tüm ekipler için simüle edilmiş yol ağı bağlantısı mevcut.': 'All teams have simulated network access.', 'Durum değerlendirmesi:': 'Status assessment:', 'ALTERNATİF ULAŞIM ANALİZİ': 'ALTERNATIVE TRANSPORT ANALYSIS', 'Ulaşım': 'Transport', 'Erişim': 'Access', 'Kapalı kesim': 'Closed links', 'En düşük ETA': 'Lowest ETA', 'En düşük tahmini ulaşım süresi:': 'Lowest estimated travel time:', 'KRİTİK ERİŞİM KESİNTİSİ:': 'CRITICAL ACCESS DISRUPTION:', 'Araç ve yaya ağlarında bağlantı bulunamadı.': 'No connection in vehicle or walking networks.', 'Mevcut senaryo için alternatif ulaşım analizi henüz çalıştırılmamıştır.': 'Alternative transport analysis has not been run for this scenario.', 'Hesaplama yöntemi:': 'Methodology:', 'Yerel OpenStreetMap yol ağı, varsayımsal afet risk modeli, simüle edilen yol kapanmaları ve tahmini ulaşım hızları kullanılmıştır. Ağ dışındaki erişim mesafeleri hesaplamaya dahil değildir. Risk puanları gerçek tehlike olasılığı değildir.': 'Uses local OpenStreetMap roads, a hypothetical disaster risk model, simulated closures and assumed travel speeds. Off-network access distances are excluded. Risk scores are not actual hazard probabilities.', 'ÖNEMLİ UYARI': 'IMPORTANT WARNING', 'Bu rapor yalnızca eğitim ve araştırma amaçlı bir simülasyon çıktısıdır. Gerçek afet, acil durum ve kurtarma operasyonlarında kullanılamaz. Mesafeler gerçek zamanlı trafik ve saha koşullarını yansıtmaz.': 'This report is a simulation for education and research only. It must not be used in actual disasters, emergencies or rescue operations. Distances do not reflect real-time traffic or field conditions.', 'Eğitim Projesi': 'Educational project', 'Sayfa': 'Page', 'Afet Simülasyonu Raporu': 'Disaster simulation report', 'Afet ve Kurtarma Operasyonları Simülasyonu': 'Disaster and rescue operations simulation', 'Raporlama Sistemi': 'Reporting system', 'Afet': 'Disaster', 'Simülasyon': 'Simulation', 'Profesyonel PDF raporu hazırlandı!': 'Professional PDF report generated!', 'Profesyonel PDF Raporunu İndir': 'Download professional PDF report', 'Tek bir yol kesiminin kapanması senaryosu': 'Single road segment closure scenario', 'Önce rota analizini çalıştır. Ardından seçilen ekibin rotasındaki bir yol kesimi geçici olarak kapatılarak alternatif aranır.': "Run route analysis first. A segment of the selected team's route is then temporarily closed to find an alternative.", 'Önce “Ekip ve rota analizi” sekmesinde rota hesapla.': 'Calculate routes in the Team and route analysis tab first.', 'Kapatma senaryosu için ekip': 'Team for closure scenario', 'Kapatılacak yol kesimi (rota üzerindeki sıra)': 'Road segment to close (route index)', 'Yol kapanmasını simüle et': 'Simulate road closure', 'Bu yol kesimi kapatıldığında alternatif bağlantı bulunamadı.': 'No alternative connection after closing this segment.', 'Normal rota': 'Normal route', 'Alternatif rota': 'Alternative route', 'Mesafe farkı': 'Distance difference', 'Henüz kapanma sonucu yok.': 'No closure result yet.', 'Afet Risk ve Tehlike Analizi': 'Disaster risk and hazard analysis', 'Simülasyon risk haritası': 'Simulation risk map', 'Risk puanları afet merkezine olan uzaklık ve varsayımsal senaryo parametrelerinden hesaplanır. Gerçek afet tehlikesi veya güvenli yol garantisi değildir.': 'Risk scores use distance from the incident and hypothetical scenario parameters. They do not represent actual hazards or guarantee safe passage.', 'Önce rota analizini çalıştır.': 'Run route analysis first.', 'Düşük risk': 'Low risk', 'Orta risk': 'Moderate risk', 'Yüksek risk': 'High risk', 'Çok yüksek risk': 'Very high risk', 'Kapalı yol': 'Closed road', 'Simülasyon risk katmanı': 'Simulated risk layer', 'Renkli yollar simülasyon etki alanındadır. Gri yollar modelin etki alanı dışındadır.': 'Colored roads are inside the simulated impact area. Gray roads are outside the model impact area.', 'Risk ağırlıklı alternatif rota': 'Risk-weighted alternative route', 'Mevcut simülasyon koşullarında hiçbir ekip afet noktasına ulaşamıyor.': 'No team can reach the incident under current simulated conditions.', 'Risk analizi yapılacak ekip': 'Team for risk analysis', 'Risk ağırlıklı rotayı hesapla': 'Calculate risk-weighted route', 'Risk ağırlıklı rota bulunamadı.': 'No risk-weighted route found.', 'Normal rota uzunluğu': 'Normal route length', 'Risk ağırlıklı rota uzunluğu': 'Risk-weighted route length', 'Normal rota ortalama risk puanı': 'Normal route average risk score', 'Alternatif rota ortalama risk puanı': 'Alternative route average risk score', 'Rota Optimizasyon Performansı': 'Route optimization performance', 'Risk azalması': 'Risk reduction', 'Mesafe değişimi': 'Distance change', 'Risk ağırlıklı rota, simülasyon modelinde daha düşük ortalama risk puanı sağlamaktadır.': 'The risk-weighted route has a lower average risk score in the simulation model.', 'Bu senaryoda daha düşük ortalama risk puanına sahip rota bulunamadı.': 'No route with a lower average risk score was found in this scenario.', 'Risk ağırlıklı rota': 'Risk-weighted route', 'Risk puanları varsayımsal simülasyon değerleridir. Gerçek güvenli geçiş veya müdahale garantisi değildir.': 'Risk scores are hypothetical simulation values, not guarantees of safe passage or response.', 'Ekip Koordinasyon ve Kapsama Merkezi': 'Team coordination and coverage center', 'Mekânsal görev bölgesi analizi': 'Spatial assignment zone analysis', 'Yerel Isparta yol ağı': 'Local Isparta road network', 'Yerel yol ağı': 'Local road network', 'Mahalle isimleri': 'Neighborhood names', 'Varsayımsal afet konumu': 'Hypothetical incident location', 'Kurtarma birimi': 'Rescue unit', 'Geometrik kapsama:': 'Geometric coverage:', 'Varsayımsal ekip konumu': 'Hypothetical team location', 'Bölge alanı:': 'Zone area:', 'Toplam analiz alanı': 'Total analysis area', 'Görev bölgesi': 'Assignment zones', 'KURTARMA BİRİMİ': 'RESCUE UNIT', 'Geometrik kapsama alanı': 'Geometric coverage area', 'Görev bölgeleri Voronoi yöntemiyle hesaplanan varsayımsal geometrik alanlardır. Gerçek operasyon sınırlarını veya müdahale sürelerini göstermez.': 'Assignment zones are hypothetical geometric areas calculated using Voronoi partitioning. They do not represent actual operational boundaries or response times.', 'Bölgeleme çizilemedi:': 'Unable to draw zones:', 'İlk Streamlit prototipi': 'Initial Streamlit prototype', 'Açık harita verisi:': 'Open map data:', 'Simülasyon amaçlıdır.': 'For simulation only.', 'Alternatif Ulaşım ve Erişim Merkezi': 'Alternative transport and access center', 'Çok modlu ulaşım simülasyonu': 'Multimodal transport simulation', 'Araç ve yaya yol ağları aynı afet senaryosu altında ayrı ayrı değerlendirilir.': 'Vehicle and walking networks are evaluated separately under the same disaster scenario.', 'Alternatif ulaşımı analiz et': 'Analyze alternative transport', 'Araç ve yaya yol ağları analiz ediliyor...': 'Analyzing vehicle and walking networks...', 'Alternatif ulaşım analizi başarısız:': 'Alternative transport analysis failed:', 'Araç ulaşımı': 'Vehicle travel', 'Yaya ulaşımı': 'Walking travel', 'Araç bağlantısı bulunamadı.': 'No vehicle connection found.', 'Yaya bağlantısı bulunamadı.': 'No walking connection found.', 'Karşılaştırmalı ulaşım sonuçları': 'Comparative transport results', 'Simülasyonda araç veya yaya bağlantısı bulunamadı.': 'No vehicle or walking connection found in the simulation.', 'En hızlı ekip': 'Fastest team', 'Ulaşım yöntemi': 'Transport method', 'Tahmini süre': 'Estimated time', 'Araç bağlantısı bulunamadı. Yaya ağında simüle edilmiş alternatif bağlantılar mevcut.': 'No vehicle connection found. Simulated alternative connections exist in the walking network.', 'Alternatif güzergâh haritası': 'Alternative route map', 'Haritada gösterilecek ulaşım türü': 'Transport mode to display', 'ETA değerleri en kısa ağ rotaları üzerinden hesaplanan varsayımsal sürelerdir. Araç ve yaya ağlarının geometrileri farklı olabilir. Yaya bağlantısı gerçek güvenli geçiş garantisi değildir. Ağ dışındaki erişim mesafeleri ETA hesabına dahil değildir. Bu sistem gerçek acil müdahale yönlendirmesi için kullanılmaz.': 'ETAs are hypothetical times calculated along shortest network routes. Vehicle and walking network geometries may differ. Walking access does not guarantee safe passage. Off-network distances are excluded. This system must not be used for actual emergency routing.', 'Rota yol verisi eksik.': 'Route road data is missing.'}
_I18N_PATTERN = _i18n_re.compile(r"(?<!\w)(?:" + "|".join(_i18n_re.escape(k) for k in sorted(_TRANSLATIONS, key=len, reverse=True)) + r")(?!\w)")

if "ui_language" not in st.session_state:
    st.session_state["ui_language"] = "English" if st.query_params.get("lang") == "en" else "Türkçe"

def _save_language():
    st.query_params["lang"] = "en" if st.session_state["ui_language"] == "English" else "tr"



def tr(value):
    if st.session_state.get("ui_language") != "English":
        return value
    if isinstance(value, str):
        value = value.replace("AFET YÖNETİM PANELİ", "DISASTER MANAGEMENT DASHBOARD")
        value = _I18N_PATTERN.sub(lambda m: _TRANSLATIONS[m.group()], value)
        return _i18n_re.sub(r"%(\d+(?:\.\d+)?)", r"\1%", value)
    if isinstance(value, list):
        return [tr(v) for v in value]
    if isinstance(value, tuple):
        return tuple(tr(v) for v in value)
    if isinstance(value, pd.DataFrame):
        return value.copy().apply(lambda column: column.map(tr)).rename(columns=tr)
    return value

# Redesigned interface — original simulation engine retained.
english = st.session_state.get("ui_language") == "English"
def ui(turkish, english_text):
    return english_text if english else turkish

st.markdown("""
<style>
.stApp {background: radial-gradient(ellipse at 85% 0%, #123e47 0%, #101f30 38%, #09131f 78%); color:#e8f0f5;}
[data-testid="stHeader"] {background:transparent; height:0; visibility:hidden;}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stToolbar"] {display:none !important;}
[data-testid="stMainBlockContainer"] {padding-top:1rem;}
.st-key-rescue_nav {position:sticky;top:0;z-index:100;background:#102431;border:1px solid #294c58;border-radius:14px;padding:12px 16px;box-shadow:0 8px 24px #0004;}
.st-key-rescue_nav button {white-space:normal;min-height:48px;background:transparent;border:0;font-weight:650;}
.st-key-rescue_nav button[kind="primary"] {background:#087d70;border:1px solid #63dfc4;}
.st-key-rescue_nav [data-testid="stHorizontalBlock"] {align-items:center;}
.rescue-brand {line-height:1.2;}
@media(max-width:700px){.st-key-rescue_nav {position:static;padding:8px;}.st-key-rescue_nav button {min-height:40px;}}
.block-container {max-width:1400px; padding-top:1rem; padding-bottom:3rem;}
[data-testid="stSidebar"] {background:#101e2b; border-right:1px solid #29434f;}
.stApp h1,.stApp h2,.stApp h3,.stApp p,.stApp label {color:#e8f0f5;}
[data-testid="stMetric"] {background:#132735; border:1px solid #2a4654; border-radius:16px; padding:18px;}
[data-testid="stTabs"] {background:#10212e; border:1px solid #29434f; border-radius:16px; padding:16px;}
.stButton button, .stDownloadButton button {background:#173746; color:#f0fafa; border:1px solid #37616a; border-radius:10px; min-height:42px;}
.stButton button:hover,.stDownloadButton button:hover {border-color:#55d6bc;color:#76ead2;}
.stButton button[kind="primary"] {background:#087d70; color:white;}
[data-testid="stRadio"] div[role="radiogroup"] {gap:12px; flex-wrap:wrap;}
.rescue-brand {font-size:21px;font-weight:800;letter-spacing:-.5px;color:#f4fafb;}
.rescue-brand span {color:#63dfc4;}
.rescue-hero {padding:clamp(24px,5vw,64px);border:1px solid #315461;border-radius:26px;background:linear-gradient(125deg,#142d3b,#123e46);margin:18px 0;}
.rescue-hero h1 {font-size:clamp(30px,5vw,58px);line-height:1.12;margin:12px 0;}
.rescue-kicker {color:#79dfcc;font-size:12px;letter-spacing:2px;font-weight:700;}
.rescue-hero p {max-width:760px;font-size:18px;color:#c8dce3;}
.rescue-feature {background:#142735;border:1px solid #2a4654;border-radius:16px;padding:22px;min-height:165px;margin:5px 0;}
.rescue-feature h3 {font-size:20px;margin:8px 0;}
.rescue-feature p {font-size:14px;color:#b8cbd4;}

.stApp {background: radial-gradient(ellipse at 80% 0%, #123b45 0%, #101f30 35%, #09131f 75%);}
.st-key-rescue_nav {border-radius:0 0 18px 18px; border-top:3px solid #63dfc4;}
.st-key-rescue_nav button {font-size:0.9rem; border-radius:8px;}
[data-testid="stTextInput"] input,[data-testid="stNumberInput"] input {background:#132735;color:#eef8fa;}
[data-baseweb="select"] > div {background:#132735;color:#eef8fa;border-color:#37616a;}
[data-testid="stMetricValue"] {color:#7ce8d3;}
[data-baseweb="tab-list"] {overflow-x:auto; gap:8px;}
[data-baseweb="tab"] {white-space:nowrap;}
[data-testid="stExpander"] {border:1px solid #315461;border-radius:14px;background:#102431;}
.rescue-feature {border-top:2px solid #3da996; transition:transform .15s ease;}
.rescue-feature:hover {transform:translateY(-3px);}
.rescue-status {color:#9bd9cf;font-size:12px;letter-spacing:1px;margin:12px 0;}
.rescue-section {font-size:12px;letter-spacing:2.5px;font-weight:800;color:#79dfcc;margin:20px 0 10px;}
.stApp {background:radial-gradient(ellipse at 90% 0%,#143a48 0%,#101c2c 38%,#09121e 85%);}
[data-testid="stMetric"] {border-left:3px solid #39bba5;box-shadow:0 8px 22px #0002;}
.stButton button {transition:background .15s,border-color .15s;}
[data-testid="stMainBlockContainer"] {max-width:1500px;}
[data-testid="stIFrame"] iframe {border-radius:14px;}
[data-testid="stAlert"] {border-radius:12px;}
.verse-card {background:linear-gradient(135deg, rgba(179,143,73,.18), rgba(16,36,49,.94)); border:1px solid rgba(224,190,109,.35); border-radius:22px; padding:28px; margin:18px 0; box-shadow:0 12px 28px rgba(0,0,0,.16);}
.verse-bismillah {font-size:32px; color:#f3d58b; text-align:center; margin-bottom:12px;}
.verse-arabic {font-size:clamp(22px,3.2vw,34px); line-height:1.9; color:#f7e7bb; text-align:center; font-weight:700; letter-spacing:.4px; margin:8px 0 12px;}
.verse-translation {text-align:center; color:#dbe8ec; font-size:16px; max-width:760px; margin:0 auto;}
.verse-source {text-align:center; color:#9fcfc8; font-size:13px; letter-spacing:1px; margin-top:10px;}
.credits-grid {display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:16px; margin-top:18px;}
.credits-card {background:#132735; border:1px solid #33505f; border-radius:18px; padding:20px;}
.credits-role {color:#79dfcc; font-size:12px; letter-spacing:1.8px; font-weight:700; margin-bottom:6px;}
.credits-name {font-size:24px; font-weight:800; color:#f4fafb;}
.credits-note {color:#b8cbd4; font-size:14px; margin-top:6px;}
.section-note {color:#9ab9c5; font-size:14px;}
@media(max-width:700px){.rescue-hero {padding:24px;}.stButton button{min-height:44px;}.verse-card{padding:20px;}}
</style>
""", unsafe_allow_html=True)
pages = ["home", "simulation", "method", "about", "credits"]
labels = {"home":ui("Ana Sayfa","Home"), "simulation":ui("Simülasyon ve Raporlar","Simulation & Reports"), "method":ui("Nasıl Çalışır?","How it works"), "about":ui("Proje Hakkında","About"), "credits":ui("Emeği Geçenler","Credits")}
if "rescue_page" not in st.session_state:
    st.session_state.rescue_page = "home"
for _key, _default in st.session_state.get("rescue_settings", {}).items():
    if _key not in st.session_state:
        st.session_state[_key] = _default
def go_to_page(destination):
    st.session_state["rescue_settings"] = {k: st.session_state[k] for k in ("i18n_widget_663", "i18n_widget_664", "i18n_widget_666", "eta_traffic", "rescue_analysis") if k in st.session_state}
    st.session_state.rescue_page = destination
page = st.session_state.rescue_page
def render_verse_card():
    verse_translation = ui("‘Allah’ın izni olmadan hiçbir musibet başa gelmez.’", "‘No calamity befalls except by the permission of Allah.’")
    verse_source = ui("TEĞÂBÜN SURESİ · 11. AYETTEN", "SURAH AT-TAGHABUN · FROM VERSE 11")
    st.markdown(f'<div class="verse-card"><div class="verse-bismillah">﷽</div><div class="verse-arabic">مَا أَصَابَ مِنْ مُصِيبَةٍ إِلَّا بِإِذْنِ اللَّهِ</div><div class="verse-translation">{verse_translation}</div><div class="verse-source">{verse_source}</div></div>', unsafe_allow_html=True)

def render_credits_panel():
    st.markdown(f'<div class="credits-grid"><div class="credits-card"><div class="credits-role">{ui("PROJE GELİŞTİRİCİSİ", "PROJECT DEVELOPER")}</div><div class="credits-name">Oğuz Kağan Başaran</div><div class="credits-note">{ui("Proje fikri, tasarım ve uygulama geliştirme.", "Project idea, design and application development.")}</div></div><div class="credits-card"><div class="credits-role">{ui("PROJE EKİBİ", "PROJECT TEAM")}</div><div class="credits-name">Mehmet Ali Çakmak</div><div class="credits-note">{ui("İçerik, destek ve proje katkısı.", "Content, support and project contribution.")}</div></div></div>', unsafe_allow_html=True)
    st.caption(ui("IŞIKKENT ANADOLU İMAM HATİP LİSESİ · ISPARTA RESCUE AI · 2026", "IŞIKKENT ANATOLIAN IMAM HATIP HIGH SCHOOL · ISPARTA RESCUE AI · 2026"))

with st.container(key="rescue_nav"):
    nav = st.columns([1.9,1.2,1.7,1.4,1.4,1.3,1.0])
    nav[0].markdown('<div class="rescue-brand">ISPARTA<br><span>RESCUE AI</span></div>', unsafe_allow_html=True)
    for col, destination in zip(nav[1:6], pages):
        col.button(labels[destination], key="nav_"+destination, type="primary" if page == destination else "secondary", use_container_width=True, on_click=go_to_page, args=(destination,))
    nav[6].selectbox("Language", ["Türkçe", "English"], key="ui_language", on_change=_save_language, label_visibility="collapsed")
def open_simulation():
    st.session_state.rescue_page = "simulation"

if page == "home":
    st.markdown(f'<div class="rescue-hero"><div class="rescue-kicker">{ui("COĞRAFİ KARAR DESTEK SİSTEMİ", "GEOGRAPHIC DECISION SUPPORT")}</div><h1>{ui("Daha güvenli bir Isparta için.","For a safer Isparta.")}</h1><p>{ui("Afet senaryolarını harita üzerinde incele, ekip erişimini karşılaştır ve tahliye seçeneklerini analiz et.","Explore disaster scenarios on a map, compare team access and analyse evacuation options.")}</p></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="rescue-status">● {ui("ARAŞTIRMA PROTOTİPİ · ISPARTA · EĞİTİM AMAÇLI", "RESEARCH PROTOTYPE · ISPARTA · EDUCATIONAL")}</div>', unsafe_allow_html=True)
    st.button(ui("Simülasyonu Başlat →","Launch simulation →"), type="primary", on_click=open_simulation)
    features = [(ui("Rota analizi","Route analysis"),ui("Yol ağı ve ekip erişimi karşılaştırması.","Road network and team access comparison.")),(ui("Risk ve yol kapanması","Risk and closures"),ui("Varsayımsal afet etkileri ve alternatif güzergâhlar.","Simulated disaster impacts and alternate routes.")),(ui("Tahliye ve raporlama","Evacuation and reports"),ui("Kapasiteye bağlı tahliye, harita ve PDF çıktıları.","Capacity-based evacuation, maps and PDF outputs."))]
    for col, (title, desc) in zip(st.columns(3), features):
        col.markdown(f'<div class="rescue-feature"><div class="rescue-kicker">RESCUE / ANALYTICS</div><h3>{title}</h3><p>{desc}</p></div>',unsafe_allow_html=True)
    st.markdown(f"<div class='rescue-section'>{ui('İLHAM VEREN MESAJ', 'INSPIRING MESSAGE')}</div>", unsafe_allow_html=True)
    render_verse_card()
    c1, c2 = st.columns([2,1])
    c1.markdown(f"<p class='section-note'>{ui('Bu proje; afetlere hazırlık, tedbir ve toplumsal dayanışma bilincini teknoloji ile birleştirmeyi amaçlar.', 'This project aims to unite disaster preparedness, precaution and social solidarity with technology.')}</p>", unsafe_allow_html=True)
    c2.button(ui("Emeği Geçenleri Gör", "View credits"), use_container_width=True, on_click=go_to_page, args=("credits",))
elif page == "method":
    st.title(ui("Sistem nasıl çalışır?","How does it work?"))
    st.markdown(ui("1. Afet konumu ve senaryosu seçilir.\n2. OpenStreetMap yol ağı yüklenir.\n3. Varsayımsal riskler ve yol kapanmaları modellenir.\n4. Ekip rotaları ve kapasiteye bağlı tahliye analiz edilir.\n5. İlgili analizden harita ve rapor alınır.","1. Select an incident and scenario.\n2. Load the OpenStreetMap road network.\n3. Model hypothetical risks and closures.\n4. Analyse team routes and capacity-based evacuation.\n5. Export maps and reports from the relevant analysis."))
elif page == "about":
    st.title(ui("Proje hakkında","About the project"))
    st.write(ui("Isparta Rescue AI, afet coğrafyası, ulaşım ağları ve mekânsal karar desteğini birleştiren eğitim amaçlı bir araştırma prototipidir. Işıkkent AİHL.","Isparta Rescue AI is an educational research prototype combining disaster geography, transport networks and spatial decision support. Işıkkent AİHL."))
    render_verse_card()
    st.markdown(f"<div class='rescue-section'>{ui('PROJE VİZYONU', 'PROJECT VISION')}</div>", unsafe_allow_html=True)
    st.write(ui("Amaç; afet senaryolarında ekip erişimini görünür kılmak, rota seçeneklerini karşılaştırmak ve öğrenciler için güçlü bir coğrafi karar destek demosu oluşturmaktır.","The goal is to make team accessibility visible in disaster scenarios, compare route options and build a strong geographic decision-support demo for students."))
    st.caption("OpenStreetMap • OSMnx • NetworkX • Folium • Streamlit")
    st.button(ui("Emeği Geçenler Sayfası", "Credits page"), on_click=go_to_page, args=("credits",))
elif page == "credits":
    st.title(ui("Emeği Geçenler","Credits"))
    st.write(ui("Bu proje, afet bilinci ve teknoloji temelli çözüm üretme hedefiyle hazırlanmıştır.","This project was prepared with the aim of producing technology-based solutions and strengthening disaster awareness."))
    render_verse_card()
    st.markdown(f"<div class='rescue-section'>{ui('PROJE KATKILARI', 'PROJECT CONTRIBUTORS')}</div>", unsafe_allow_html=True)
    render_credits_panel()
if page != "simulation":
    st.warning(ui("Eğitim amaçlı simülasyondur. Gerçek acil müdahalede kullanılmamalıdır; acil durumda 112 ve resmî yönlendirmeleri takip edin.","Educational simulation only. Do not use for real emergency response; follow official instructions and call 112 in an emergency."))
    st.stop()

CENTER = (37.7648, 30.5566)
TEAM_OFFSETS = [
    (-0.012, -0.014),
    ( 0.012, -0.014),
    (-0.012,  0.014),
    ( 0.012,  0.014),
]
TEAM_NAMES = ["Ekip 1", "Ekip 2", "Ekip 3", "Ekip 4"]
TEAM_COLORS = ["blue", "green", "purple", "darkred"]


@st.cache_resource(show_spinner=False)
def load_graph(network_type: str, dist_m: int) -> nx.MultiDiGraph:
    from pathlib import Path

    data_dir = Path(__file__).resolve().parent / "data"

    if network_type == "walk":
        graph_path = data_dir / "isparta_walk.graphml"
    else:
        graph_path = data_dir / "isparta_drive.graphml"

    if not graph_path.exists():
        return ox.graph_from_point(CENTER, dist=dist_m, network_type=network_type)

    return ox.load_graphml(filepath=graph_path)


def nearest_node(graph: nx.MultiDiGraph, lat: float, lon: float) -> Any:
    return ox.distance.nearest_nodes(graph, X=lon, Y=lat)


def route_length(graph: nx.MultiDiGraph, route: list) -> float:
    total = 0.0
    for u, v in zip(route[:-1], route[1:]):
        data = graph.get_edge_data(u, v)
        if not data:
            continue
        total += min(float(d.get("length", 0)) for d in data.values())
    return total


def route_coords(graph: nx.MultiDiGraph, route: list) -> list[tuple[float, float]]:
    coords = []
    for node in route:
        data = graph.nodes[node]
        coords.append((float(data["y"]), float(data["x"])))
    return coords


def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def team_points(radius_km: float) -> list[tuple[float, float]]:
    # Dört ekip, Isparta merkezinin çevresinde varsayımsal konumlandırılır.
    lat_scale = radius_km / 111.0
    lon_scale = radius_km / (111.0 * math.cos(math.radians(CENTER[0])))
    return [
        (CENTER[0] + dy * lat_scale / 0.012, CENTER[1] + dx * lon_scale / 0.014)
        for dy, dx in TEAM_OFFSETS
    ]


def add_route_layer(m: folium.Map, graph: nx.MultiDiGraph, route: list,
                    color: str, label: str, weight: int = 5) -> None:
    folium.PolyLine(
        route_coords(graph, route),
        color=color,
        weight=weight,
        opacity=0.9,
        tooltip=tr(label),
    ).add_to(m)


@st.cache_data(show_spinner=False)
def local_operation_roads():
    from shapely.geometry import LineString

    graph = load_graph("drive", 10000)
    features = []
    seen = set()

    for u, v, data in graph.edges(data=True):
        geom = data.get("geometry")

        if geom is None:
            geom = LineString([
                (graph.nodes[u]["x"], graph.nodes[u]["y"]),
                (graph.nodes[v]["x"], graph.nodes[v]["y"])
            ])

        if geom.is_empty:
            continue

        coords = tuple(geom.bounds)

        if coords in seen:
            continue

        seen.add(coords)

        highway = str(data.get("highway", ""))

        major = any(
            h in highway for h in
            ["primary", "secondary", "trunk", "motorway"]
        )

        features.append({
            "type": "Feature",
            "geometry": geom.__geo_interface__,
            "properties": {"major": major}
        })

    return {
        "type": "FeatureCollection",
        "features": features
    }



@st.cache_data(show_spinner=False)
def load_neighborhood_places():
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parent / "data" / "isparta_places.json"

    if not path.exists():
        return []

    return json.loads(path.read_text(encoding="utf-8"))




def nearest_neighborhood(incident):
    import math

    lat, lon = map(math.radians, incident)
    candidates = []

    for place in load_neighborhood_places():
        if place["type"] != "suburb":
            continue

        plat = math.radians(place["lat"])
        plon = math.radians(place["lon"])

        dlat = plat - lat
        dlon = plon - lon

        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat) * math.cos(plat)
            * math.sin(dlon / 2) ** 2
        )

        distance = 6371000 * 2 * math.asin(
            math.sqrt(min(1.0, max(0.0, a)))
        )

        candidates.append((distance, place["name"]))

    if not candidates:
        return "Belirlenemedi", None

    distance, name = min(candidates)

    return name, distance


def neighborhood_distance_text(incident):
    name, distance = nearest_neighborhood(incident)

    if distance is None:
        return "Belirlenemedi"

    return f"{distance:.0f} m"


def add_neighborhood_labels(m):
    import html
    import folium
    from branca.element import MacroElement, Template

    layer = folium.FeatureGroup(
        name=tr("Mahalle isimleri"),
        control=False
    )

    for place in load_neighborhood_places():
        if place["type"] != "suburb":
            continue

        name = html.escape(place["name"])

        folium.Marker(
            [place["lat"], place["lon"]],
            icon=folium.DivIcon(
                icon_size=(140, 24),
                icon_anchor=(70, 12),
                class_name="rescue-dynamic-label",
                html=f"<span>{name}</span>"
            ),
            interactive=False,
            keyboard=False,
            z_index_offset=-1000
        ).add_to(layer)

    layer.add_to(m)

    class DynamicLabels(MacroElement):
        _template = Template("""
        {% macro header(this, kwargs) %}
        <style>
        .rescue-dynamic-label {
            background: transparent !important;
            border: none !important;
            pointer-events: none !important;
            text-align: center;
        }

        .rescue-dynamic-label span {
            display: inline-block;
            white-space: nowrap;
            color: #E2E8F0;
            font-size: 11px;
            font-weight: 600;
            background: rgba(11,21,38,0.88);
            padding: 2px 5px;
            border-radius: 4px;
            text-shadow: 0 1px 3px #000;
            pointer-events: none !important;
        }
        </style>
        {% endmacro %}

        {% macro script(this, kwargs) %}
        (function() {
            var map = {{ this._parent.get_name() }};
            var group = {{ this.group_name }};

            function updateLabels() {
                var zoom = map.getZoom();
                var occupied = [];
                var bounds = map.getContainer()
                    .getBoundingClientRect();

                function rectangle(el, gap) {
                    var r = el.getBoundingClientRect();

                    return {
                        left: r.left - gap,
                        right: r.right + gap,
                        top: r.top - gap,
                        bottom: r.bottom + gap
                    };
                }

                map.eachLayer(function(item) {
                    if (!(item instanceof L.Marker)) return;

                    var el = item.getElement();
                    if (!el) return;

                    if (el.classList.contains(
                        "rescue-dynamic-label"
                    )) return;

                    occupied.push(rectangle(el, 8));
                });

                group.eachLayer(function(marker) {
                    var el = marker.getElement();
                    if (!el) return;

                    var span = el.querySelector("span");
                    if (!span) return;

                    el.style.visibility = "hidden";

                    span.style.fontSize =
                        zoom >= 15 ? "13px" :
                        zoom >= 14 ? "12px" : "11px";

                    var r = rectangle(
                        span, zoom <= 12 ? 10 : 4
                    );

                    if (
                        r.left < bounds.left ||
                        r.right > bounds.right ||
                        r.top < bounds.top ||
                        r.bottom > bounds.bottom
                    ) return;

                    var overlap = occupied.some(function(a) {
                        return !(
                            r.right < a.left ||
                            r.left > a.right ||
                            r.bottom < a.top ||
                            r.top > a.bottom
                        );
                    });

                    if (!overlap) {
                        el.style.visibility = "visible";
                        occupied.push(r);
                    }
                });
            }

            map.on(
                "zoomend moveend resize",
                updateLabels
            );

            map.whenReady(function() {
                setTimeout(updateLabels, 200);
            });
        })();
        {% endmacro %}
        """)

        def __init__(self, group):
            super().__init__()
            self._name = "DynamicLabels"
            self.group_name = group.get_name()

    DynamicLabels(layer).add_to(m)


def build_map(incident, teams, routes=None, show_teams=True, radius_m=0):
    from branca.element import Element

    m = folium.Map(
        location=incident,
        zoom_start=13,
        tiles="OpenStreetMap",
        control_scale=True,
        prefer_canvas=True,
        min_zoom=10,
        max_zoom=18
    )

    m.get_root().header.add_child(Element(tr("""
    <style>
    .leaflet-container {
        background: #0B1526 !important;
    }
    .leaflet-control-scale-line {
        background: #152238 !important;
        color: white !important;
        border-color: #94A3B8 !important;
    }
    </style>
    """)))


    colors = [
        "#3B82F6",
        "#22C55E",
        "#A855F7",
        "#F43F5E"
    ]

    folium.Marker(
        incident,
        tooltip=tr("Afet noktası"),
        popup=tr("Varsayımsal afet konumu"),
        icon=folium.Icon(
            color="red",
            icon="warning-sign"
        )
    ).add_to(m)

    if show_teams:
        for i, point in enumerate(teams):
            folium.Marker(
                point,
                tooltip=tr(TEAM_NAMES[i]),
                popup=tr(f"{TEAM_NAMES[i]} — Kurtarma birimi"),
                icon=folium.DivIcon(
                    icon_size=(40,40),
                    icon_anchor=(20,20),
                    html=f"""
                    <div style="
                        width:40px;
                        height:40px;
                        background:{colors[i]};
                        border:3px solid white;
                        border-radius:50%;
                        color:white;
                        display:flex;
                        align-items:center;
                        justify-content:center;
                        font-size:25px;
                        font-weight:bold;
                        box-shadow:0 0 12px {colors[i]};
                    ">+</div>
                    """
                )
            ).add_to(m)

    points = [incident] + list(teams)

    for item in routes or []:
        coordinates = route_coords(
            item["graph"],
            item["route"]
        )

        points.extend(coordinates)

        folium.PolyLine(
            coordinates,
            color="#07101F",
            weight=9,
            opacity=0.85
        ).add_to(m)

        folium.PolyLine(
            coordinates,
            color=item["color"],
            weight=5,
            opacity=1,
            tooltip=tr(item["label"])
        ).add_to(m)

    import math

    if radius_m > 0:
        lat, lon = map(float, incident)

        lat_delta = radius_m / 110574.0
        lon_delta = radius_m / (
            111320.0 * max(
                abs(math.cos(math.radians(lat))), 0.01
            )
        )

        points.extend([
            (lat - lat_delta, lon - lon_delta),
            (lat + lat_delta, lon + lon_delta)
        ])

    south = min(float(point[0]) for point in points)
    north = max(float(point[0]) for point in points)
    west = min(float(point[1]) for point in points)
    east = max(float(point[1]) for point in points)

    m.fit_bounds(
        [[south, west], [north, east]],
        padding=(65, 65),
        max_zoom=14
    )

    m.get_root().html.add_child(Element(tr("""
    <div style="
        position:absolute;
        bottom:12px;
        right:10px;
        z-index:9999;
        background:#0B1526;
        color:#CBD5E1;
        padding:6px 10px;
        font-size:11px;
        border-radius:5px;
    ">
        ISPARTA RESCUE AI | Harita / Map |
        <a href="https://www.openstreetmap.org/copyright"
           style="color:#93C5FD">
           OpenStreetMap contributors
        </a>
    </div>
    """)))

    add_neighborhood_labels(m)
    return m


st.markdown(
    tr("""
    <div style="padding: 0.4rem 0 0.8rem 0">
      <div style="font-size:0.82rem;letter-spacing:0.18em;color:#60a5fa;font-weight:700">
        ISPARTA · AFET VE KURTARMA SİMÜLASYONU
      </div>
      <h1 style="margin:0.15rem 0 0 0">AFET YÖNETİM PANELİ</h1>
      <p style="color:#94a3b8;margin-top:0.3rem">
        Harita tabanlı ekip erişimi, rota optimizasyonu ve senaryo analizi
      </p>
    </div>
    """),
    unsafe_allow_html=True,
)
st.warning(
    tr("Bu uygulama eğitim ve proje gösterimi için hazırlanmış bir simülasyondur. "
    "Veriler, yol durumu ve sonuçlar gerçek zamanlı doğrulanmadığından gerçek acil müdahalede kullanılmamalıdır.")
)

with st.expander(tr("⚙️ Simülasyon ayarları"), expanded=False):
    radius = st.slider(tr("Ekiplerin merkezden varsayımsal uzaklığı (km)"), 0.5, 4.0, 1.8, 0.1, key="i18n_widget_663")
    network_dist = st.select_slider(tr("Yol ağı indirme alanı"), options=[3000, 4000, 5000, 6000, 7000], value=5000,
                                    format_func=lambda x: f"{x/1000:.0f} km", key="i18n_widget_664")
    network_mode = st.radio(tr("Ulaşım ağı"), ["Araç", "Yaya"], horizontal=True, key="i18n_widget_666", format_func=tr)
    st.caption(tr("Haritaya tıklayarak afet noktasını değiştirebilirsin."))
    if st.button(tr("Varsayılan afet noktasına dön"), use_container_width=True):
        st.session_state["incident"] = CENTER
        st.rerun()

teams = team_points(radius)
if "incident" not in st.session_state:
    st.session_state["incident"] = (CENTER[0] + 0.003, CENTER[1] + 0.002)
incident = st.session_state["incident"]


DISASTER_PROFILES = {
    "Deprem": {
        "radius": 1500,
        "risk": 0.90,
        "delay": 0.40,
        "color": "#EF4444"
    },
    "Yangın": {
        "radius": 500,
        "risk": 0.80,
        "delay": 0.20,
        "color": "#F97316"
    },
    "Sel": {
        "radius": 1000,
        "risk": 0.95,
        "delay": 0.50,
        "color": "#3B82F6"
    },
    "Heyelan": {
        "radius": 350,
        "risk": 0.85,
        "delay": 0.30,
        "color": "#A16207"
    },
    "Diğer": {
        "radius": 750,
        "risk": 0.50,
        "delay": 0.15,
        "color": "#A855F7"
    }
}


def disaster_exposure(graph, u, v, incident, profile):
    a = graph.nodes[u]
    b = graph.nodes[v]

    midpoint = (
        (float(a["y"]) + float(b["y"])) / 2,
        (float(a["x"]) + float(b["x"])) / 2
    )

    distance = haversine_m(midpoint, incident)

    return max(
        0.0,
        1.0 - distance / profile["radius"]
    )



def simulate_road_closures(graph, incident, profile, severity):
    import hashlib

    G = graph.copy()
    closed = []

    probability = {
        1: 0.0,
        2: 0.0,
        3: 0.12,
        4: 0.25,
        5: 0.45
    }[severity]

    if probability == 0:
        return G, closed

    for u, v, k, data in graph.edges(
        keys=True, data=True
    ):
        exposure = disaster_exposure(
            graph, u, v, incident, profile
        )

        if exposure <= 0:
            continue

        pair = sorted([str(u), str(v)])

        token = (
            f"{pair[0]}:{pair[1]}:"
            f"{incident[0]:.5f}:{incident[1]:.5f}"
        )

        digest = hashlib.sha256(
            token.encode("utf-8")
        ).hexdigest()

        value = int(digest[:8], 16) / 4294967296

        chance = (
            probability
            * exposure
            * profile["risk"]
        )

        if value < chance:
            geometry = data.get("geometry")

            if geometry is not None and geometry.geom_type == "LineString":
                coords = [
                    (float(y), float(x))
                    for x, y in geometry.coords
                ]
            else:
                coords = [
                    (
                        float(graph.nodes[u]["y"]),
                        float(graph.nodes[u]["x"])
                    ),
                    (
                        float(graph.nodes[v]["y"]),
                        float(graph.nodes[v]["x"])
                    )
                ]

            closed.append({
                "u": u,
                "v": v,
                "key": k,
                "coords": coords
            })

    G.remove_edges_from([
        (item["u"], item["v"], item["key"])
        for item in closed
    ])

    return G, closed


def append_pdf_route_maps(story, styles, graph, incident, profile, teams, layers, closed, destinations=None, starts=None, evacuation=None):
    from reportlab.platypus import Image, PageBreak
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    from matplotlib.lines import Line2D
    from matplotlib.patches import Ellipse
    destinations = destinations or {}
    starts = starts or {}
    evacuation = evacuation or []
    def xy(p): return (p[1], p[0])
    def edge_coords(u,v,d):
        geom=d.get('geometry')
        return list(geom.coords) if getattr(geom,'geom_type',None)=='LineString' else [xy(p) for p in route_coords(graph,[u,v])]
    segments=[]; palette=[]
    for u,v,k,d in graph.edges(keys=True,data=True):
        segments.append(edge_coords(u,v,d))
        risk=profile['risk']*disaster_exposure(graph,u,v,incident,profile)
        palette.append('#dc2626' if risk>=.75 else '#ea580c' if risk>=.25 else '#b8c2cc')
    def draw(title, routes, points, zoom=False):
        fig,ax=plt.subplots(figsize=(9,7))
        try:
            ax.add_collection(LineCollection(segments,colors=palette,linewidths=.65))
            ax.autoscale()
            for item in closed:
                c=item['coords']; ax.plot([p[1] for p in c],[p[0] for p in c],color='#111827',lw=1.4,ls='--')
            lat,lon=incident; r=profile['radius']; cosine=max(.01,math.cos(math.radians(lat)))
            ax.add_patch(Ellipse((lon,lat),2*r/(111320*cosine),2*r/110574,facecolor='#ef4444',edgecolor='#dc2626',alpha=.10))
            bounds=[]
            for coords,color,label in routes:
                if not coords: continue
                xs,ys=zip(*(xy(p) for p in coords)); bounds.extend(coords)
                ax.plot(xs,ys,color=color,lw=2.6,zorder=4)
                step=max(1,(len(coords)-1)//7)
                for j in range(0,len(coords)-1,step):
                    if coords[j]!=coords[j+1]: ax.annotate('',xy=xy(coords[j+1]),xytext=xy(coords[j]),arrowprops=dict(arrowstyle='-|>',color=color,lw=1.3),zorder=5)
                ax.scatter([xs[0],xs[-1]],[ys[0],ys[-1]],c=[color,color],s=24,zorder=6)
            for point,label,color,marker in points:
                bounds.append(point); ax.scatter(*xy(point),c=color,marker=marker,s=65,zorder=7)
                ax.annotate(label,xy(point),xytext=(5,6),textcoords='offset points',fontsize=8,zorder=8,bbox=dict(facecolor='white',alpha=.8,edgecolor='none',pad=1))
            if zoom and bounds:
                ys,xs=zip(*bounds); dx=max(.002,(max(xs)-min(xs))*.16); dy=max(.002,(max(ys)-min(ys))*.16)
                ax.set_xlim(min(xs)-dx,max(xs)+dx); ax.set_ylim(min(ys)-dy,max(ys)+dy)
            ax.set_aspect(1/cosine); ax.set_title(title,fontsize=13); ax.set_xlabel('Boylam'); ax.set_ylabel('Enlem'); ax.ticklabel_format(useOffset=False)
            ax.legend(handles=[Line2D([0],[0],color='#b8c2cc',label='Yol ağı / düşük model riski'),Line2D([0],[0],color='#ea580c',label='Orta model riski'),Line2D([0],[0],color='#dc2626',label='Yüksek model riski'),Line2D([0],[0],color='#111827',ls='--',label='Simüle kapanma')],loc='upper left',fontsize=7)
            ax.text(.98,.98,'↑ K',transform=ax.transAxes,ha='right',va='top',fontsize=11)
            fig.tight_layout(); buf=BytesIO(); fig.savefig(buf,format='png',dpi=170); buf.seek(0)
            story.append(Image(buf,width=450,height=350))
        finally: plt.close(fig)
    def link(p,label):
        return Paragraph(f'<link href="https://www.openstreetmap.org/?mlat={p[0]}&amp;mlon={p[1]}#map=17/{p[0]}/{p[1]}" color="blue">{escape(label)}</link>',styles['Normal'])
    points=[(incident,'Afet senaryosu','#dc2626','X')]+[(p,TEAM_NAMES[i],'#7c3aed','^') for i,p in enumerate(teams)]
    points += [(p,f'A{j+1}: {name}','#15803d','s') for j,(_,p,name,cap) in destinations.items()]
    points += [(p,f'N{i+1}','#0369a1','o') for i,p in starts.items()]
    routes=[]
    for layer in layers:
        coords=route_coords(layer['graph'],layer['route']); routes.append((coords,layer['color'],layer['label']))
    routes += [(coords,'#2563eb',label) for coords,label in evacuation]
    story.extend([PageBreak(),Paragraph('Isparta operasyon ve risk haritası',styles['Heading2'])])
    draw('Isparta | Genel operasyon haritası',routes,points,True)
    story.append(Paragraph('Mor üçgen: ekip; kırmızı X: afet; yeşil kare: örnek toplanma alanı; mavi nokta: nüfus düğümü. Oklar rota yönünü gösterir. OpenStreetMap contributors. Eğitim simülasyonu; gerçek yönlendirme değildir.',styles['Normal']))
    for i,p in enumerate(teams):
        name=TEAM_NAMES[i]; selected=[r for r in routes[:len(layers)] if r[2].split(' — ')[0]==name]
        story.extend([PageBreak(),Paragraph(escape(name+' | Müdahale güzergâhı'),styles['Heading2'])])
        draw(name,selected,[(p,'Ekip başlangıcı','#7c3aed','^'),(incident,'Afet hedefi','#dc2626','X')],True)
        story.extend([link(p,'Ekip konumunu haritada aç'),link(incident,'Afet noktasını haritada aç'),Paragraph('Rota: '+escape(selected[0][2]) if selected else 'Bu raporda hesaplanmış ekip rotası bulunmuyor.',styles['Normal'])])
        if selected:
            coords=selected[0][0]
            story.append(Paragraph('Ağ başlangıç ve bitiş düğümleri (konum bağlantıları):',styles['Normal']))
            story.extend([link(coords[0],'Başlangıç düğümü'),link(coords[-1],'Bitiş düğümü')])
    for coords,label in evacuation:
        if not coords: continue
        story.extend([PageBreak(),Paragraph(escape(label),styles['Heading2'])])
        draw(label,[(coords,'#2563eb',label)],[(coords[0],'Başlangıç düğümü','#0369a1','o'),(coords[-1],'Varış düğümü','#15803d','s')],True)
        story.extend([link(coords[0],'Başlangıç düğümünü aç'),link(coords[-1],'Varış düğümünü aç')])
    story.append(Paragraph('Tüm haritalar senaryo modelidir. Gerçek afet koşullarında resmi talimatlar esas alınmalıdır.',styles['Normal']))


st.subheader(tr("Afet senaryosu"))
scenario_title = st.text_input(tr("Senaryo adı"), value="Isparta afet senaryosu", key="i18n_widget_812")
scenario_type = st.selectbox(tr("Afet türü"), ["Deprem", "Yangın", "Sel", "Heyelan", "Diğer"], key="i18n_widget_813", format_func=tr)
selected_incident = {"title": scenario_title, "incident_type": scenario_type}

scenario_severity = st.slider(
    tr("Simülasyon afet şiddeti"),
    min_value=1,
    max_value=5,
    value=3, key="i18n_widget_816"
)

severity_names = {
    1: "Düşük",
    2: "Hafif",
    3: "Orta",
    4: "Yüksek",
    5: "Çok yüksek"
}

st.caption(
    tr("Şiddet seviyesi: "
    + severity_names[scenario_severity])
)

auto_closures = st.checkbox(
    tr("Otomatik yol kapanma simülasyonu"),
    value=False, key="i18n_widget_836"
)

severity_factor = 0.4 + scenario_severity * 0.2

scenario_profile = DISASTER_PROFILES[scenario_type].copy()

scenario_profile["radius"] = round(
    scenario_profile["radius"] * severity_factor
)

scenario_profile["risk"] = min(
    1.0,
    scenario_profile["risk"] * severity_factor
)

scenario_profile["delay"] *= severity_factor


st.caption(
    tr("Eğitim amaçlı afet simülasyonu. "
    "Gerçek zamanlı tehlike verisi değildir.")
)

sc1, sc2, sc3 = st.columns(3)

sc1.metric(
    tr("Simülasyon etki alanı"),
    tr(f"{scenario_profile['radius']} m")
)

sc2.metric(
    tr("Azami risk puanı"),
    tr(f"{scenario_profile['risk']:.2f}")
)

sc3.metric(
    tr("Azami ek gecikme"),
    tr(f"%{scenario_profile['delay'] * 100:.0f}")
)


# First map is interactive and does not require downloading road data.
left, right = st.columns([1.55, 1])
with left:
    st.subheader(tr("🗺️ Isparta operasyon haritası"))
    st.caption(tr("Harita üzerinde bir noktaya tıklayarak varsayımsal afet konumunu seç."))
    edit_incident = st.toggle(ui("Afet konumunu değiştir", "Edit incident location"), key="rescue_edit_incident")
    st.caption(ui("Konum seçme kapalıyken haritada özgürce gezinebilirsin.", "Explore the map freely when location editing is off."))
    base_map = build_map(
        incident,
        teams,
        radius_m=scenario_profile["radius"]
    )

    folium.Circle(
        location=incident,
        radius=scenario_profile["radius"],
        color=scenario_profile["color"],
        weight=2,
        fill=True,
        fill_opacity=0.12,
        interactive=False
    ).add_to(base_map)

    map_signature = (
        tuple(incident),
        tuple(tuple(point) for point in teams),
        scenario_profile["radius"]
    )

    if st.session_state.get("map_focus_signature") != map_signature:
        st.session_state["map_focus_signature"] = map_signature
        st.session_state["map_focus_version"] = (
            st.session_state.get("map_focus_version", 0) + 1
        )

    map_state = st_folium(
        base_map,
        height=560,
        use_container_width=True,
        returned_objects=["last_clicked"] if edit_incident else [],
        key=f"operation_map_{st.session_state['map_focus_version']}_{edit_incident}"
    )
    if edit_incident and map_state and map_state.get("last_clicked"):
        clicked = map_state["last_clicked"]
        new_point = (float(clicked["lat"]), float(clicked["lng"]))
        if haversine_m(new_point, incident) > 15:
            st.session_state["incident"] = new_point
            incident = new_point
            st.rerun()

with right:
    st.subheader(tr("📍 Senaryo özeti"))
    st.metric(tr("Kurtarma ekibi"), tr("4"), help=tr("Dört ekip konumu simülasyon için varsayılmıştır."))
    st.metric(tr("Afet noktası"), tr(f"{incident[0]:.5f}, {incident[1]:.5f}"))
    neighborhood_name, neighborhood_distance = nearest_neighborhood(incident)

    st.metric(tr("En yakın mahalle"), tr(neighborhood_name))

    st.caption(
        tr("Mahalle merkezine kuş uçuşu uzaklık: "
        + neighborhood_distance_text(incident))
    )

    st.caption(
        tr("Yaklaşık konum bilgisi; resmi mahalle sınırı değildir.")
    )

    st.metric(tr("Ekiplerin merkezden uzaklığı"), tr(f"{radius:.1f} km"))
    st.markdown(tr("**Ekip konumları**"))
    for name, point in zip(TEAM_NAMES, teams):
        st.write(tr(f"• **{name}:** {point[0]:.4f}, {point[1]:.4f}"))

st.divider()
analysis_labels = dict(zip(
    ("route", "closure", "risk", "coverage", "alternative", "v2", "3d", "compare", "animation"),
    [ui("Ekip ve rota", "Team routes"), ui("Yol kapanması", "Road closures"), ui("Risk analizi", "Risk analysis"), ui("Ekip bölgeleri", "Coverage"), ui("Alternatif ulaşım", "Transport"), ui("Tahliye ve rapor", "Evacuation & report"), ui("3D Isparta", "3D Isparta"), ui("Rota karşılaştırması", "Route comparison"), ui("Animasyon", "Animation")]))
st.markdown(f'<div class="rescue-section">{ui("ANALİZ MERKEZİ", "ANALYSIS CENTER")}</div>', unsafe_allow_html=True)
if "rescue_analysis" not in st.session_state:
    st.session_state.rescue_analysis = "route"
def choose_analysis(key):
    st.session_state.rescue_analysis = key
for group in (list(analysis_labels)[:5], list(analysis_labels)[5:]):
    for col, key in zip(st.columns(len(group)), group):
        col.button(analysis_labels[key], key="analysis_"+key, type="primary" if st.session_state.rescue_analysis==key else "secondary", use_container_width=True, on_click=choose_analysis, args=(key,))
selected_analysis = st.session_state.rescue_analysis

@st.cache_resource(show_spinner=False)
def get_network(mode: str, dist: int):
    network_type = "drive" if mode == "Araç" else "walk"
    return load_graph(network_type, dist)

def estimate_eta(graph, route, mode, traffic_factor, incident=None, profile=None):
    speeds = {
        "motorway": 60,
        "trunk": 60,
        "primary": 50,
        "secondary": 40,
        "tertiary": 30,
        "residential": 25,
        "living_street": 15,
        "service": 15,
        "unclassified": 25,
    }

    total_seconds = 0.0

    for u, v in zip(route[:-1], route[1:]):
        edges = graph.get_edge_data(u, v)

        if not edges:
            raise ValueError("Rota yol verisi eksik.")

        edge = min(
            edges.values(),
            key=lambda d: float(d.get("length", 0))
        )

        length = float(edge.get("length", 0))

        if mode == "Yaya":
            speed = 4.5
            factor = 1.0
        else:
            highway = edge.get("highway", "residential")

            if not isinstance(highway, list):
                highway = [highway]

            speed = min(
                speeds.get(str(h), 25)
                for h in highway
            )

            factor = traffic_factor

        disaster_factor = 1.0

        if incident is not None and profile is not None:
            exposure = disaster_exposure(
                graph, u, v, incident, profile
            )
            disaster_factor += profile["delay"] * exposure

        total_seconds += (
            length / (speed / 3.6)
            * factor
            * disaster_factor
        )

    return round(total_seconds / 60, 2)


def dispatch_animation(layer, incident, profile, mode, factor, name, color):
    from branca.element import MacroElement, Template
    import json
    G, route = layer["graph"], layer["route"]
    points = route_coords(G, route)
    if not points:
        raise ValueError(ui("Rota bulunamadı", "No route found"))
    coords, times = [points[0]], [0.0]
    for u, v in zip(route[:-1], route[1:]):
        edge = min(G.get_edge_data(u,v).values(), key=lambda d: float(d.get("length",0)))
        start, end = route_coords(G,[u,v])
        geom = edge.get("geometry")
        pts = [(float(y),float(x)) for x,y in geom.coords] if geom is not None and geom.geom_type == "LineString" else [start,end]
        if haversine_m(pts[0],start) > haversine_m(pts[-1],start): pts.reverse()
        pts = [start] + pts + [end]
        lengths = [0.0]
        for a,b in zip(pts,pts[1:]): lengths.append(lengths[-1]+haversine_m(a,b))
        seconds = estimate_eta(G,[u,v],mode,factor,incident,profile)*60
        base = times[-1]
        for pt,dist in zip(pts[1:],lengths[1:]):
            coords.append(pt); times.append(base+seconds*dist/max(lengths[-1],0.001))
    total = estimate_eta(G,route,mode,factor,incident,profile)*60
    if times[-1]>0: times=[t*total/times[-1] for t in times]
    m = build_map(incident, [], show_teams=False, radius_m=profile["radius"])
    if len(coords)>1: folium.PolyLine(coords,color="#2563eb",weight=5,opacity=.85).add_to(m)
    if len(coords)>1: m.fit_bounds(coords+[incident],padding=(25,25))
    marker=folium.CircleMarker(coords[0],radius=10,color="#ffffff",weight=3,fill=True,fill_color=color,fill_opacity=1,tooltip=tr(name)).add_to(m)
    macro=MacroElement()
    macro._template=Template("""{% macro script(this, kwargs) %}
    (function(){
      const p={{this.coords}}, t={{this.times}}, marker={{this.marker}}, map={{this.map}};
      const duration=t[t.length-1], start=performance.now(); let index=0;
      const status=L.control({position:'topright'});
      let panel; status.onAdd=function(){ panel=L.DomUtil.create('div'); panel.style.cssText='background:#102431;color:white;padding:12px;border-radius:8px;font: bold 14px sans-serif'; return panel; }; status.addTo(map);
      function tick(now){ const elapsed=Math.min(duration,(now-start)/1000*20); while(index+1<t.length && t[index+1]<=elapsed) index++;
        const j=Math.min(index+1,p.length-1), f=j===index?0:Math.max(0,Math.min(1,(elapsed-t[index])/Math.max(.001,t[j]-t[index])));
        marker.setLatLng([p[index][0]+(p[j][0]-p[index][0])*f,p[index][1]+(p[j][1]-p[index][1])*f]);
        panel.textContent=(elapsed>=duration?{{this.arrived}}:{{this.moving}})+' · '+Math.max(0,(duration-elapsed)/60).toFixed(1)+' min';
        if(elapsed<duration) requestAnimationFrame(tick);
      } requestAnimationFrame(tick);
    })(); {% endmacro %}""")
    macro.coords=json.dumps(coords); macro.times=json.dumps(times); macro.marker=marker.get_name(); macro.map=m.get_name()
    macro.arrived=json.dumps(ui("Yol ağı hedefinde", "At network destination")); macro.moving=json.dumps(ui("Ekip yolda", "Team en route"))
    m.add_child(macro)
    return m.get_root().render()


traffic = st.selectbox(
    tr("Simülasyon trafik yoğunluğu"),
    ["Akıcı", "Normal", "Yoğun", "Çok yoğun"],
    index=1,
    key="eta_traffic", format_func=tr
)

traffic_factor = {
    "Akıcı": 1.0,
    "Normal": 1.25,
    "Yoğun": 1.60,
    "Çok yoğun": 2.20
}[traffic]

if network_mode == "Yaya":
    st.caption(tr("Trafik katsayısı yaya ulaşımına uygulanmaz."))

eta_signature = (
    tuple(incident),
    tuple(teams),
    network_mode,
    network_dist,
    traffic,
    scenario_type,
    scenario_severity,
    auto_closures
)

if st.session_state.get("rescue_current_signature") != eta_signature:
    for _stale_key in ("v2_pdf", "v2_html", "rescue_3d_location"):
        st.session_state.pop(_stale_key, None)
    st.session_state["rescue_current_signature"] = eta_signature

if st.session_state.get("eta_signature") != eta_signature:
    for key in [
        "route_rows",
        "route_layers",
        "closure_result",
        "risk_result",
        "active_graph",
        "simulated_closed_roads",
        "active_mode",
        "rescue_animation_html",
        "dispatch_map",
    ]:
        st.session_state.pop(key, None)

if selected_analysis == "route":
    st.subheader(tr("En yakın ekibin yol ağına göre belirlenmesi"))
    st.write(tr("Hesaplama, seçilen ulaşım ağı üzerinde OpenStreetMap yol verisiyle yapılır."))

    if st.button(tr("Rota analizini çalıştır"), type="primary", key="route_run"):
        try:
            with st.spinner(tr("Isparta yol ağı indiriliyor... Lütfen bekleyin. İlk indirme internet bağlantısına göre zaman alabilir.")):
                original_graph = get_network(
                    network_mode, network_dist
                )

                target_node = nearest_node(
                    original_graph, *incident
                )

                if auto_closures:
                    G, closed_roads = simulate_road_closures(
                        original_graph,
                        incident,
                        scenario_profile,
                        scenario_severity
                    )
                else:
                    G = original_graph
                    closed_roads = []

                st.session_state[
                    "simulated_closed_roads"
                ] = closed_roads

                # Afet hedefi orijinal yol agindan korunur.
                rows, route_layers = [], []

                for i, team in enumerate(teams):
                    start_node = nearest_node(original_graph, *team)

                    try:
                        route = nx.shortest_path(G, start_node, target_node, weight="length")
                        distance = route_length(G, route)
                        eta = estimate_eta(
                            G, route, network_mode, traffic_factor, incident, scenario_profile
                        )

                        rows.append({
                            "Ekip": TEAM_NAMES[i],
                            "Mesafe (m)": round(distance, 1),
                            "ETA (dk)": eta,
                            "Düğüm sayısı": len(route),
                            "Durum": "Rota bulundu"
                        })

                        route_layers.append({
                            "graph": G,
                            "route": route,
                            "color": TEAM_COLORS[i],
                            "label": f"{TEAM_NAMES[i]} — {distance:.0f} m"
                        })

                    except (nx.NetworkXNoPath, nx.NodeNotFound):
                        rows.append({
                            "Ekip": TEAM_NAMES[i],
                            "Mesafe (m)": None,
                            "ETA (dk)": None,
                            "Düğüm sayısı": None,
                            "Durum": "Bağlantı bulunamadı"
                        })

                st.session_state.pop("dispatch_map", None)
                st.session_state["route_rows"] = rows
                st.session_state["route_layers"] = route_layers
                st.session_state["active_graph"] = G
                st.session_state["active_mode"] = network_mode
                st.session_state["eta_signature"] = eta_signature

        except Exception as exc:
            st.error(tr(f"Yol ağı alınamadı veya rota hesaplanamadı: {exc}"))
            st.info(tr("İnternet bağlantısını kontrol edip yeniden deneyebilirsin. OpenStreetMap hizmeti geçici olarak yanıt vermiyor olabilir."))

    # ROTA SONUÇLARI
    if "route_rows" in st.session_state and st.session_state.get("active_mode") == network_mode:
        closed_roads = st.session_state.get(
            "simulated_closed_roads", []
        )

        st.metric(
            tr("Simülasyonda kapatılan yol bağlantısı (yönlü)"),
            tr(len(closed_roads))
        )

        if closed_roads:
            st.warning(
                tr("Rotalar simüle edilen yol kapanmaları "
                "dikkate alınarak hesaplandı.")
            )

            closure_preview = build_map(
                incident, teams
            )

            closure_features = []
            seen_closures = set()

            for item in closed_roads:
                coords = tuple(
                    (float(lon), float(lat))
                    for lat, lon in item["coords"]
                )

                if len(coords) < 2:
                    continue

                geometry_key = min(coords, coords[::-1])

                if geometry_key in seen_closures:
                    continue

                seen_closures.add(geometry_key)

                closure_features.append({
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": coords
                    },
                    "properties": {}
                })

            if closure_features:
                folium.GeoJson(
                    {
                        "type": "FeatureCollection",
                        "features": closure_features
                    },
                    name=tr("Kapalı yol bağlantıları"),
                    style_function=lambda f: {
                        "color": "#FB7185",
                        "weight": 2.2,
                        "opacity": 0.85,
                        "dashArray": "5 4"
                    },
                    interactive=False
                ).add_to(closure_preview)

            with st.expander(
                tr("Simüle edilen kapalı yollar haritası")
            ):
                st_folium(
                    closure_preview,
                    height=440,
                    use_container_width=True,
                    returned_objects=[],
                    key="auto_closure_preview"
                )

        df = pd.DataFrame(st.session_state["route_rows"])
        df = df.sort_values("ETA (dk)", na_position="last")
        display_df = df.copy()

        for column in ["Mesafe (m)", "ETA (dk)", "Düğüm sayısı"]:
            if column in display_df.columns:
                display_df[column] = display_df[column].map(
                    lambda value: "—" if pd.isna(value) else f"{value:g}"
                )

        st.dataframe(
            tr(display_df),
            use_container_width=True,
            hide_index=True
        )

        eta_valid = df.dropna(subset=["ETA (dk)"])

        st.subheader(ui("Ekip sevk simülasyonu", "Team dispatch simulation"))
        st.caption(ui("Ekipler tahmini varış süresine göre sıralanır. Bu düğmeler gerçek ekipleri sevk etmez.", "Teams are ranked by estimated arrival time. These buttons do not dispatch real teams."))
        for rank, (_, team_row) in enumerate(eta_valid.iterrows(), 1):
            name = team_row["Ekip"]
            index = TEAM_NAMES.index(name)
            with st.container(border=True):
                a, b, c, d = st.columns([2, 2, 2, 3])
                a.markdown(f"**{rank}. {tr(name)}**")
                b.metric(ui("Mesafe", "Distance"), f"{team_row['Mesafe (m)']/1000:.2f} km")
                c.metric("ETA", f"{team_row['ETA (dk)']:.2f} {ui('dk','min')}")
                if d.button(ui("Ekibi yola çıkar", "Start team simulation"), key=f"dispatch_{index}", type="primary" if rank == 1 else "secondary", use_container_width=True):
                    try:
                        layer = next(x for x in st.session_state["route_layers"] if x["label"].startswith(name + " —"))
                        html = dispatch_animation(layer, incident, scenario_profile, network_mode, traffic_factor, name, TEAM_COLORS[index])
                        st.session_state["dispatch_map"] = (eta_signature, name, html)
                    except Exception as exc:
                        st.error(str(exc))
        if eta_valid.empty:
            st.warning(ui("Sevk edilebilecek ekip yok.", "No reachable team available."))
        saved_dispatch = st.session_state.get("dispatch_map")
        if saved_dispatch and saved_dispatch[0] == eta_signature:
            st.markdown(f"**{tr(saved_dispatch[1])} · {ui('Sevk animasyonu','Dispatch animation')}**")
            st.caption(ui("Oynatma 20 kat hızlandırılmıştır. Haritadaki hareket temsili olup canlı GPS değildir.", "Playback is accelerated 20×. Movement is simulated, not live GPS."))
            import streamlit.components.v1 as dispatch_components
            dispatch_components.html(saved_dispatch[2], height=520)
            if st.button(ui("Sevk görünümünü kapat", "Close dispatch view"), key="dispatch_clear"):
                st.session_state.pop("dispatch_map", None)
                st.rerun()
        if len(df) > len(eta_valid):
            st.caption(ui("Ulaşamayan ekipler: ", "Unreachable teams: ") + ", ".join(tr(x) for x in df.loc[df["ETA (dk)"].isna(), "Ekip"]))

        reachable = len(eta_valid)
        total_teams = len(teams)
        unreachable = total_teams - reachable

        accessibility = (
            reachable / total_teams
            if total_teams else 0.0
        )

        st.subheader(tr("Ekip Ulaşılabilirlik Analizi"))

        u1, u2, u3, u4 = st.columns(4)

        u1.metric(tr("Toplam ekip"), tr(total_teams))
        u2.metric(tr("Ulaşabilen"), tr(reachable))
        u3.metric(tr("Ulaşamayan"), tr(unreachable))
        u4.metric(
            tr("Ulaşılabilirlik"),
            tr(f"%{accessibility * 100:.0f}")
        )

        st.progress(accessibility)

        if reachable == 0:
            st.error(
                tr("KRİTİK ULAŞIM KESİNTİSİ: "
                "Hiçbir ekip mevcut simülasyon "
                "koşullarında afet noktasına ulaşamıyor.")
            )

        elif unreachable > 0:
            st.warning(
                tr("KISMİ ULAŞIM KESİNTİSİ: "
                f"{unreachable} ekip için rota bulunamadı.")
            )

        else:
            st.success(
                tr("Tüm ekipler simülasyon koşullarında "
                "afet noktasına ulaşabiliyor.")
            )


        if not eta_valid.empty:
            fastest = eta_valid.iloc[0]

            c1, c2, c3 = st.columns(3)

            c1.metric(
                tr("Önerilen ekip"),
                tr(fastest["Ekip"])
            )

            c2.metric(
                tr("Tahmini ulaşım süresi"),
                tr(f"{fastest['ETA (dk)']:.2f} dk")
            )

            c3.metric(
                tr("Trafik durumu"),
                tr(traffic if network_mode == "Araç" else "Yaya")
            )

            st.success(
                tr(f"Simülasyonda en hızlı tahmini ulaşım: "
                f"{fastest['Ekip']} | "
                f"{fastest['ETA (dk)']:.2f} dakika")
            )

        st.info(
            tr("ETA, hesaplanan en kısa rotanın yol türleri ve "
            "varsayımsal hızları üzerinden tahmin edilir. "
            "Canlı trafik veya gerçek müdahale süresi değildir.")
        )

        valid = df.dropna(subset=["Mesafe (m)"])

        if not valid.empty:
            best = valid.sort_values("Mesafe (m)").iloc[0]

            st.success(
                tr(f"Bu simülasyonda en kısa yol ağı mesafesi: "
                f"**{best['Ekip']} — {best['Mesafe (m)']:.1f} m**")
            )

            route_map = build_map(
                incident, teams, st.session_state.get("route_layers", [])
            )

            st_folium(
                route_map,
                height=480,
                use_container_width=True,
                returned_objects=[],
                key="route_map"
            )

        st.caption(
            tr("Mesafeler yol ağı uzunluğudur; trafik, ekip kapasitesi "
            "ve gerçek saha koşulları hesaba katılmaz.")
        )

       # PROFESYONEL PDF RAPORU
    st.subheader(tr("📄 Profesyonel Simülasyon Raporu"))

    if st.button(tr("PDF Raporunu Hazırla"), key="create_pdf"):

        if "route_rows" not in st.session_state:
            st.warning(tr("Önce rota analizini çalıştırmalısın."))
        else:
            buffer = BytesIO()

            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=40,
                leftMargin=40,
                topMargin=45,
                bottomMargin=50
            )

            # Türkçe karakter destekli, PDF içine gömülen yazı tipleri.
            font_dir = Path("/usr/share/fonts/truetype/dejavu")
            pdfmetrics.registerFont(TTFont("RescueSans", str(font_dir / "DejaVuSans.ttf")))
            pdfmetrics.registerFont(TTFont("RescueSansBold", str(font_dir / "DejaVuSans-Bold.ttf")))
            pdfmetrics.registerFontFamily("RescueSans", normal="RescueSans", bold="RescueSansBold", italic="RescueSans", boldItalic="RescueSansBold")
            styles = getSampleStyleSheet()
            for style in styles.byName.values():
                style.fontName = "RescueSansBold" if style.name.startswith("Heading") or style.name == "Title" else "RescueSans"
            elements = []

            # RENKLER
            navy = colors.HexColor("#142B4A")
            red = colors.HexColor("#C62828")
            light_blue = colors.HexColor("#EAF1F8")
            gray = colors.HexColor("#596579")

            # AFET BİLGİLERİ
            incident_title = escape(
                str(selected_incident.get("title", "Belirtilmemiş"))
            )

            incident_type = escape(
                str(selected_incident.get("incident_type", "Belirtilmemiş"))
            )

            # EN YAKIN EKİP
            valid_rows = [
                row for row in st.session_state["route_rows"]
                if row["Mesafe (m)"] is not None
            ]

            best_team = (
                min(valid_rows, key=lambda x: x["Mesafe (m)"])
                if valid_rows else None
            )

            # BAŞLIK
            title_style = styles["Title"]
            title_style.textColor = navy
            title_style.fontSize = 23

            elements.append(Paragraph(
                tr("ISPARTA RESCUE AI"),
                title_style
            ))

            subtitle_style = styles["Heading2"]
            subtitle_style.textColor = red

            elements.append(Paragraph(
                tr("AFET SİMÜLASYONU RAPORU"),
                subtitle_style
            ))

            elements.append(Spacer(1, 8))

            # SENARYO BİLGİLERİ
            elements.append(Paragraph(
                tr("<b>AFET SENARYOSU BİLGİLERİ</b>"),
                styles["Heading2"]
            ))

            info_data = [
                ["Senaryo adı", Paragraph(tr(incident_title) if scenario_title == "Isparta afet senaryosu" else incident_title, styles["Normal"])],
                ["Afet türü", Paragraph(tr(incident_type), styles["Normal"])],
                ["Enlem", f"{incident[0]:.6f}"],
                ["Boylam", f"{incident[1]:.6f}"],
                ["En yakın mahalle", nearest_neighborhood(incident)[0]],
                ["Merkeze uzaklık", neighborhood_distance_text(incident)],
                ["Konum doğruluğu", "Yaklaşık - kuş uçuşu"],

                ["Rapor tarihi", datetime.now().strftime("%d.%m.%Y %H:%M")]
            ]

            info_table = Table(
                tr(info_data),
                colWidths=[125, 355]
            )

            info_table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (-1, -1), "RescueSans"),
                ("FONTNAME", (0, 0), (0, -1), "RescueSansBold"),
                ("BACKGROUND", (0, 0), (0, -1), light_blue),
                ("TEXTCOLOR", (0, 0), (-1, -1), navy),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]))

            elements.append(info_table)
            elements.append(Spacer(1, 8))

            # EN YAKIN EKİP ÖZETİ
            elements.append(Paragraph(
                tr("<b>EN YAKIN EKİP ANALİZİ</b>"),
                styles["Heading2"]
            ))

            if best_team:
                summary_text = (
                    f"En kısa yol ağı mesafesine sahip ekip: "
                    f"<b>{escape(str(best_team['Ekip']))}</b><br/>"
                    f"Yol ağı mesafesi: "
                    f"<b>{best_team['Mesafe (m)']:.1f} metre</b>"
                )
            else:
                summary_text = (
                    "Rota bulunamadığı için en yakın ekip belirlenemedi."
                )

            summary_table = Table(
                tr([[Paragraph(tr(summary_text), styles["Normal"])]]),
                colWidths=[480]
            )

            summary_table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (-1, -1), "RescueSans"),
                ("BACKGROUND", (0, 0), (-1, -1), light_blue),
                ("BOX", (0, 0), (-1, -1), 1, navy),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]))

            elements.append(summary_table)
            elements.append(Spacer(1, 8))

            # EKİP SONUÇLARI
            elements.append(Paragraph(
                tr("<b>KURTARMA EKİPLERİ ULAŞIM TABLOSU</b>"),
                styles["Heading2"]
            ))

            table_data = [
                ["Kurtarma Ekibi", "Mesafe (m)", "ETA (dk)", "Durum"]
            ]

            for row in st.session_state["route_rows"]:
                table_data.append([
                    escape(str(row["Ekip"])),
                    (
                        f"{row['Mesafe (m)']:.1f}"
                        if row["Mesafe (m)"] is not None
                        else "-"
                    ),
                    (
                        f"{row['ETA (dk)']:.2f}"
                        if row.get("ETA (dk)") is not None
                        else "-"
                    ),
                    escape(str(row["Durum"]))
                ])

            result_table = Table(
                tr(table_data),
                colWidths=[135, 95, 90, 160],
                repeatRows=1
            )

            result_table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (-1, -1), "RescueSans"),
                ("FONTNAME", (0, 0), (-1, 0), "RescueSansBold"),
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, light_blue]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]))

            elements.append(result_table)
            elements.append(Spacer(1, 10))

            eta_rows = [
                row for row in st.session_state["route_rows"]
                if row.get("ETA (dk)") is not None
            ]

            if eta_rows:
                fastest_pdf = min(
                    eta_rows,
                    key=lambda row: row["ETA (dk)"]
                )

                elements.append(Paragraph(
                    tr("<b>TAHMİNİ MÜDAHALE SÜRESİ ANALİZİ</b>"),
                    styles["Heading2"]
                ))

                elements.append(Paragraph(
                    tr(f"En düşük tahmini süreye sahip ekip: {escape(str(fastest_pdf['Ekip']))}<br/>"
                    f"Tahmini ulaşım: {fastest_pdf['ETA (dk)']:.2f} dakika<br/>"
                    f"Ulaşım türü: {network_mode}<br/>"
                    f"Trafik: {traffic if network_mode == 'Araç' else 'Uygulanmaz'}<br/>"
                    "Süreler varsayımsal hızlara dayanır. "
                    "Gerçek müdahale süreleri değildir."),
                    styles["Normal"]
                ))

                elements.append(Spacer(1, 8))


            # GELISMIS PDF ANALIZI
            from reportlab.platypus import PageBreak

            elements.append(PageBreak())

            elements.append(Paragraph(
                tr("ISPARTA RESCUE AI"),
                title_style
            ))

            elements.append(Paragraph(
                tr("AFET ETKİSİ VE ULAŞILABİLİRLİK"),
                styles["Heading2"]
            ))

            elements.append(Spacer(1, 8))

            total_pdf = len(teams)
            reachable_pdf = len(eta_rows)

            accessibility_pdf = (
                reachable_pdf / total_pdf * 100
                if total_pdf else 0
            )

            closed_pdf = len(
                st.session_state.get(
                    "simulated_closed_roads", []
                )
            )

            disaster_data = [
                ["Afet şiddeti", f"{scenario_severity}/5"],
                [
                    "Etki yarıçapı",
                    f"{scenario_profile['radius']:.0f} m"
                ],
                [
                    "Azami model risk puanı",
                    f"{scenario_profile['risk']:.2f}/1.00"
                ],
                [
                    "Azami ek gecikme",
                    f"%{scenario_profile['delay'] * 100:.0f}"
                ],
                [
                    "Otomatik yol kapanması",
                    "Aktif" if auto_closures else "Pasif"
                ],
                [
                    "Kapalı yol bağlantısı (yönlü)",
                    str(closed_pdf)
                ],
                [
                    "Ulaşabilen ekip",
                    f"{reachable_pdf}/{total_pdf}"
                ],
                [
                    "Ulaşamayan ekip",
                    str(total_pdf - reachable_pdf)
                ],
                [
                    "Ulaşılabilirlik",
                    f"%{accessibility_pdf:.0f}"
                ],
                [
                    "Ulaşım türü",
                    network_mode
                ]
            ]

            disaster_table = Table(
                tr(disaster_data),
                colWidths=[220, 260]
            )

            disaster_table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (-1, -1), "RescueSans"),
                ("FONTNAME", (0, 0), (0, -1), "RescueSansBold"),
                ("BACKGROUND", (0, 0), (0, -1), light_blue),
                ("TEXTCOLOR", (0, 0), (-1, -1), navy),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5)
            ]))

            elements.append(disaster_table)
            elements.append(Spacer(1, 10))

            if reachable_pdf == 0:
                status_pdf = (
                    "KRİTİK ULAŞIM KESİNTİSİ: "
                    "Mevcut simülasyonda hiçbir ekip için "
                    "afet noktasına bağlantı bulunamadı."
                )
            elif reachable_pdf < total_pdf:
                status_pdf = (
                    "KISMİ ULAŞIM KESİNTİSİ: "
                    f"{total_pdf - reachable_pdf} ekip "
                    "için bağlantı bulunamadı."
                )
            else:
                status_pdf = (
                    "Tüm ekipler için simüle edilmiş "
                    "yol ağı bağlantısı mevcut."
                )

            elements.append(Paragraph(
                tr(f"<b>Durum değerlendirmesi:</b> {status_pdf}"),
                styles["Normal"]
            ))

            elements.append(Spacer(1, 10))

            elements.append(Paragraph(
                tr("ALTERNATİF ULAŞIM ANALİZİ"),
                styles["Heading2"]
            ))

            current_alt_signature = (
                tuple(incident),
                tuple(teams),
                network_dist,
                traffic,
                scenario_type,
                scenario_severity,
                auto_closures
            )

            alternative_pdf = st.session_state.get(
                "alternative_result"
            )

            if (
                alternative_pdf
                and st.session_state.get(
                    "alternative_signature"
                ) == current_alt_signature
            ):
                alt_rows_pdf = alternative_pdf["rows"]

                alt_table_data = [[
                    "Ulaşım",
                    "Erişim",
                    "Kapalı kesim",
                    "En düşük ETA"
                ]]

                for mode_pdf in ["Araç", "Yaya"]:
                    valid_mode_pdf = [
                        row for row in alt_rows_pdf
                        if row["Ulaşım"] == mode_pdf
                        and row.get("ETA (dk)") is not None
                    ]

                    min_eta_pdf = (
                        f"{min(row['ETA (dk)'] for row in valid_mode_pdf):.2f} dk"
                        if valid_mode_pdf else "-"
                    )

                    alt_table_data.append([
                        mode_pdf,
                        f"{len(valid_mode_pdf)}/{total_pdf}",
                        str(
                            alternative_pdf[
                                "closure_counts"
                            ].get(mode_pdf, 0)
                        ),
                        min_eta_pdf
                    ])

                alt_table = Table(
                    tr(alt_table_data),
                    colWidths=[100, 100, 130, 150],
                    repeatRows=1
                )

                alt_table.setStyle(TableStyle([
                    ("FONTNAME", (0, 0), (-1, -1), "RescueSans"),
                    ("FONTNAME", (0, 0), (-1, 0), "RescueSansBold"),
                    ("BACKGROUND", (0, 0), (-1, 0), navy),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                     [colors.white, light_blue]),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6)
                ]))

                elements.append(alt_table)
                elements.append(Spacer(1, 8))

                valid_alt_pdf = [
                    row for row in alt_rows_pdf
                    if row.get("ETA (dk)") is not None
                ]

                if valid_alt_pdf:
                    fastest_alt_pdf = min(
                        valid_alt_pdf,
                        key=lambda row: row["ETA (dk)"]
                    )

                    elements.append(Paragraph(
                        tr("<b>En düşük tahmini ulaşım süresi:</b> "
                        f"{escape(str(fastest_alt_pdf['Ekip']))} | "
                        f"{escape(str(fastest_alt_pdf['Ulaşım']))} | "
                        f"{fastest_alt_pdf['ETA (dk)']:.2f} dakika"),
                        styles["Normal"]
                    ))
                else:
                    elements.append(Paragraph(
                        tr("KRİTİK ERİŞİM KESİNTİSİ: "
                        "Araç ve yaya ağlarında bağlantı bulunamadı."),
                        styles["Normal"]
                    ))

            else:
                elements.append(Paragraph(
                    tr("Mevcut senaryo için alternatif ulaşım "
                    "analizi henüz çalıştırılmamıştır."),
                    styles["Normal"]
                ))

            elements.append(Spacer(1, 10))

            elements.append(Paragraph(
                tr("<b>Hesaplama yöntemi:</b> Yerel OpenStreetMap "
                "yol ağı, varsayımsal afet risk modeli, "
                "simüle edilen yol kapanmaları ve tahmini "
                "ulaşım hızları kullanılmıştır. Ağ dışındaki "
                "erişim mesafeleri hesaplamaya dahil değildir. "
                "Risk puanları gerçek tehlike olasılığı değildir."),
                styles["Normal"]
            ))

            elements.append(Spacer(1, 10))

            # EĞİTİM UYARISI
            warning_style = styles["Normal"]
            warning_style.textColor = red

            elements.append(Paragraph(
                tr("<b>ÖNEMLİ UYARI</b><br/>"
                "Bu rapor yalnızca eğitim ve araştırma amaçlı "
                "bir simülasyon çıktısıdır. Gerçek afet, acil durum "
                "ve kurtarma operasyonlarında kullanılamaz. "
                "Mesafeler gerçek zamanlı trafik ve saha koşullarını "
                "yansıtmaz."),
                warning_style
            ))

            # SAYFA ALTI
            def add_page_number(canvas, doc):
                canvas.saveState()
                canvas.setStrokeColor(navy)
                canvas.line(40, 40, A4[0] - 40, 40)
                canvas.setFont("RescueSans", 8)
                canvas.setFillColor(gray)
                canvas.drawString(
                    40, 27, tr("ISPARTA RESCUE AI | Eğitim Projesi")
                )
                canvas.drawRightString(
                    A4[0] - 40, 27, tr(f"Sayfa {doc.page}")
                )
                canvas.restoreState()

            doc.title = tr("ISPARTA RESCUE AI - Afet Simülasyonu Raporu")
            doc.author = "ISPARTA RESCUE AI"
            doc.subject = tr("Afet ve Kurtarma Operasyonları Simülasyonu")
            doc.creator = tr("ISPARTA RESCUE AI Raporlama Sistemi")
            doc.keywords = tr(["Isparta", "Rescue AI", "Afet", "ETA", "Simülasyon"])

            append_pdf_route_maps(elements, styles, st.session_state["active_graph"], incident, scenario_profile, teams, st.session_state.get("route_layers", []), st.session_state.get("simulated_closed_roads", []))

            doc.build(
                elements,
                onFirstPage=add_page_number,
                onLaterPages=add_page_number
            )

            st.success(tr("Profesyonel PDF raporu hazırlandı!"))

            st.download_button(
                tr("⬇️ Profesyonel PDF Raporunu İndir"),
                data=buffer.getvalue(),
                file_name="isparta_rescue_ai_profesyonel_rapor.pdf",
                mime="application/pdf"
            )

if selected_analysis == "closure":
    st.subheader(tr("Tek bir yol kesiminin kapanması senaryosu"))
    st.write(tr("Önce rota analizini çalıştır. Ardından seçilen ekibin rotasındaki bir yol kesimi geçici olarak kapatılarak alternatif aranır."))
    if "route_layers" not in st.session_state or not st.session_state.get("route_layers"):
        st.info(tr("Önce “Ekip ve rota analizi” sekmesinde rota hesapla."))
    else:
        route_layers = st.session_state["route_layers"]
        chosen_label = st.selectbox(tr("Kapatma senaryosu için ekip"), [x["label"] for x in route_layers], key="i18n_widget_1858", format_func=tr)
        chosen = next(x for x in route_layers if x["label"] == chosen_label)
        route = chosen["route"]
        if len(route) >= 3:
            edge_index = st.slider(tr("Kapatılacak yol kesimi (rota üzerindeki sıra)"), 1, len(route)-2, max(1, len(route)//2), key="i18n_widget_1862")
            if st.button(tr("Yol kapanmasını simüle et"), key="closure_run"):
                G = chosen["graph"].copy()
                u, v = route[edge_index-1], route[edge_index]
                for a, b in [(u, v), (v, u)]:
                    if G.has_edge(a, b):
                        G.remove_edges_from([(a, b, k) for k in list(G[a][b].keys())])
                try:
                    alternative = nx.shortest_path(G, route[0], route[-1], weight="length")
                    normal_m = route_length(chosen["graph"], route)
                    alt_m = route_length(G, alternative)
                    st.session_state["closure_result"] = {
                        "normal": normal_m, "alternative": alt_m,
                        "route": alternative, "graph": G, "team": chosen_label,
                    }
                except (nx.NetworkXNoPath, nx.NodeNotFound):
                    st.session_state["closure_result"] = {"error": "Bu yol kesimi kapatıldığında alternatif bağlantı bulunamadı."}
        result = st.session_state.get("closure_result")
        if result:
            if "error" in result:
                st.warning(tr(result["error"]))
            else:
                delta = result["alternative"] - result["normal"]
                c1, c2, c3 = st.columns(3)
                c1.metric(tr("Normal rota"), tr(f"{result['normal']:.0f} m"))
                c2.metric(tr("Alternatif rota"), tr(f"{result['alternative']:.0f} m"))
                c3.metric(tr("Mesafe farkı"), tr(f"{delta:+.0f} m"), tr(f"{(delta/result['normal']*100):+.1f}%"))
                closure_map = build_map(incident, teams, [
                    {"graph": result["graph"], "route": result["route"], "color": "orange",
                     "label": "Alternatif rota"}
                ])
                st_folium(closure_map, height=440, use_container_width=True, returned_objects=[], key="closure_map")
        else:
            st.caption(tr("Henüz kapanma sonucu yok."))


def build_risk_geojson(graph, incident, profile, closed_roads):
    features = []
    seen = set()

    def add_feature(coords, color, risk, closed=False):
        coordinates = [
            [float(lon), float(lat)]
            for lat, lon in coords
        ]

        if len(coordinates) < 2:
            return

        key = tuple(tuple(c) for c in coordinates)
        key = (min(key, key[::-1]), closed)

        if key in seen:
            return

        seen.add(key)

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": coordinates
            },
            "properties": {
                "color": color,
                "risk": round(risk, 3),
                "closed": closed
            }
        })

    for u, v, k, data in graph.edges(
        keys=True, data=True
    ):
        exposure = disaster_exposure(
            graph, u, v, incident, profile
        )

        if exposure <= 0:
            continue

        risk = profile["risk"] * exposure

        if risk < 0.25:
            color = "#22C55E"
        elif risk < 0.50:
            color = "#EAB308"
        elif risk < 0.75:
            color = "#F97316"
        else:
            color = "#EF4444"

        geometry = data.get("geometry")

        if getattr(geometry, "geom_type", None) == "LineString":
            coords = [
                (y, x) for x, y in geometry.coords
            ]
        else:
            coords = [
                (graph.nodes[u]["y"], graph.nodes[u]["x"]),
                (graph.nodes[v]["y"], graph.nodes[v]["x"])
            ]

        add_feature(coords, color, risk)

    for item in closed_roads:
        add_feature(
            item["coords"],
            "#FB7185",
            profile["risk"],
            closed=True
        )

    return {
        "type": "FeatureCollection",
        "features": features
    }


def risk_map_style(feature):
    props = feature["properties"]

    return {
        "color": props["color"],
        "weight": 2.2 if props["closed"] else 1.7,
        "opacity": 0.9 if props["closed"] else 0.85,
        "dashArray": "5 4" if props["closed"] else None
    }


def weighted_route_stats(graph, route, weight):
    length = 0.0
    exposure = 0.0

    for u, v in zip(route[:-1], route[1:]):
        edge = min(
            graph[u][v].values(),
            key=lambda d: float(d.get(weight, 1))
        )

        meters = float(edge.get("length", 0))

        length += meters
        exposure += meters * float(edge.get("risk", 0))

    return length, exposure / length if length else 0.0



if selected_analysis == "risk":
    st.subheader(tr("Afet Risk ve Tehlike Analizi"))

    st.caption(
        tr("ISPARTA RESCUE AI | Simülasyon risk haritası")
    )

    st.info(
        tr("Risk puanları afet merkezine olan uzaklık ve "
        "varsayımsal senaryo parametrelerinden hesaplanır. "
        "Gerçek afet tehlikesi veya güvenli yol garantisi değildir.")
    )

    active_graph = st.session_state.get("active_graph")

    if active_graph is None:
        st.info(tr("Önce rota analizini çalıştır."))

    else:
        closed_roads = st.session_state.get(
            "simulated_closed_roads", []
        )

        st.markdown(tr("""
        <div style="
            display:flex;
            flex-wrap:wrap;
            gap:16px;
            padding:14px;
            border:1px solid #334155;
            border-radius:10px;
            margin-bottom:12px;
        ">
            <span style="color:#22C55E">● Düşük risk</span>
            <span style="color:#EAB308">● Orta risk</span>
            <span style="color:#F97316">● Yüksek risk</span>
            <span style="color:#EF4444">● Çok yüksek risk</span>
            <span style="color:#FB7185">┄ Kapalı yol</span>
        </div>
        """), unsafe_allow_html=True)

        risk_map = build_map(
            incident,
            teams,
            radius_m=scenario_profile["radius"]
        )

        folium.Circle(
            incident,
            radius=scenario_profile["radius"],
            color=scenario_profile["color"],
            fill=False,
            weight=2,
            dash_array="5 5",
            interactive=False
        ).add_to(risk_map)

        risk_geojson = build_risk_geojson(
            active_graph,
            incident,
            scenario_profile,
            closed_roads
        )

        if risk_geojson["features"]:
            folium.GeoJson(
                risk_geojson,
                name=tr("Simülasyon risk katmanı"),
                style_function=risk_map_style,
                interactive=False
            ).add_to(risk_map)

        st_folium(
            risk_map,
            height=540,
            use_container_width=True,
            returned_objects=[],
            key=f"advanced_risk_map_{st.session_state['map_focus_version']}"
        )

        st.caption(
            tr("Renkli yollar simülasyon etki alanındadır. "
            "Gri yollar modelin etki alanı dışındadır.")
        )

        st.divider()

        st.subheader(tr("Risk ağırlıklı alternatif rota"))

        route_layers = st.session_state.get(
            "route_layers", []
        )

        if not route_layers:
            st.error(
                tr("Mevcut simülasyon koşullarında "
                "hiçbir ekip afet noktasına ulaşamıyor.")
            )

        else:
            chosen_label = st.selectbox(
                tr("Risk analizi yapılacak ekip"),
                [x["label"] for x in route_layers],
                key="risk_team", format_func=tr
            )

            chosen = next(
                x for x in route_layers
                if x["label"] == chosen_label
            )

            if st.button(
                tr("Risk ağırlıklı rotayı hesapla"),
                key="risk_run"
            ):
                G = chosen["graph"].copy()

                for u, v, k, data in G.edges(
                    keys=True, data=True
                ):
                    exposure = disaster_exposure(
                        G, u, v, incident, scenario_profile
                    )

                    risk = scenario_profile["risk"] * exposure

                    data["risk"] = risk
                    data["risk_cost"] = (
                        float(data.get("length", 1))
                        * (1 + risk * 4)
                    )

                try:
                    risk_route = nx.shortest_path(
                        G,
                        chosen["route"][0],
                        chosen["route"][-1],
                        weight="risk_cost"
                    )

                    normal_m, normal_risk = weighted_route_stats(
                        G, chosen["route"], "length"
                    )

                    risk_m, route_risk = weighted_route_stats(
                        G, risk_route, "risk_cost"
                    )

                    st.session_state["risk_result"] = {
                        "graph": G,
                        "route": risk_route,
                        "normal": chosen["route"],
                        "normal_m": normal_m,
                        "risk_m": risk_m,
                        "normal_risk": normal_risk,
                        "route_risk": route_risk,
                        "team": chosen_label
                    }

                except (nx.NetworkXNoPath, nx.NodeNotFound):
                    st.session_state.pop("risk_result", None)
                    st.error(tr("Risk ağırlıklı rota bulunamadı."))

            result = st.session_state.get("risk_result")

            if result and result.get("team") == chosen_label:
                a, b = st.columns(2)

                a.metric(
                    tr("Normal rota uzunluğu"),
                    tr(f"{result['normal_m']:.0f} m")
                )

                b.metric(
                    tr("Risk ağırlıklı rota uzunluğu"),
                    tr(f"{result['risk_m']:.0f} m")
                )

                c, d = st.columns(2)

                c.metric(
                    tr("Normal rota ortalama risk puanı"),
                    tr(f"{result['normal_risk']:.3f}")
                )

                d.metric(
                    tr("Alternatif rota ortalama risk puanı"),
                    tr(f"{result['route_risk']:.3f}")
                )

                normal_m = result["normal_m"]
                risk_m = result["risk_m"]

                extra_m = risk_m - normal_m

                extra_pct = (
                    extra_m / normal_m * 100
                    if normal_m > 0 else 0.0
                )

                normal_risk = result["normal_risk"]
                alternative_risk = result["route_risk"]

                risk_reduction = (
                    (normal_risk - alternative_risk)
                    / normal_risk * 100
                    if normal_risk > 0 else None
                )

                st.divider()

                st.subheader(tr("Rota Optimizasyon Performansı"))

                p1, p2, p3 = st.columns(3)

                p1.metric(
                    tr("Risk azalması"),
                    tr(f"%{risk_reduction:.2f}"
                    if risk_reduction is not None else "—")
                )

                p2.metric(
                    tr("Mesafe farkı"),
                    tr(f"{extra_m:+.0f} m")
                )

                p3.metric(
                    tr("Mesafe değişimi"),
                    tr(f"%{extra_pct:+.2f}")
                )

                if alternative_risk < normal_risk:
                    st.success(
                        tr("Risk ağırlıklı rota, simülasyon "
                        "modelinde daha düşük ortalama "
                        "risk puanı sağlamaktadır.")
                    )
                else:
                    st.info(
                        tr("Bu senaryoda daha düşük ortalama "
                        "risk puanına sahip rota bulunamadı.")
                    )

                st.markdown(tr("""
                <div style="
                    display:flex;
                    flex-wrap:wrap;
                    gap:24px;
                    padding:14px;
                    border:1px solid #334155;
                    border-radius:10px;
                    margin-bottom:12px;
                ">
                    <span style="color:#F59E0B">
                        ━ Normal rota
                    </span>
                    <span style="color:#22D3EE">
                        ━ Risk ağırlıklı rota
                    </span>
                </div>
                """), unsafe_allow_html=True)

                comparison_map = build_map(
                    incident,
                    teams,
                    [
                        {
                            "graph": result["graph"],
                            "route": result["normal"],
                            "color": "#F59E0B",
                            "label": "Normal rota"
                        },
                        {
                            "graph": result["graph"],
                            "route": result["route"],
                            "color": "#22D3EE",
                            "label": "Risk ağırlıklı rota"
                        }
                    ],
                    radius_m=scenario_profile["radius"]
                )

                st_folium(
                    comparison_map,
                    height=540,
                    use_container_width=True,
                    returned_objects=[],
                    key=(
                        f"risk_compare_v92_"
                        f"{st.session_state['map_focus_version']}_"
                        f"{chosen_label}"
                    )
                )

                st.caption(
                    tr("Risk puanları varsayımsal simülasyon "
                    "değerleridir. Gerçek güvenli geçiş "
                    "veya müdahale garantisi değildir.")
                )



if selected_analysis == "coverage":
    st.subheader(tr("Ekip Koordinasyon ve Kapsama Merkezi"))
    st.caption(tr("ISPARTA RESCUE AI | Mekânsal görev bölgesi analizi"))

    try:
        lat0, lon0 = CENTER
        scale = 111.0 * math.cos(math.radians(lat0))
        pad = radius * 2.2

        region_colors = [
            "#3B82F6",
            "#22C55E",
            "#A855F7",
            "#F43F5E"
        ]

        def to_geo(x, y):
            return (lat0 + y / 111.0, lon0 + x / scale)

        xy = [
            ((lon-lon0)*scale, (lat-lat0)*111.0)
            for lat, lon in teams
        ]

        def clip_polygon(poly, a, b, c):
            result = []
            for u, v in zip(poly, poly[1:] + poly[:1]):
                fu = a*u[0] + b*u[1] - c
                fv = a*v[0] + b*v[1] - c
                if fu <= 0:
                    result.append(u)
                if (fu <= 0) != (fv <= 0):
                    t = fu / (fu-fv)
                    result.append((
                        u[0]+t*(v[0]-u[0]),
                        u[1]+t*(v[1]-u[1])
                    ))
            return result

        from branca.element import Element
        from shapely.geometry import LineString, box

        m = folium.Map(
            location=CENTER,
            zoom_start=13,
            tiles="OpenStreetMap",
            control_scale=True,
            prefer_canvas=True
        )

        m.get_root().header.add_child(Element(tr("""
        <style>
        .leaflet-container {
            background: #0B1526 !important;
        }
        .leaflet-control-scale-line {
            background: #152238 !important;
            color: white !important;
            border-color: #94A3B8 !important;
        }
        </style>
        """)))

        m.get_root().html.add_child(Element(tr("""
        <div style="
            position:absolute;
            bottom:10px;
            right:10px;
            z-index:9999;
            background:#0B1526;
            color:#CBD5E1;
            padding:5px 10px;
            font-size:11px;
            border-radius:5px;
        ">
            Harita / Map |
            <a href="https://www.openstreetmap.org/copyright"
               style="color:#93C5FD">
               OpenStreetMap contributors
            </a>
        </div>
        """)))

        areas = []

        for i, (x, y) in enumerate(xy):
            poly = [
                (-pad,-pad), (pad,-pad),
                (pad,pad), (-pad,pad)
            ]

            for j, (qx,qy) in enumerate(xy):
                if i == j:
                    continue
                poly = clip_polygon(
                    poly,
                    2*(qx-x),
                    2*(qy-y),
                    qx*qx+qy*qy-x*x-y*y
                )

            area = abs(sum(
                u[0]*v[1]-v[0]*u[1]
                for u,v in zip(poly,poly[1:]+poly[:1])
            )) / 2

            areas.append(area)

            folium.Polygon(
                locations=[to_geo(a,b) for a,b in poly],
                color=region_colors[i],
                weight=3,
                fill=True,
                fill_color=region_colors[i],
                fill_opacity=0.16,
                tooltip=tr(f"{TEAM_NAMES[i]} | {area:.2f} km²"),
                popup=folium.Popup(
                    tr(f"<b>{TEAM_NAMES[i]}</b><br>"
                    f"Geometrik kapsama: {area:.2f} km²"),
                    max_width=250
                )
            ).add_to(m)

            folium.Marker(
                teams[i],
                tooltip=tr(TEAM_NAMES[i]),
                icon=folium.DivIcon(
                    icon_size=(46,46),
                    icon_anchor=(23,23),
                    html=f"""
                    <div style="
                        width:46px;height:46px;
                        background:{region_colors[i]};
                        border:3px solid white;
                        border-radius:50%;
                        color:white;
                        display:flex;
                        align-items:center;
                        justify-content:center;
                        font-size:26px;
                        font-weight:bold;
                        box-shadow:0 0 18px {region_colors[i]};
                    ">+</div>
                    """
                ),
                popup=folium.Popup(
                    tr(f"<b>{TEAM_NAMES[i]}</b><br>"
                    f"Varsayımsal ekip konumu<br>"
                    f"Bölge alanı: {area:.2f} km²"),
                    max_width=250
                )
            ).add_to(m)

        folium.Marker(
            incident,
            tooltip=tr("Afet noktası"),
            icon=folium.Icon(
                color="red",
                icon="warning-sign"
            )
        ).add_to(m)

        m.fit_bounds(
            [to_geo(-pad,-pad), to_geo(pad,pad)],
            padding=(20,20), max_zoom=13
        )

        cols = st.columns(3)
        cols[0].metric(tr("Kurtarma ekibi"), tr(len(teams)))
        cols[1].metric(tr("Toplam analiz alanı"), tr(f"{sum(areas):.1f} km²"))
        cols[2].metric(tr("Görev bölgesi"), tr(len(areas)))

        add_neighborhood_labels(m)

        st_folium(
            m,
            height=560,
            use_container_width=True,
            returned_objects=[],
            key="professional_coverage_map"
        )

        cards = st.columns(4)

        for i, col in enumerate(cards):
            with col:
                st.markdown(tr(f"""
                <div style="
                    background:rgba(8,20,40,0.95);
                    border:1px solid {region_colors[i]};
                    border-top:4px solid {region_colors[i]};
                    border-radius:12px;
                    padding:18px;
                    text-align:center;
                    color:white;
                ">
                    <div style="font-size:13px;color:#CBD5E1;">
                        KURTARMA BİRİMİ
                    </div>
                    <div style="font-size:23px;font-weight:bold;">
                        {TEAM_NAMES[i]}
                    </div>
                    <div style="font-size:25px;color:{region_colors[i]};">
                        {areas[i]:.2f} km²
                    </div>
                    <div style="font-size:12px;color:#94A3B8;">
                        Geometrik kapsama alanı
                    </div>
                </div>
                """), unsafe_allow_html=True)

        st.info(
            tr("Görev bölgeleri Voronoi yöntemiyle hesaplanan "
            "varsayımsal geometrik alanlardır. Gerçek operasyon "
            "sınırlarını veya müdahale sürelerini göstermez.")
        )

    except Exception as exc:
        st.error(tr(f"Bölgeleme çizilemedi: {exc}"))





if selected_analysis == "alternative":
    st.subheader(tr("Alternatif Ulaşım ve Erişim Merkezi"))

    st.caption(
        tr("ISPARTA RESCUE AI | Çok modlu ulaşım simülasyonu")
    )

    st.info(
        tr("Araç ve yaya yol ağları aynı afet senaryosu "
        "altında ayrı ayrı değerlendirilir.")
    )

    alternative_signature = (
        tuple(incident),
        tuple(teams),
        network_dist,
        traffic,
        scenario_type,
        scenario_severity,
        auto_closures
    )

    if st.session_state.get(
        "alternative_signature"
    ) != alternative_signature:
        st.session_state.pop(
            "alternative_result", None
        )

    if st.button(
        tr("Alternatif ulaşımı analiz et"),
        type="primary",
        key="alternative_run"
    ):
        st.session_state.pop(
            "alternative_result", None
        )

        try:
            with st.spinner(
                tr("Araç ve yaya yol ağları analiz ediliyor...")
            ):
                results = []
                layers = []
                closure_counts = {}

                for mode in ["Araç", "Yaya"]:
                    original = get_network(
                        mode, network_dist
                    )

                    target = nearest_node(
                        original, *incident
                    )

                    if auto_closures:
                        G, closed = simulate_road_closures(
                            original,
                            incident,
                            scenario_profile,
                            scenario_severity
                        )
                    else:
                        G = original
                        closed = []

                    closure_counts[mode] = len(closed)

                    for i, team in enumerate(teams):
                        start = nearest_node(
                            original, *team
                        )

                        try:
                            route = nx.shortest_path(
                                G,
                                start,
                                target,
                                weight="length"
                            )

                            distance = route_length(
                                G, route
                            )

                            eta = estimate_eta(
                                G,
                                route,
                                mode,
                                traffic_factor,
                                incident,
                                scenario_profile
                            )

                            results.append({
                                "Ekip": TEAM_NAMES[i],
                                "Ulaşım": mode,
                                "Mesafe (m)": round(distance, 1),
                                "ETA (dk)": eta,
                                "Durum": "Rota bulundu"
                            })

                            layers.append({
                                "graph": G,
                                "route": route,
                                "color": TEAM_COLORS[i],
                                "label": (
                                    f"{TEAM_NAMES[i]} | "
                                    f"{mode} | {eta:.2f} dk"
                                ),
                                "mode": mode
                            })

                        except (
                            nx.NetworkXNoPath,
                            nx.NodeNotFound
                        ):
                            results.append({
                                "Ekip": TEAM_NAMES[i],
                                "Ulaşım": mode,
                                "Mesafe (m)": None,
                                "ETA (dk)": None,
                                "Durum": "Bağlantı bulunamadı"
                            })

                st.session_state["alternative_result"] = {
                    "rows": results,
                    "layers": layers,
                    "closure_counts": closure_counts
                }

                st.session_state[
                    "alternative_signature"
                ] = alternative_signature

        except Exception as exc:
            st.error(
                tr(f"Alternatif ulaşım analizi başarısız: {exc}")
            )

    alternative = st.session_state.get(
        "alternative_result"
    )

    if alternative:
        alt_df = pd.DataFrame(
            alternative["rows"]
        )

        drive_df = alt_df[
            alt_df["Ulaşım"] == "Araç"
        ].dropna(subset=["ETA (dk)"])

        walk_df = alt_df[
            alt_df["Ulaşım"] == "Yaya"
        ].dropna(subset=["ETA (dk)"])

        total = len(teams)

        a, b = st.columns(2)

        with a:
            st.markdown(tr("### 🚑 Araç ulaşımı"))

            st.metric(
                tr("Ulaşabilen ekip"),
                tr(f"{len(drive_df)}/{total}")
            )

            st.progress(
                len(drive_df) / total if total else 0.0
            )

            st.metric(
                tr("Kapalı yol bağlantısı (yönlü)"),
                tr(alternative["closure_counts"]["Araç"])
            )

            if not drive_df.empty:
                st.metric(
                    tr("En düşük ETA"),
                    tr(f"{drive_df['ETA (dk)'].min():.2f} dk")
                )
            else:
                st.error(tr("Araç bağlantısı bulunamadı."))

        with b:
            st.markdown(tr("### 🚶 Yaya ulaşımı"))

            st.metric(
                tr("Ulaşabilen ekip"),
                tr(f"{len(walk_df)}/{total}")
            )

            st.progress(
                len(walk_df) / total if total else 0.0
            )

            st.metric(
                tr("Kapalı yol bağlantısı (yönlü)"),
                tr(alternative["closure_counts"]["Yaya"])
            )

            if not walk_df.empty:
                st.metric(
                    tr("En düşük ETA"),
                    tr(f"{walk_df['ETA (dk)'].min():.2f} dk")
                )
            else:
                st.error(tr("Yaya bağlantısı bulunamadı."))

        st.divider()

        st.subheader(tr("Karşılaştırmalı ulaşım sonuçları"))

        alt_display = alt_df.sort_values(
            "ETA (dk)",
            na_position="last"
        ).copy()

        for column in ["Mesafe (m)", "ETA (dk)"]:
            alt_display[column] = alt_display[column].map(
                lambda value: "—" if pd.isna(value) else f"{value:g}"
            )

        st.dataframe(
            tr(alt_display),
            use_container_width=True,
            hide_index=True
        )

        valid_alt = alt_df.dropna(
            subset=["ETA (dk)"]
        )

        if valid_alt.empty:
            st.error(
                tr("KRİTİK ERİŞİM KESİNTİSİ: "
                "Simülasyonda araç veya yaya "
                "bağlantısı bulunamadı.")
            )

        else:
            best_alt = valid_alt.sort_values(
                "ETA (dk)"
            ).iloc[0]

            c1, c2, c3 = st.columns(3)

            c1.metric(
                tr("En hızlı ekip"),
                tr(best_alt["Ekip"])
            )

            c2.metric(
                tr("Ulaşım yöntemi"),
                tr(best_alt["Ulaşım"])
            )

            c3.metric(
                tr("Tahmini süre"),
                tr(f"{best_alt['ETA (dk)']:.2f} dk")
            )

            if drive_df.empty and not walk_df.empty:
                st.warning(
                    tr("Araç bağlantısı bulunamadı. "
                    "Yaya ağında simüle edilmiş "
                    "alternatif bağlantılar mevcut.")
                )

            st.subheader(tr("Alternatif güzergâh haritası"))

            selected_mode = st.radio(
                tr("Haritada gösterilecek ulaşım türü"),
                ["Araç", "Yaya"],
                horizontal=True,
                key="alternative_map_mode", format_func=tr
            )

            selected_layers = [
                item for item in alternative["layers"]
                if item["mode"] == selected_mode
            ]

            alternative_map = build_map(
                incident,
                teams,
                selected_layers,
                radius_m=scenario_profile["radius"]
            )

            folium.Circle(
                incident,
                radius=scenario_profile["radius"],
                color=scenario_profile["color"],
                fill=False,
                weight=2,
                dash_array="5 5",
                interactive=False
            ).add_to(alternative_map)

            st_folium(
                alternative_map,
                height=500,
                use_container_width=True,
                returned_objects=[],
                key=f"alternative_transport_map_{st.session_state['map_focus_version']}_{selected_mode}"
            )

        st.caption(
            tr("ETA değerleri en kısa ağ rotaları üzerinden "
            "hesaplanan varsayımsal sürelerdir. "
            "Araç ve yaya ağlarının geometrileri farklı olabilir. "
            "Yaya bağlantısı gerçek güvenli geçiş garantisi değildir. "
            "Ağ dışındaki erişim mesafeleri ETA hesabına dahil değildir. "
            "Bu sistem gerçek acil müdahale yönlendirmesi için kullanılmaz.")
        )

def make_v2_pdf(graph,closed,lines,rows,incident,profile,teams,destinations,starts):
    from reportlab.platypus import Image, PageBreak
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    fig,ax=plt.subplots(figsize=(8,7))
    segments=[]; palette=[]
    for u,v,k,d in graph.edges(keys=True,data=True):
        coords=route_coords(graph,[u,v]); segments.append([(x,y) for y,x in coords]); risk=profile['risk']*disaster_exposure(graph,u,v,incident,profile)
        palette.append('#dc2626' if risk>=.75 else '#f59e0b' if risk>=.25 else '#cbd5e1')
    ax.add_collection(LineCollection(segments,colors=palette,linewidths=.6)); ax.autoscale()
    for c in closed:
        ax.plot([p[1] for p in c['coords']],[p[0] for p in c['coords']],color='black',lw=1)
    for coords in lines: ax.plot([p[1] for p in coords],[p[0] for p in coords],color='blue',lw=2)
    for j,(_,p,name,cap) in destinations.items(): ax.scatter(p[1],p[0],c='green',marker='s'); ax.annotate(str(j+1),(p[1],p[0]))
    for i,p in enumerate(teams): ax.scatter(p[1],p[0],c='purple',marker='^'); ax.annotate(f'E{i+1}',(p[1],p[0]))
    ax.scatter(incident[1],incident[0],c='red',marker='x'); ax.set_title('Isparta | Simülasyon risk ve tahliye haritası'); ax.set_xlabel('Boylam'); ax.set_ylabel('Enlem'); ax.set_aspect(1/math.cos(math.radians(incident[0])))
    img=BytesIO(); fig.savefig(img,format='png',dpi=150,bbox_inches='tight'); plt.close(fig); img.seek(0)
    buf=BytesIO(); styles=getSampleStyleSheet()
    import matplotlib.font_manager as fm
    font=fm.findfont('DejaVu Sans'); pdfmetrics.registerFont(TTFont('V2Sans',font))
    for s in styles.byName.values(): s.fontName='V2Sans'
    story=[Paragraph('ISPARTA RESCUE AI 2.0',styles['Title']),Paragraph('Mekânsal Afet Değerlendirme Raporu',styles['Heading2']),Paragraph('Araştırma simülasyonu — gerçek afet tahmini veya tahliye talimatı değildir.',styles['Normal']),Spacer(1,10),Image(img,width=460,height=400),Paragraph('Kırmızı/turuncu: model riski; siyah: kapanma; mavi: tahliye; yeşil: örnek alan; mor: ekip. Yol verisi: OpenStreetMap contributors.',styles['Normal']),PageBreak(),Paragraph('Kapasite kısıtlı tahsis sonuçları',styles['Heading2'])]
    for r in rows: story.append(Paragraph(escape(f'Düğüm {r[0]} → {r[1]} | {r[2]} kişi | {r[3]} m | {r[4]} düğüm'),styles['Normal']))
    story.append(Paragraph('Ekip konumları (tıklanabilir)',styles['Heading2']))
    for i,p in enumerate(teams): story.append(Paragraph(f'<link href="https://www.openstreetmap.org/?mlat={p[0]}&amp;mlon={p[1]}#map=16/{p[0]}/{p[1]}" color="blue">Ekip {i+1} — haritada aç</link>',styles['Normal']))
    append_pdf_route_maps(story, styles, graph, incident, profile, teams, [], closed, destinations, starts, [(coords, f"Tahliye güzergâhı {i+1}") for i,coords in enumerate(lines)])
    SimpleDocTemplate(buf,pagesize=A4).build(story); return buf.getvalue()


# V2: Graf teorisi tabanlı tahliye ve raporlama
if selected_analysis == "v2":
    st.header('Kapasite Kısıtlı Mekânsal Tahsis ve Topolojik Ağ Analizi')
    st.caption(f'Mekânsal afet senaryosu: {scenario_type} | Merkez: {incident[0]:.5f}, {incident[1]:.5f} | Etki yarıçapı: {scenario_profile["radius"]} m')
    st.warning('Isparta araştırma simülasyonu: alanlar, nüfus ve riskler varsayımsaldır; gerçek tahliye talimatı değildir.')
    areas = st.data_editor(pd.DataFrame([
        {'Alan':'Işıkkent örnek alanı','Enlem':37.755,'Boylam':30.535,'Kapasite':500},
        {'Alan':'Çünür örnek alanı','Enlem':37.800,'Boylam':30.535,'Kapasite':700},
        {'Alan':'Merkez örnek alanı','Enlem':37.770,'Boylam':30.565,'Kapasite':400},
    ]), num_rows='dynamic', key='v2_areas')
    origins = st.data_editor(pd.DataFrame([{'Enlem':incident[0]+0.008,'Boylam':incident[1]+0.008,'Kişi':250}, {'Enlem':37.780,'Boylam':30.550,'Kişi':350}]), num_rows='dynamic', key='v2_origins')
    alpha = st.slider('Risk ağırlığı (α)',0.0,10.0,4.0,key='v2_alpha')
    team_choice = st.radio('Ekip konumu — haritada aç',TEAM_NAMES,horizontal=True,key='v2_team')
    team_point = teams[TEAM_NAMES.index(team_choice)]
    tm = folium.Map(location=team_point,zoom_start=15)
    folium.Marker(team_point,tooltip=team_choice).add_to(tm)
    st_folium(tm,height=280,use_container_width=True,returned_objects=[],key='v2_team_map')
    if st.button('Düğüm tabanlı tahliye ve risk analizi',key='v2_run'):
        st.session_state.pop('v2_pdf',None)
        st.session_state.pop('v2_html',None)
        try:
            G0 = get_network('Yaya',network_dist)
            G, closed = simulate_road_closures(G0,incident,scenario_profile,scenario_severity) if auto_closures else (G0.copy(),[])
            for u,v,k,d in G.edges(keys=True,data=True):
                d['v2risk'] = scenario_profile['risk']*disaster_exposure(G,u,v,incident,scenario_profile)
                d['v2cost'] = max(0.01,float(d.get('length',1)))*(1+alpha*d['v2risk'])
            # Yüksek riskli bağlantılar araştırma senaryosunda dışlanır.
            excluded = [(u,v,k) for u,v,k,d in G.edges(keys=True,data=True) if d['v2risk']>=0.75]
            for u,v,k in excluded:
                closed.append({'u':u,'v':v,'key':k,'coords':route_coords(G,[u,v])})
            G.remove_edges_from(excluded)
            F=nx.DiGraph(); F.add_node('source',demand=0); F.add_node('sink',demand=0)
            paths={}; total=0; destinations={}; starts={}
            for j,a in areas.dropna().iterrows():
                p=(float(a['Enlem']),float(a['Boylam'])); cap=max(0,int(a['Kapasite']))
                n=nearest_node(G,*p)
                if haversine_m(p,route_coords(G,[n])[0])>300 or haversine_m(p,incident)<scenario_profile['radius']*0.5: continue
                destinations[j]=(n,p,str(a['Alan']),cap); F.add_edge(('a',j),'sink',capacity=cap,weight=0)
            for i,o in origins.dropna().iterrows():
                p=(float(o['Enlem']),float(o['Boylam'])); count=max(0,int(o['Kişi'])); total+=count
                n=nearest_node(G,*p); starts[i]=p
                F.add_edge('source',('o',i),capacity=count,weight=0)
                F.add_edge(('o',i),'sink',capacity=count,weight=10**9)
                if haversine_m(p,route_coords(G,[n])[0])>300: continue
                dist, routes=nx.single_source_dijkstra(G,n,weight='v2cost')
                for j,(dest,_,_,cap) in destinations.items():
                    if dest in dist:
                        F.add_edge(('o',i),('a',j),capacity=count,weight=min(10**8,round(dist[dest])))
                        paths[i,j]=routes[dest]
            F.nodes['source']['demand']=-total; F.nodes['sink']['demand']=total
            flow=nx.min_cost_flow(F); rows=[]; lines=[]
            m=folium.Map(location=incident,zoom_start=13)
            folium.GeoJson(build_risk_geojson(G0,incident,scenario_profile,closed),style_function=risk_map_style).add_to(m)
            folium.Circle(incident,radius=scenario_profile['radius'],color='red',fill=True,fill_opacity=.08,tooltip='Varsayımsal afet etkisi').add_to(m)
            for j,(_,p,name,cap) in destinations.items(): folium.Marker(p,tooltip=f'{name} | {cap}',icon=folium.Icon(color='green')).add_to(m)
            for i,p in starts.items():
                folium.Marker(p,tooltip=f'Nüfus düğümü {i+1}').add_to(m)
                for j,(_,_,name,_) in destinations.items():
                    count=flow[('o',i)].get(('a',j),0)
                    if count:
                        route=paths[i,j]; coords=route_coords(G,route); lines.append(coords)
                        folium.PolyLine(coords,color='blue',weight=4,tooltip=f'{count} kişi → {name}').add_to(m)
                        rows.append([str(i+1),name,count,round(sum(float(min(G[u][v].values(),key=lambda d:d['v2cost']).get('length',0)) for u,v in zip(route[:-1],route[1:]))),len(route)])
                if flow[('o',i)].get('sink',0): rows.append([str(i+1),'Atanamadı',flow[('o',i)]['sink'],None,None])
            st.dataframe(pd.DataFrame(rows,columns=['Nüfus düğümü','Alan','Kişi','Mesafe (m)','Düğüm']),use_container_width=True)
            st.caption(f'Graf: {G.number_of_nodes()} düğüm, {G.number_of_edges()} bağlantı. Minimum Cost Flow; Dijkstra. Atanamayan: {sum(r[2] for r in rows if r[1]=="Atanamadı")} kişi.')
            st_folium(m,height=550,use_container_width=True,returned_objects=[],key='v2_evac_map')
            st.session_state['v2_html']=m.get_root().render()
            st.session_state['v2_pdf']=make_v2_pdf(G0,closed,lines,rows,incident,scenario_profile,teams,destinations,starts)
        except Exception as exc: st.error(f'Analiz tamamlanamadı: {exc}')
    if 'v2_pdf' in st.session_state:
        st.download_button('Son hesaplanan senaryonun haritalı PDF raporu',st.session_state['v2_pdf'],'isparta_afet_raporu.pdf','application/pdf',key='v2_pdf_dl')
        st.download_button('Son hesaplanan interaktif harita',st.session_state['v2_html'],'isparta_harita.html','text/html',key='v2_html_dl')

# V12 — additional visual and analytical tools (same scenario and road graph).
@st.cache_data(ttl=86400, show_spinner=False)
def rescue_buildings(lat, lon):
    data = ox.features_from_point((lat, lon), tags={'building': True}, dist=700)
    result = []
    for _, row in data.iterrows():
        geom = row.geometry
        if geom is None or geom.geom_type not in ('Polygon','MultiPolygon'): continue
        try:
            h = float(str(row.get('height','')).replace(' m',''))
            if not math.isfinite(h) or h <= 0: raise ValueError()
        except (ValueError, TypeError):
            try:
                h = float(row.get('building:levels', 3))*3
                if not math.isfinite(h) or h <= 0: raise ValueError()
            except (ValueError, TypeError): h = 9
        for poly in ([geom] if geom.geom_type == 'Polygon' else geom.geoms):
            result.append({'polygon': [[float(x),float(y)] for x,y in poly.exterior.coords], 'height': min(h,150)})
    return result


def rescue_compare(G, start, end):
    speeds = {'motorway':60,'trunk':60,'primary':50,'secondary':40,'tertiary':30,'residential':25,'living_street':15,'service':15}
    def edge_cost(u,v,d):
        length = float(d.get('length',0))
        road = d.get('highway','residential')
        speed = 4.5 if network_mode == 'Yaya' else min(speeds.get(str(h),25) for h in (road if isinstance(road,list) else [road]))
        exposure = disaster_exposure(G,u,v,incident,scenario_profile)*scenario_profile['risk']
        seconds = length/(speed/3.6)*(1 if network_mode=='Yaya' else traffic_factor)*(1+scenario_profile['delay']*disaster_exposure(G,u,v,incident,scenario_profile))
        return length,seconds,length*exposure
    output=[]
    for idx, label, color in [(0,ui('En kısa','Shortest'),'#38bdf8'),(1,ui('En hızlı','Fastest'),'#fbbf24'),(2,ui('Düşük model riski','Lower model risk'),'#34d399')]:
        def cost(u,v,edges):
            return min((lambda x: x[idx] if idx != 2 else x[2]*10+x[0])(edge_cost(u,v,d)) for d in edges.values())
        route=nx.shortest_path(G,start,end,weight=cost)
        totals=[0.,0.,0.]; coords=[]; segments=[]
        for u,v in zip(route[:-1],route[1:]):
            edges=G.get_edge_data(u,v)
            d=min(edges.values(),key=lambda d: (lambda x: x[idx] if idx!=2 else x[2]*10+x[0])(edge_cost(u,v,d)))
            values=edge_cost(u,v,d)
            totals=[a+b for a,b in zip(totals,values)]
            geom=d.get('geometry')
            pts=[(float(y),float(x)) for x,y in geom.coords] if geom is not None and geom.geom_type=='LineString' else route_coords(G,[u,v])
            if haversine_m(pts[0],route_coords(G,[u])[0])>haversine_m(pts[-1],route_coords(G,[u])[0]): pts.reverse()
            coords.extend(pts); segments.append((pts,values[1]))
        if not coords: coords=route_coords(G,route)
        output.append((label,color,totals,coords,segments))
    return output

if selected_analysis == "3d":
    st.subheader(ui('3D Isparta haritası','3D Isparta map'))
    st.caption(ui('OpenStreetMap bina izleri; yükseklik etiketi yoksa kat sayısı × 3 m veya 9 m varsayılır. Arazi düz kabul edilir; gerçek yükselti modeli değildir.','OSM building footprints; missing heights are estimated from levels × 3 m or 9 m. Flat ground, not a real elevation model.'))
    if st.button(ui('3D haritayı yükle','Load 3D map'),key='rescue_3d_load'):
        st.session_state['rescue_3d_location']=tuple(incident)
    if st.session_state.get('rescue_3d_location')==tuple(incident):
        try:
            import pydeck as pdk
            buildings=rescue_buildings(*incident)
            if not buildings: st.warning(ui('Bu alanda bina verisi bulunamadı.','No building data found in this area.'))
            ring=[[incident[1]+scenario_profile['radius']/111000/math.cos(math.radians(incident[0]))*math.cos(a*math.pi/90),incident[0]+scenario_profile['radius']/111000*math.sin(a*math.pi/90)] for a in range(181)]
            layers=[pdk.Layer('PolygonLayer',[{'polygon':ring}],get_polygon='polygon',get_fill_color=[230,70,70,65],get_line_color=[230,70,70,220],stroked=True),pdk.Layer('PolygonLayer',buildings,get_polygon='polygon',get_elevation='height',extruded=True,get_fill_color=[90,165,190,200],pickable=True),pdk.Layer('ScatterplotLayer',[{'position':[incident[1],incident[0]],'color':[255,75,75]}]+[{'position':[p[1],p[0]],'color':[50,220,170]} for p in teams],get_position='position',get_fill_color='color',get_radius=35)]
            st.pydeck_chart(pdk.Deck(layers=layers,initial_view_state=pdk.ViewState(latitude=incident[0],longitude=incident[1],zoom=15,pitch=55,bearing=25),map_style=None,tooltip={'text':'Height (m): {height}'}))
            st.caption(f'OpenStreetMap · {len(buildings)} '+ui('bina geometrisi','building geometries'))
        except Exception as exc: st.error(ui('3D harita yüklenemedi: ','3D map could not load: ')+str(exc))

if selected_analysis == "compare":
    st.subheader(ui('Üç farklı rota karşılaştırması','Three-way route comparison'))
    st.caption(ui('Aynı ekip, hedef ve açık yol ağı kullanılır. Risk maliyeti = mesafe + 10 × risk ağırlıklı mesafe. Gerçek güvenlik garantisi değildir.','Same team, destination and open road network. Risk cost = distance + 10 × risk-weighted distance. Not a safety guarantee.'))
    G=st.session_state.get('active_graph')
    if G is None: st.info(ui('Önce Ekip ve rota analizi sekmesinde rota analizini çalıştır.','Run team route analysis first.'))
    else:
        team_index=st.selectbox(ui('Karşılaştırılacak ekip','Team to compare'),range(len(teams)),format_func=lambda i:tr(TEAM_NAMES[i]),key='rescue_compare_team')
        try:
            comparison=rescue_compare(G,nearest_node(G,*teams[team_index]),nearest_node(G,*incident))
            rows=[]; m=build_map(incident,teams,radius_m=scenario_profile['radius'])
            for label,color,totals,coords,_ in comparison:
                rows.append({ui('Rota','Route'):label,ui('Mesafe (m)','Distance (m)'):round(totals[0]),ui('ETA (dk)','ETA (min)'):round(totals[1]/60,2),ui('Risk ağırlıklı mesafe (m)','Risk-weighted distance (m)'):round(totals[2],1)})
                if len(coords)>1: folium.PolyLine(coords,color=color,weight=5,opacity=.75,tooltip=label).add_to(m)
            st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
            st_folium(m,height=480,use_container_width=True,returned_objects=[],key='rescue_compare_map')
            st.caption(ui('Farklı hedef fonksiyonları aynı rotayı üretebilir.','Different objectives may produce identical routes.'))
        except (nx.NetworkXNoPath,nx.NodeNotFound): st.warning(ui('Bu ekip için bağlantı yok.','No connection for this team.'))
        except Exception as exc: st.error(str(exc))

if selected_analysis == "animation":
    st.subheader(ui('Animasyonlu ekip simülasyonu','Animated team simulation'))
    st.caption(ui('Ekip hareketleri hesaplanan rota ve model hızlarına göre gösterilir. Canlı GPS değildir; afet alanı ve kapanmalar sabittir.','Teams move along calculated routes at modeled speeds. Not live GPS; hazard and closures remain static.'))
    G=st.session_state.get('active_graph')
    if G is None: st.info(ui('Önce rota analizini çalıştır.','Run route analysis first.'))
    else:
        from folium.plugins import TimestampedGeoJson
        from datetime import timedelta, timezone
        import bisect
        speedup=st.select_slider(ui('Oynatma hızı','Playback speed'),options=[1,2,5,10,20],value=10,key='rescue_animation_speed')
        if st.button(ui('Animasyonu oluştur','Generate animation'),key='rescue_animation_run'):
            try:
                base=datetime(2026,1,1,tzinfo=timezone.utc); features=[]; trajectories=[]
                m=build_map(incident,teams,radius_m=scenario_profile['radius'])
                for i,team in enumerate(teams):
                    try: label,_,totals,coords,segments=rescue_compare(G,nearest_node(G,*team),nearest_node(G,*incident))[0]
                    except (nx.NetworkXNoPath,nx.NodeNotFound): continue
                    points=[]; elapsed=[]; t=0.
                    for pts,seconds in segments:
                        lengths=[0.]
                        for a,b in zip(pts[:-1],pts[1:]): lengths.append(lengths[-1]+haversine_m(a,b))
                        for p,d in zip(pts,lengths): points.append(p); elapsed.append(t+seconds*d/max(lengths[-1],.001))
                        t+=seconds
                    if not points:
                        points=list(coords); elapsed=[0.0]*len(points)
                    if not points: continue
                    trajectories.append((i,points,elapsed,t,coords))
                step=max(1,math.ceil(max((x[3] for x in trajectories),default=0)/500))
                end_time=max((x[3] for x in trajectories),default=0)
                for i,points,elapsed,t,coords in trajectories:
                    samples=list(range(0,math.ceil(end_time/step)*step+1,step))
                    positions=[]
                    for sec in samples:
                        j=min(len(points)-1,bisect.bisect_right(elapsed,sec)); k=max(0,j-1)
                        f=max(0,min(1,(sec-elapsed[k])/max(.001,elapsed[j]-elapsed[k])))
                        positions.append([points[k][1]+f*(points[j][1]-points[k][1]),points[k][0]+f*(points[j][0]-points[k][0])])
                    if len(coords)>1: folium.PolyLine(coords,color=TEAM_COLORS[i],weight=3,opacity=.5).add_to(m)
                    for sec,pos in zip(samples,positions):
                        features.append({'type':'Feature','geometry':{'type':'Point','coordinates':pos},'properties':{'time':(base+timedelta(seconds=sec)).isoformat(),'popup':f'{TEAM_NAMES[i]} · {sec/60:.1f} min','icon':'circle','iconstyle':{'fillColor':TEAM_COLORS[i],'fillOpacity':1,'stroke':True,'radius':7}}})
                if not features: st.warning(ui('Animasyon için rota yok.','No routes to animate.'))
                else:
                    TimestampedGeoJson({'type':'FeatureCollection','features':features},period=f'PT{step}S',duration=f'PT{step}S',transition_time=max(50,1000*step//speedup),auto_play=False,loop=False,add_last_point=False,time_slider_drag_update=True).add_to(m)
                    st.session_state['rescue_animation_html']=(eta_signature,speedup,m.get_root().render(),english)
            except Exception as exc: st.error(str(exc))
        saved=st.session_state.get('rescue_animation_html')
        if saved and saved[:2]==(eta_signature,speedup) and len(saved)==4 and saved[3]==english:
            import streamlit.components.v1 as components
            components.html(saved[2],height=550)
            st.download_button(ui('Animasyonlu haritayı indir','Download animated map'),saved[2],'isparta_animation.html','text/html',key='rescue_anim_download')


st.divider()
st.caption(ui("ISPARTA RESCUE AI · IŞIKKENT AİHL · V15 · OpenStreetMap katkıcıları · Eğitim amaçlı simülasyon", "ISPARTA RESCUE AI · IŞIKKENT AİHL · V15 · OpenStreetMap contributors · Educational simulation"))
