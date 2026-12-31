from __future__ import annotations
from datetime import datetime, timezone
import math
import time
import random
from typing import Any
from xml.sax.saxutils import escape
import base64
import folium
import networkx as nx
import osmnx as ox
import regional_dispatch as regional
import graph_model as gm
import research_experiments as research
from facility_query import query_facilities, FacilityQueryError
# OSMnx bağlantı ayarları
ox.settings.requests_timeout = 35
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
    page_title="ISPARTA RESCUE AI · V34",
    page_icon="🚑",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.sidebar.markdown("[V36 komuta merkezine dön ↗](?page=home)")

# Initialize shared map state before any navigation branch.
st.session_state.setdefault("map_focus_version", 0)

# V10.1 — display-only localization; internal scenario keys remain Turkish.
import re as _i18n_re
_TRANSLATIONS = {'Daha Güvenli Bir Isparta İçin...': 'For a Safer Isparta...', 'Eğitim amaçlı afet müdahale simülasyonu': 'Educational disaster response simulation', 'ISPARTA · AFET VE KURTARMA SİMÜLASYONU': 'ISPARTA · DISASTER AND RESCUE SIMULATION', 'Harita tabanlı ekip erişimi, rota optimizasyonu ve senaryo analizi': 'Map-based team access, route optimization and scenario analysis', 'Bu uygulama eğitim ve proje gösterimi için hazırlanmış bir simülasyondur. Veriler, yol durumu ve sonuçlar gerçek zamanlı doğrulanmadığından gerçek acil müdahalede kullanılmamalıdır.': 'This simulation is for education and project demonstration. Data, road conditions and results are not verified in real time and must not be used for actual emergency response.', 'Simülasyon ayarları': 'Simulation settings', 'Ekiplerin merkezden varsayımsal uzaklığı (km)': 'Assumed team distance from center (km)', 'Yol ağı indirme alanı': 'Road network area', 'Ulaşım ağı': 'Transport network', 'Haritaya tıklayarak afet noktasını değiştirebilirsin.': 'Click the map to change the incident location.', 'Varsayılan afet noktasına dön': 'Reset incident location', 'Afet senaryosu': 'Disaster scenario', 'Senaryo adı': 'Scenario name', 'Isparta afet senaryosu': 'Isparta disaster scenario', 'Afet türü': 'Disaster type', 'Deprem': 'Earthquake', 'Yangın': 'Fire', 'Sel': 'Flood', 'Heyelan': 'Landslide', 'Diğer': 'Other', 'Simülasyon afet şiddeti': 'Simulated disaster severity', 'Şiddet seviyesi:': 'Severity level:', 'Düşük': 'Low', 'Hafif': 'Mild', 'Orta': 'Moderate', 'Yüksek': 'High', 'Çok yüksek': 'Very high', 'Otomatik yol kapanma simülasyonu': 'Automatic road closure simulation', 'Eğitim amaçlı afet simülasyonu. Gerçek zamanlı tehlike verisi değildir.': 'Educational disaster simulation. Not real-time hazard data.', 'Simülasyon etki alanı': 'Simulated impact radius', 'Azami risk puanı': 'Maximum risk score', 'Azami ek gecikme': 'Maximum additional delay', 'Isparta operasyon haritası': 'Isparta operations map', 'Harita üzerinde bir noktaya tıklayarak varsayımsal afet konumunu seç.': 'Click the map to select a hypothetical incident location.', 'Senaryo özeti': 'Scenario summary', 'Kurtarma ekibi': 'Rescue teams', 'Dört ekip konumu simülasyon için varsayılmıştır.': 'Four hypothetical team locations are used in the simulation.', 'Afet noktası': 'Incident location', 'En yakın mahalle': 'Nearest neighborhood', 'Mahalle merkezine kuş uçuşu uzaklık:': 'Straight-line distance to neighborhood center:', 'Yaklaşık konum bilgisi; resmi mahalle sınırı değildir.': 'Approximate location; not an official neighborhood boundary.', 'Ekiplerin merkezden uzaklığı': 'Team distance from center', 'Ekip konumları': 'Team locations', 'Ekip ve rota analizi': 'Team and route analysis', 'Yol kapanması': 'Road closure', 'Risk analizi': 'Risk analysis', 'Ekip bölgeleri': 'Team zones', 'Alternatif ulaşım': 'Alternative transport', 'Araç': 'Vehicle', 'Yaya': 'Walking', 'Akıcı': 'Light', 'Normal': 'Normal', 'Yoğun': 'Heavy', 'Çok yoğun': 'Very heavy', 'En yakın ekibin yol ağına göre belirlenmesi': 'Nearest team by road network', 'Hesaplama, seçilen ulaşım ağı üzerinde OpenStreetMap yol verisiyle yapılır.': 'Calculations use OpenStreetMap data for the selected transport network.', 'Simülasyon trafik yoğunluğu': 'Simulated traffic intensity', 'Trafik katsayısı yaya ulaşımına uygulanmaz.': 'Traffic multiplier does not apply to walking.', 'Rota analizini çalıştır': 'Run route analysis', 'Yerel yol ağı analiz ediliyor...': 'Loading the Isparta road network. Please wait.', 'Yol ağı alınamadı veya rota hesaplanamadı:': 'Unable to load network or calculate route:', 'İnternet bağlantısını kontrol edip yeniden deneyebilirsin. OpenStreetMap hizmeti geçici olarak yanıt vermiyor olabilir.': 'Check the connection and local road data, then try again.', 'Simülasyonda kapatılan yol bağlantısı (yönlü)': 'Simulated closed road links (directed)', 'Rotalar simüle edilen yol kapanmaları dikkate alınarak hesaplandı.': 'Routes account for simulated road closures.', 'Kapalı yol bağlantıları': 'Closed road links', 'Simüle edilen kapalı yollar haritası': 'Simulated road closures map', 'Ekip': 'Team', 'Mesafe (m)': 'Distance (m)', 'ETA (dk)': 'ETA (min)', 'Düğüm sayısı': 'Node count', 'Durum': 'Status', 'Rota bulundu': 'Route found', 'Bağlantı bulunamadı': 'No connection', 'Ekip Ulaşılabilirlik Analizi': 'Team accessibility analysis', 'Toplam ekip': 'Total teams', 'Ulaşabilen': 'Reachable', 'Ulaşamayan': 'Unreachable', 'Ulaşılabilirlik': 'Accessibility', 'KRİTİK ULAŞIM KESİNTİSİ:': 'CRITICAL ACCESS DISRUPTION:', 'Hiçbir ekip mevcut simülasyon koşullarında afet noktasına ulaşamıyor.': 'No team can reach the incident under current simulated conditions.', 'KISMİ ULAŞIM KESİNTİSİ:': 'PARTIAL ACCESS DISRUPTION:', 'ekip için rota bulunamadı.': 'teams have no route.', 'Tüm ekipler simülasyon koşullarında afet noktasına ulaşabiliyor.': 'All teams can reach the incident under simulated conditions.', 'Önerilen ekip': 'Recommended team', 'Tahmini ulaşım süresi': 'Estimated travel time', 'Trafik durumu': 'Traffic conditions', 'Simülasyonda en hızlı tahmini ulaşım:': 'Fastest estimated travel in simulation:', 'dakika': 'min', 'dk': 'min', 'ETA, hesaplanan en kısa rotanın yol türleri ve varsayımsal hızları üzerinden tahmin edilir. Canlı trafik veya gerçek müdahale süresi değildir.': 'ETA is estimated from road types and assumed speeds along the shortest route. It is not live traffic or actual response time.', 'Bu simülasyonda en kısa yol ağı mesafesi:': 'Shortest network distance in this simulation:', 'Mesafeler yol ağı uzunluğudur; trafik, ekip kapasitesi ve gerçek saha koşulları hesaba katılmaz.': 'Distances are network lengths; traffic, team capacity and actual field conditions are not included in distance calculations.', 'Profesyonel Simülasyon Raporu': 'Professional simulation report', 'PDF Raporunu Hazırla': 'Generate PDF report', 'Önce rota analizini çalıştırmalısın.': 'Run route analysis first.', 'Belirtilmemiş': 'Not specified', 'Belirlenemedi': 'Undetermined', 'AFET SİMÜLASYONU RAPORU': 'DISASTER SIMULATION REPORT', 'AFET SENARYOSU BİLGİLERİ': 'DISASTER SCENARIO DETAILS', 'Enlem': 'Latitude', 'Boylam': 'Longitude', 'Merkeze uzaklık': 'Distance to center', 'Konum doğruluğu': 'Location accuracy', 'Yaklaşık - kuş uçuşu': 'Approximate - straight line', 'Rapor tarihi': 'Report date', 'EN YAKIN EKİP ANALİZİ': 'NEAREST TEAM ANALYSIS', 'En kısa yol ağı mesafesine sahip ekip:': 'Team with shortest network distance:', 'Yol ağı mesafesi:': 'Network distance:', 'metre': 'meters', 'Rota bulunamadığı için en yakın ekip belirlenemedi.': 'No nearest team could be identified because no route was found.', 'KURTARMA EKİPLERİ ULAŞIM TABLOSU': 'RESCUE TEAM TRAVEL TABLE', 'Kurtarma Ekibi': 'Rescue team', 'TAHMİNİ MÜDAHALE SÜRESİ ANALİZİ': 'ESTIMATED RESPONSE TIME ANALYSIS', 'En düşük tahmini süreye sahip ekip:': 'Team with lowest estimated time:', 'Tahmini ulaşım:': 'Estimated travel:', 'Ulaşım türü': 'Transport mode', 'Trafik:': 'Traffic:', 'Uygulanmaz': 'Not applicable', 'Süreler varsayımsal hızlara dayanır. Gerçek müdahale süreleri değildir.': 'Times use assumed speeds, not actual response times.', 'AFET ETKİSİ VE ULAŞILABİLİRLİK': 'DISASTER IMPACT AND ACCESSIBILITY', 'Afet şiddeti': 'Disaster severity', 'Etki yarıçapı': 'Impact radius', 'Azami model risk puanı': 'Maximum model risk score', 'Otomatik yol kapanması': 'Automatic road closures', 'Aktif': 'Enabled', 'Pasif': 'Disabled', 'Kapalı yol bağlantısı (yönlü)': 'Closed road links (directed)', 'Ulaşabilen ekip': 'Reachable teams', 'Ulaşamayan ekip': 'Unreachable teams', 'Mevcut simülasyonda hiçbir ekip için afet noktasına bağlantı bulunamadı.': 'No team has a connection to the incident in this simulation.', 'ekip için bağlantı bulunamadı.': 'teams have no connection.', 'Tüm ekipler için simüle edilmiş yol ağı bağlantısı mevcut.': 'All teams have simulated network access.', 'Durum değerlendirmesi:': 'Status assessment:', 'ALTERNATİF ULAŞIM ANALİZİ': 'ALTERNATIVE TRANSPORT ANALYSIS', 'Ulaşım': 'Transport', 'Erişim': 'Access', 'Kapalı kesim': 'Closed links', 'En düşük ETA': 'Lowest ETA', 'En düşük tahmini ulaşım süresi:': 'Lowest estimated travel time:', 'KRİTİK ERİŞİM KESİNTİSİ:': 'CRITICAL ACCESS DISRUPTION:', 'Araç ve yaya ağlarında bağlantı bulunamadı.': 'No connection in vehicle or walking networks.', 'Mevcut senaryo için alternatif ulaşım analizi henüz çalıştırılmamıştır.': 'Alternative transport analysis has not been run for this scenario.', 'Hesaplama yöntemi:': 'Methodology:', 'Yerel OpenStreetMap yol ağı, varsayımsal afet risk modeli, simüle edilen yol kapanmaları ve tahmini ulaşım hızları kullanılmıştır. Ağ dışındaki erişim mesafeleri hesaplamaya dahil değildir. Risk puanları gerçek tehlike olasılığı değildir.': 'Uses local OpenStreetMap roads, a hypothetical disaster risk model, simulated closures and assumed travel speeds. Off-network access distances are excluded. Risk scores are not actual hazard probabilities.', 'ÖNEMLİ UYARI': 'IMPORTANT WARNING', 'Bu rapor yalnızca eğitim ve araştırma amaçlı bir simülasyon çıktısıdır. Gerçek afet, acil durum ve kurtarma operasyonlarında kullanılamaz. Mesafeler gerçek zamanlı trafik ve saha koşullarını yansıtmaz.': 'This report is a simulation for education and research only. It must not be used in actual disasters, emergencies or rescue operations. Distances do not reflect real-time traffic or field conditions.', 'Eğitim Projesi': 'Educational project', 'Sayfa': 'Page', 'Afet Simülasyonu Raporu': 'Disaster simulation report', 'Afet ve Kurtarma Operasyonları Simülasyonu': 'Disaster and rescue operations simulation', 'Raporlama Sistemi': 'Reporting system', 'Afet': 'Disaster', 'Simülasyon': 'Simulation', 'Profesyonel PDF raporu hazırlandı!': 'Professional PDF report generated!', 'Profesyonel PDF Raporunu İndir': 'Download professional PDF report', 'Tek bir yol kesiminin kapanması senaryosu': 'Single road segment closure scenario', 'Önce rota analizini çalıştır. Ardından seçilen ekibin rotasındaki bir yol kesimi geçici olarak kapatılarak alternatif aranır.': "Run route analysis first. A segment of the selected team's route is then temporarily closed to find an alternative.", 'Önce “Ekip ve rota analizi” sekmesinde rota hesapla.': 'Calculate routes in the Team and route analysis tab first.', 'Kapatma senaryosu için ekip': 'Team for closure scenario', 'Kapatılacak yol kesimi (rota üzerindeki sıra)': 'Road segment to close (route index)', 'Yol kapanmasını simüle et': 'Simulate road closure', 'Bu yol kesimi kapatıldığında alternatif bağlantı bulunamadı.': 'No alternative connection after closing this segment.', 'Normal rota': 'Normal route', 'Alternatif rota': 'Alternative route', 'Mesafe farkı': 'Distance difference', 'Henüz kapanma sonucu yok.': 'No closure result yet.', 'Afet Risk ve Tehlike Analizi': 'Disaster risk and hazard analysis', 'Simülasyon risk haritası': 'Simulation risk map', 'Risk puanları afet merkezine olan uzaklık ve varsayımsal senaryo parametrelerinden hesaplanır. Gerçek afet tehlikesi veya güvenli yol garantisi değildir.': 'Risk scores use distance from the incident and hypothetical scenario parameters. They do not represent actual hazards or guarantee safe passage.', 'Önce rota analizini çalıştır.': 'Run route analysis first.', 'Düşük risk': 'Low risk', 'Orta risk': 'Moderate risk', 'Yüksek risk': 'High risk', 'Çok yüksek risk': 'Very high risk', 'Kapalı yol': 'Closed road', 'Simülasyon risk katmanı': 'Simulated risk layer', 'Renkli yollar simülasyon etki alanındadır. Gri yollar modelin etki alanı dışındadır.': 'Colored roads are inside the simulated impact area. Gray roads are outside the model impact area.', 'Risk ağırlıklı alternatif rota': 'Risk-weighted alternative route', 'Mevcut simülasyon koşullarında hiçbir ekip afet noktasına ulaşamıyor.': 'No team can reach the incident under current simulated conditions.', 'Risk analizi yapılacak ekip': 'Team for risk analysis', 'Risk ağırlıklı rotayı hesapla': 'Calculate risk-weighted route', 'Risk ağırlıklı rota bulunamadı.': 'No risk-weighted route found.', 'Normal rota uzunluğu': 'Normal route length', 'Risk ağırlıklı rota uzunluğu': 'Risk-weighted route length', 'Normal rota ortalama risk puanı': 'Normal route average risk score', 'Alternatif rota ortalama risk puanı': 'Alternative route average risk score', 'Rota Optimizasyon Performansı': 'Route optimization performance', 'Risk azalması': 'Risk reduction', 'Mesafe değişimi': 'Distance change', 'Risk ağırlıklı rota, simülasyon modelinde daha düşük ortalama risk puanı sağlamaktadır.': 'The risk-weighted route has a lower average risk score in the simulation model.', 'Bu senaryoda daha düşük ortalama risk puanına sahip rota bulunamadı.': 'No route with a lower average risk score was found in this scenario.', 'Risk ağırlıklı rota': 'Risk-weighted route', 'Risk puanları varsayımsal simülasyon değerleridir. Gerçek güvenli geçiş veya müdahale garantisi değildir.': 'Risk scores are hypothetical simulation values, not guarantees of safe passage or response.', 'Ekip Koordinasyon ve Kapsama Merkezi': 'Team coordination and coverage center', 'Mekânsal görev bölgesi analizi': 'Spatial assignment zone analysis', 'Yerel Isparta yol ağı': 'Local Isparta road network', 'Yerel yol ağı': 'Local road network', 'Mahalle isimleri': 'Neighborhood names', 'Varsayımsal afet konumu': 'Hypothetical incident location', 'Kurtarma birimi': 'Rescue unit', 'Geometrik kapsama:': 'Geometric coverage:', 'Varsayımsal ekip konumu': 'Hypothetical team location', 'Bölge alanı:': 'Zone area:', 'Toplam analiz alanı': 'Total analysis area', 'Görev bölgesi': 'Assignment zones', 'KURTARMA BİRİMİ': 'RESCUE UNIT', 'Geometrik kapsama alanı': 'Geometric coverage area', 'Görev bölgeleri Voronoi yöntemiyle hesaplanan varsayımsal geometrik alanlardır. Gerçek operasyon sınırlarını veya müdahale sürelerini göstermez.': 'Assignment zones are hypothetical geometric areas calculated using Voronoi partitioning. They do not represent actual operational boundaries or response times.', 'Bölgeleme çizilemedi:': 'Unable to draw zones:', 'İlk Streamlit prototipi': 'Initial Streamlit prototype', 'Açık harita verisi:': 'Open map data:', 'Simülasyon amaçlıdır.': 'For simulation only.', 'Alternatif Ulaşım ve Erişim Merkezi': 'Alternative transport and access center', 'Çok modlu ulaşım simülasyonu': 'Multimodal transport simulation', 'Araç ve yaya yol ağları aynı afet senaryosu altında ayrı ayrı değerlendirilir.': 'Vehicle and walking networks are evaluated separately under the same disaster scenario.', 'Alternatif ulaşımı analiz et': 'Analyze alternative transport', 'Araç ve yaya yol ağları analiz ediliyor...': 'Analyzing vehicle and walking networks...', 'Alternatif ulaşım analizi başarısız:': 'Alternative transport analysis failed:', 'Araç ulaşımı': 'Vehicle travel', 'Yaya ulaşımı': 'Walking travel', 'Araç bağlantısı bulunamadı.': 'No vehicle connection found.', 'Yaya bağlantısı bulunamadı.': 'No walking connection found.', 'Karşılaştırmalı ulaşım sonuçları': 'Comparative transport results', 'Simülasyonda araç veya yaya bağlantısı bulunamadı.': 'No vehicle or walking connection found in the simulation.', 'En hızlı ekip': 'Fastest team', 'Ulaşım yöntemi': 'Transport method', 'Tahmini süre': 'Estimated time', 'Araç bağlantısı bulunamadı. Yaya ağında simüle edilmiş alternatif bağlantılar mevcut.': 'No vehicle connection found. Simulated alternative connections exist in the walking network.', 'Alternatif güzergâh haritası': 'Alternative route map', 'Haritada gösterilecek ulaşım türü': 'Transport mode to display', 'ETA değerleri en kısa ağ rotaları üzerinden hesaplanan varsayımsal sürelerdir. Araç ve yaya ağlarının geometrileri farklı olabilir. Yaya bağlantısı gerçek güvenli geçiş garantisi değildir. Ağ dışındaki erişim mesafeleri ETA hesabına dahil değildir. Bu sistem gerçek acil müdahale yönlendirmesi için kullanılmaz.': 'ETAs are hypothetical times calculated along shortest network routes. Vehicle and walking network geometries may differ. Walking access does not guarantee safe passage. Off-network distances are excluded. This system must not be used for actual emergency routing.', 'Rota yol verisi eksik.': 'Route road data is missing.'}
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
.stApp {background:#08111f;color:#e3edf8;color-scheme:dark;}
[data-testid="stHeader"] {background:#08111f;}
[data-testid="stSidebar"] {background:#142337;}
[data-testid="stSidebarCollapsedControl"] {visibility:visible!important;}
.block-container,[data-testid="stMainBlockContainer"] {max-width:1440px;padding: 3.5rem 1rem 1.5rem;}
.stApp h1,.stApp h2,.stApp h3,.stApp p,.stApp label {color:#e3edf8;}
.stApp h1 {font-size:1.65rem;} .stApp h2 {font-size:1.25rem;} .stApp h3 {font-size:1.05rem;}
[data-testid="stVerticalBlock"] {gap:.55rem;}
.st-key-rescue_nav {background:#142337;border:1px solid #30465e;border-radius:12px;padding:8px;}
.rescue-brand {font-size:19px;font-weight:800;color:#a5e6ff;}
.stButton button,.stDownloadButton button {background:#142337;color:#a5e6ff;border:1px solid #45647e;border-radius:9px;min-height:44px;}
.stButton button[kind="primary"] {background:#087d70;color:white;}
[data-baseweb="select"] > div,[data-baseweb="input"],[data-testid="stTextInput"] input {background:#142337;color:#e3edf8;border-color:#30465e;}
[data-testid="stMetric"] {background:#142337;border:1px solid #30465e;border-radius:10px;padding:8px;}
[data-testid="stMetricValue"] {color:#75d8ff;font-size:1.35rem;}
[data-testid="stExpander"] {background:#142337;border:1px solid #30465e;border-radius:9px;}
[data-testid="stExpander"] summary {color:#e3edf8;min-height:40px;}
[data-testid="stCaptionContainer"] {color:#b5c7da;}
.rescue-hero,.rescue-feature,.credits-card,.verse-card {background:#142337;border:1px solid #30465e;border-radius:12px;padding:16px;margin:8px 0;}
.rescue-kicker,.credits-role,.rescue-status {color:#75d8ff;font-size:12px;font-weight:700;}
.credits-grid {display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;}
.verse-arabic,.verse-bismillah {text-align:center;font-size:24px;color:#a5e6ff;}
.verse-source,.verse-translation {text-align:center;color:#b5c7da;}
.st-key-mobile_tabs [data-testid="stHorizontalBlock"],.st-key-mobile_scenario [data-testid="stHorizontalBlock"] {flex-wrap:nowrap!important;gap:6px;}
.st-key-mobile_tabs [data-testid="stColumn"],.st-key-mobile_scenario [data-testid="stColumn"] {min-width:0!important;flex:1 1 0!important;width:0!important;}
.st-key-mobile_tabs button {padding:4px;font-size:13px;}
.mobile-summary {display:flex;justify-content:space-between;gap:8px;background:#142337;border:1px solid #30465e;border-radius:10px;padding:10px;color:#e3edf8;}
.mobile-summary small {display:block;color:#b5c7da;font-size:11px;}.mobile-summary strong {font-size:19px;color:#75d8ff;}
@media(max-width:700px){.block-container,[data-testid="stMainBlockContainer"] {padding:3.5rem .65rem 1rem;}.stApp p,.stApp label {font-size:14px;}.st-key-rescue_nav {padding:5px;}}

/* High contrast native Streamlit sidebar controls, including older versions. */
[data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"], [data-testid="stExpandSidebarButton"] {
 visibility:visible!important; opacity:1!important; color:#ffffff!important;
 background:#12627d!important; border-radius:10px!important; min-width:44px; min-height:44px;
}
[data-testid="stSidebarCollapsedControl"] button, [data-testid="collapsedControl"] button, [data-testid="stExpandSidebarButton"] button,
[data-testid="stSidebarCollapseButton"] button, [data-testid="stSidebarCollapseButton"] {
 color:#ffffff!important; background:#12627d!important; border-radius:10px!important; min-width:44px; min-height:44px; opacity:1!important;
}
[data-testid="stSidebarCollapsedControl"] svg, [data-testid="collapsedControl"] svg, [data-testid="stExpandSidebarButton"] svg, [data-testid="stSidebarCollapseButton"] svg {color:#fff!important; fill:currentColor!important; opacity:1!important;}
[data-testid="stSidebarCollapsedControl"] span, [data-testid="collapsedControl"] span, [data-testid="stExpandSidebarButton"] span, [data-testid="stSidebarCollapseButton"] span {color:#fff!important;}
[data-testid="stSidebar"] {color:#e3edf8!important; border-right:1px solid #30465e;}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"], [data-testid="stSidebar"] label, [data-testid="stWidgetLabel"] p {color:#e3edf8!important;}
[data-baseweb="select"] [role="combobox"], [data-baseweb="select"] span, [data-baseweb="select"] svg, [data-baseweb="input"] input {color:#e3edf8!important;}
[data-baseweb="popover"] [role="listbox"], [data-baseweb="menu"] {background:#142337!important;color:#e3edf8!important;}
[role="option"] {background:#142337!important;color:#e3edf8!important;}
[role="option"]:hover,[role="option"][aria-selected="true"] {background:#25465e!important;color:#a5e6ff!important;}
[data-testid="stExpander"] summary svg,[data-testid="stExpander"] summary span {color:#a5e6ff!important;}
.stButton button[kind="primary"] p,.stButton button[kind="primary"] span {color:#fff!important;}
[data-testid="stCaptionContainer"] p {color:#b5c7da!important;}
[data-testid="stToolbar"] button {color:#b5c7da!important;}
button:focus-visible,summary:focus-visible {outline:3px solid #75d8ff!important;outline-offset:2px;}
@media(max-width:700px){[data-testid="stSidebar"] {max-width:90vw!important;} [data-testid="stSidebar"] button {min-height:44px;} }

[data-testid="stRadio"] label div,[data-testid="stCheckbox"] label div,[data-testid="stMetricLabel"] p,[data-testid="stExpander"] summary p {color:#e3edf8!important;}
.stButton button:not([kind="primary"]) p,.stDownloadButton button p {color:#a5e6ff!important;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color:#b5c7da!important;}
/* V29: explicit foreground/background pairs for native widgets. */
[data-testid="stAlert"] {background:#e8f3f8!important;color:#173b50!important;border:1px solid #9dbdce!important;}
[data-testid="stAlert"] [data-baseweb="notification"] {background:#e8f3f8!important;color:#173b50!important;}
[data-testid="stAlert"] p,[data-testid="stAlert"] span,[data-testid="stAlert"] svg,[data-testid="stAlert"] li {color:#173b50!important;}
[data-testid="stAlert"] [kind="warning"] {background:#fff3d6!important;color:#573b08!important;}
[data-testid="stAlert"] [kind="error"] {background:#ffe7e7!important;color:#781d1d!important;}
[data-baseweb="select"] > div,[data-baseweb="select"] [role="combobox"], [data-baseweb="input"] > div {background:#142337!important;color:#e3edf8!important;}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] {padding-left:0!important;padding-right:0!important;}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {padding-left:1rem!important;padding-right:1rem!important;box-sizing:border-box;}
[data-testid="stSidebar"] label,[data-testid="stSidebar"] p {overflow-wrap:anywhere;}
[data-testid="stCaptionContainer"] p {color:#b5c7da!important;}

/* Mission control: dark native theme plus responsive operations panels. */
:root { --rescue-cyan:#75d8ff; --rescue-panel:#101f30; }
.rescue-brand {font-weight:800;letter-spacing:.055em;}
.mission-header {display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;}
.mission-version {color:#75d8ff; font:600 12px ui-monospace,monospace;letter-spacing:.12em;}
.mission-sub {color:#b5c7da;font-size:12px;margin-top:4px;}
.stApp [data-testid="stMetric"],.mobile-summary {border-radius:8px;border-top:2px solid #75d8ff;}
.mobile-summary {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));}
.mobile-summary > div {min-width:0;overflow-wrap:anywhere;}
.mobile-summary strong {display:block;font-variant-numeric:tabular-nums;}
.st-key-rescue_nav {border-left:3px solid #75d8ff;background:linear-gradient(120deg,#142a42,#101f30);}
.stApp a:not([role="button"]) {color:#75d8ff;}
@media(max-width:700px){.mobile-summary {grid-template-columns:repeat(2,minmax(0,1fr));}.mobile-summary > div:first-child{grid-column:1/-1;}.mission-header{gap:4px;}}

.stApp {background:radial-gradient(ellipse at top,#142a42 0,#08111f 55%);}
.stApp h1,.stApp h2,.stApp h3,.rescue-brand {overflow-wrap:anywhere;white-space:normal;line-height:1.25;max-width:100%;}
.rescue-brand {font-size:clamp(13px,3.6vw,19px);}
.rescue-hero {border-left:3px solid #75d8ff;}
[data-testid="stMetricValue"] {color:#75d8ff;}
[data-testid="stAlert"] p,[data-testid="stAlert"] span {color:#173b50!important;}
[data-testid="stAlert"] [kind="warning"] p {color:#573b08!important;}
[data-testid="stAlert"] [kind="error"] p {color:#781d1d!important;}
[data-testid="stAlert"] [data-testid="stAlertContainer"] {background:#e8f3f8!important;color:#173b50!important;}
[data-testid="stAlert"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {background:#fff3d6!important;color:#573b08!important;}
[data-testid="stAlert"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {background:#ffe7e7!important;color:#781d1d!important;}
[data-testid="stAlert"] [data-testid="stAlertContentWarning"] *, [data-testid="stAlert"] [data-testid="stAlertContentWarning"] {color:#573b08!important;}
[data-testid="stAlert"] [data-testid="stAlertContentError"] *, [data-testid="stAlert"] [data-testid="stAlertContentError"] {color:#781d1d!important;}
.st-key-rescue_nav [data-testid="stColumn"] {min-width:0;}
@media(max-width:700px){
.stApp h1 {font-size:clamp(1.15rem,5vw,1.65rem);}
.mobile-summary {flex-wrap:wrap;}
.st-key-rescue_nav button,.st-key-mobile_tabs button {white-space:normal;overflow-wrap:anywhere;min-width:0;}
.rescue-hero,.rescue-feature,.credits-card,.verse-card {padding:12px;}
}
</style>
""",unsafe_allow_html=True)
pages = ["home", "simulation", "method", "about", "credits"]
labels = {"home":ui("Ana Sayfa","Home"), "simulation":ui("Simülasyon ve Raporlar","Simulation & Reports"), "method":ui("Matematik paneli","Mathematics panel"), "about":ui("Proje Hakkında","About"), "credits":ui("Emeği Geçenler","Credits")}
if "rescue_page" not in st.session_state:
    requested_page = st.query_params.get("page", "simulation")
    st.session_state.rescue_page = requested_page if requested_page in pages else "simulation"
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
    st.markdown(f'<div class="credits-grid"><div class="credits-card"><div class="credits-role">{ui("PROJE EKİBİ", "PROJECT TEAM")}</div><div class="credits-name">Oğuz Kağan Başaran</div><div class="credits-note">{ui("Projeye katkı.", "Project contribution.")}</div></div><div class="credits-card"><div class="credits-role">{ui("PROJE EKİBİ", "PROJECT TEAM")}</div><div class="credits-name">Mehmet Ali Çakmak</div><div class="credits-note">{ui("Projeye katkı.", "Project contribution.")}</div></div></div>', unsafe_allow_html=True)
    st.caption("ISPARTA RESCUE AI · 2026")

with st.container(key="rescue_nav"):
    st.markdown(f'<div class="mission-header"><div><div class="rescue-brand">ISPARTA RESCUE AI</div><div class="mission-sub">{ui("Matematik · Afet simülasyonu", "Mathematics · Disaster simulation")}</div></div><div class="mission-version">MISSION CONTROL · V34</div></div>',unsafe_allow_html=True)
    st.sidebar.markdown(ui("### Operasyon menüsü", "### Operations menu"))
    with st.sidebar.expander(ui("Menü / Dil", "Menu / Language")):
        for destination in pages:
            st.button(labels[destination],key="nav_"+destination,on_click=go_to_page,args=(destination,),use_container_width=True)
        st.selectbox("Language",["Türkçe","English"],key="ui_language",on_change=_save_language)
def open_simulation():
    st.session_state.rescue_page = "simulation"

if page == "home":
    st.markdown(f'<div class="rescue-hero"><div class="rescue-kicker">{ui("MATEMATİK · GRAF TEORİSİ", "MATHEMATICS · GRAPH THEORY")}</div><h1>{ui("En kısa yol her zaman en hızlı yol mu?", "Is the shortest route always the fastest?")}</h1><p>{ui("Isparta’daki yolları yönlü bir graf üzerinde incele. Bir bağlantı kapandığında hangi ekiplerin hedefe ulaşabildiğini karşılaştır.", "Explore the directed road graph of Isparta. Compare which teams can reach the incident after a road closure.")}</p></div>', unsafe_allow_html=True)
    left, right = st.columns(2)
    left.button(ui("Simülasyonu Başlat", "Launch simulation"), key="home_sim", type="primary", on_click=open_simulation, use_container_width=True)
    right.button(ui("Matematik panelini aç", "Open mathematics panel"), key="home_math", on_click=go_to_page, args=("method",), use_container_width=True)
    st.subheader(ui("Merkez’de aynı hedefe giden dört ekip", "Four teams going to one destination in Merkez"))
    st.caption(ui("28 Aralık 2026 tarihli örnek tatbikat • Deprem düzeyi 3 • Normal trafik • 233 kapalı yönlü bağlantı. Bu örnek, açık senaryonuzdaki ekipleri hareket ettirmez.", "Recorded drill on 28 December 2026 • Level 3 earthquake • Normal traffic • 233 directed edges closed. This example cannot dispatch any teams in your scenario."))
    # Rounded values from the Merkez V34 scenario PDF. Keep examples separate from active routes.
    sample = [(1, 4288.7, 14.23), (2, 3791.9, 8.16), (3, 3250.3, 8.42), (4, 5068.7, 9.76)]
    criteria = [ui("Tahmini süre", "Travel time"), ui("Yol uzunluğu", "Route length")]
    criterion = st.radio(ui("Sıralama ölçütü", "Order by"), criteria, horizontal=True, key="report_order")
    ranked = sorted(sample, key=lambda row: row[2 if criterion == criteria[0] else 1])
    team_label = ui("Ekip", "Team")
    st.markdown(f"**{ui('İlk sırada', 'First place')} · {team_label} {ranked[0][0]}**")
    st.table(pd.DataFrame(ranked, columns=[team_label, ui("Yol (m)", "Distance (m)"), ui("Süre (dk)", "ETA (min)")]).set_index(team_label).round(2))
    st.write(ui("Ekip 3 en kısa rotayı izler. Ekip 2’nin yolu 541,6 m daha uzun olsa da tahmini süresi 15,6 saniye daha kısadır. Sevk önerisi süreye göre verilir. Simülasyonda yalnızca onayladığın ekipler hareket eder.", "Team 3 has the shortest route. Team 2 travels 541.6 m farther but takes 15.6 seconds less in the model. Dispatch suggestions use travel time. Only confirmed teams move in the simulation."))
    st.caption(ui("Bu örnekteki 2 km sorgusunda 18 OSM kaydı bulundu. AFAD, ambulans istasyonu ve toplanma alanı etiketli kayıt çıkmadı. Tesisin çalışma durumu doğrulanmaz.", "The sample 2 km search found 18 OSM records, none classified as AFAD, ambulance stations or assembly points. Operational status is unverified."))
    st.link_button(ui("Proje tanıtım sitesine dön", "Return to project website"), "https://ispartarescueai.com/")
    st.caption(ui("İlk yol ağı yüklemesi internet bağlantısına göre zaman alabilir. Gerçek zamanlı afet verisi kullanılmaz.", "First load time depends on your connection. The simulation does not use real-time incident data."))
    features = [
        (ui("Dijkstra ile rota","Dijkstra routing"),ui("Mesafeyi, tahmini süreyi ve risk maliyetini aynı yol ağında karşılaştır.","Compare length, time and risk cost on the same network.")),
        (ui("Tesis ve alternatif alan","Facilities and alternatives"),ui("OSM’de AFAD, ambulans istasyonu ve toplanma alanı ara. Kullanılamayan konumları dışla ve rota yönünü seç.","Search OSM for AFAD entries, ambulance stations and assembly points. Exclude unavailable locations and choose a direction.")),
        (ui("Tahliye ve raporlama","Evacuation and reports"),ui("Kapasiteyi incele. Seçili tesis rotasının haritasını ve onaylanan ekipleri senaryo PDF’sine aktar.","Explore capacity. Export the selected facility route map and confirmed teams to the scenario PDF."))]
    for col, (title, desc) in zip(st.columns(3), features):
        col.markdown(f'<div class="rescue-feature"><div class="rescue-kicker">RESCUE / ANALYTICS</div><h3>{title}</h3><p>{desc}</p></div>',unsafe_allow_html=True)
    render_verse_card()
    c1, c2 = st.columns([2,1])
    c1.markdown(f"<p class='section-note'>{ui('Bu proje; afetlere hazırlık, tedbir ve toplumsal dayanışma bilincini teknoloji ile birleştirmeyi amaçlar.', 'This project aims to unite disaster preparedness, precaution and social solidarity with technology.')}</p>", unsafe_allow_html=True)
    c2.button(ui("Emeği Geçenleri Gör", "View credits"), use_container_width=True, on_click=go_to_page, args=("credits",))
elif page == "method":
    st.title(ui("Matematiksel model","Mathematical model"))
    st.markdown(ui("Araştırma sorusu: Yol kapanmalarına bağlı erişim kaybı, ağırlıklı graf rota optimizasyonu ile nasıl değişir?", "Research question: How does weighted graph routing change accessibility under simulated road closures?"))
    st.latex(r"G=(V,E),\quad P^*=\arg\min_P\sum_{e\in P}w_e")
    st.latex(r"w_e^{(r)}=d_e(1+\alpha r_e),\quad w_e^{(t)}=\frac{d_e}{v_e/3.6}\,f(1+\delta x_e)")
    st.caption(ui("d: metre, v: varsayımsal km/sa, f: trafik, x: kenar boyunca normalize maruziyet, r: risk, α: risk ağırlığı. Dijkstra negatif olmayan maliyetler kullanır.", "d: meters, v: assumed km/h, f: traffic, x: sampled edge exposure, r: risk, α: risk weight. Dijkstra uses nonnegative costs."))
    st.latex(r"P_{G\setminus F}\subseteq P_G,\quad \min_{P_{G\setminus F}} C(P)\geq \min_{P_G} C(P)")
    st.caption(ui("Kenar silme: başlangıç, hedef ve kalan maliyetler sabitse en küçük maliyet azalmaz. Rota yoksa ETA yoktur.", "Edge deletion: with fixed endpoints and remaining costs, optimal cost cannot decrease. A missing path has no ETA."))
    st.latex(r"A=100\,\frac{n_{\mathrm{reachable}}}{n_{\mathrm{teams}}},\qquad ETA=\frac{\sum_e t_e}{60}")
    st.latex(r"C_1(\alpha)-C_2(\alpha)=(L_1-L_2)+\alpha(R_1-R_2),\quad R_i=\sum_{e\in P_i}L_e r_e")
    st.caption(ui("Risk duyarlılığı: iki sabit rotanın maliyet farkının işareti değişirse tercih değişebilir. Mesafe, süre ve risk maliyetleri ayrı ölçütlerdir.", "Risk sensitivity: preference between two fixed paths may change when the cost difference changes sign. Distance, time and risk are separate objectives."))
    st.latex(r"\min\sum_{i,j}c_{ij}x_{ij},\quad \sum_i x_{ij}\leq K_j,\quad \sum_j x_{ij}\leq N_i,\quad \sum_{ij}x_{ij}=M")
    st.caption(ui("Kapasite kısıtlı tahliye: x atanan kişi sayısı, K alan kapasitesi, N başlangıç nüfusu, M önce en çoklanmış toplam atama; gerçek trafik akışı değildir.", "Capacity-constrained evacuation: x assigned people, K site capacity, N origin population, M maximum feasible assignment; not real traffic flow."))
    st.caption(ui("Veri: OpenStreetMap / GraphML; gerçek afet şiddeti ve saha doğrulaması yoktur.", "Data: OpenStreetMap / GraphML; no observed hazard intensity or field validation."))
    st.markdown(ui("1. Afet konumu ve senaryosu seçilir.\n2. OpenStreetMap yol ağı yüklenir.\n3. Varsayımsal riskler ve yol kapanmaları modellenir.\n4. Ekip rotaları ve kapasiteye bağlı tahliye analiz edilir.\n5. İlgili analizden harita ve rapor alınır.","1. Select an incident and scenario.\n2. Load the OpenStreetMap road network.\n3. Model hypothetical risks and closures.\n4. Analyse team routes and capacity-based evacuation.\n5. Export maps and reports from the relevant analysis."))
    with st.container(border=True):
        st.subheader(ui("Risk ağırlığı hangi rotayı öne çıkarır?", "Which route wins as risk weight changes?"))
        st.caption(ui("Rapordaki iki temsili rota. Bu ayar tatbikatı etkilemez.", "Two illustrative routes from the report. This control does not affect the drill."))
        weight = st.slider(ui("Örnek risk ağırlığı α", "Sample risk weight α"), 0.0, 5.0, 4.0, 0.25, key="report_alpha")
        a_cost, b_cost = 1000 + 300 * weight, 1200 + 100 * weight
        first, second = st.columns(2)
        first.metric(ui("A rotası", "Route A") + " · 1000 + 300α", f"{a_cost:.0f}")
        second.metric(ui("B rotası", "Route B") + " · 1200 + 100α", f"{b_cost:.0f}")
        if a_cost == b_cost:
            st.write(ui("Eşit maliyet. α = 1 iken iki rota da 1.300 birimdir.", "Equal cost. At α = 1 both routes cost 1,300 units."))
        else:
            winner = "A" if a_cost < b_cost else "B"
            gap = abs(a_cost - b_cost)
            st.write(ui(f"{winner} rotası {gap:.0f} birim daha düşük maliyetli. Tercih α = 1 eşiğinde değişir.", f"Route {winner} costs {gap:.0f} units less. The crossover is at α = 1."))
        st.write(ui("Kapasite örneği", "Capacity example"))
        lost = st.checkbox(ui("30 kişilik alana giden bütün yolları kapat", "Close all routes to the 30-person site"), key="report_closed")
        placed = min(100, 60 + (0 if lost else 30))
        st.progress(placed / 100)
        st.write(ui(f"100 kişiden {placed} kişi yerleşti, {100-placed} kişi yerleşemedi. Alanların kapasitesi 60 ve 30 kişi.", f"Placed {placed} of 100 people, with {100-placed} unassigned. Site capacities are 60 and 30."))
    st.button(ui("Simülasyona geç", "Go to simulation"), key="math_sim", on_click=open_simulation)
elif page == "about":
    st.title(ui("Proje hakkında","About the project"))
    st.write(ui("Isparta Rescue AI, afet sonrası ulaşım ağlarını yönlü ağırlıklı graflarla inceleyen eğitim amaçlı bir matematik araştırma prototipidir.","Isparta Rescue AI is an educational mathematics research prototype using directed weighted graphs to study post-disaster transport networks."))
    render_verse_card()
    st.markdown(f"<div class='rescue-section'>{ui('PROJE VİZYONU', 'PROJECT VISION')}</div>", unsafe_allow_html=True)
    st.write(ui("Graf teorisiyle hangi ekiplerin hedefe ulaşabildiğini inceliyor, rotaları mesafe, süre ve risk açısından karşılaştırıyoruz.","The goal is to make team accessibility visible in disaster scenarios, compare route options and compare distance, time and risk using graph theory."))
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

# V26: independent observation mode; never dispatch from live data.
mode26 = st.sidebar.radio(ui("Çalışma modu", "Mode"), ["simulation", "live"], format_func=lambda x: ui("Tatbikat", "Drill") if x == "simulation" else ui("Deprem kayıtları", "Earthquake records"), key="v26_mode")
if mode26 == "live":
    import streamlit.components.v1 as live_components
    import urllib.request, urllib.parse, json, math
    from datetime import datetime as live_datetime, timedelta as live_delta, timezone as live_tz
    st.subheader(ui("Konum ve deprem kayıtları", "Location and earthquake records"))
    st.caption(ui("Erken uyarı veya gerçek sevk sistemi değildir. Acil durumda 112 ve resmî talimatlar.", "Not an early warning or dispatch system. In emergencies follow official instructions and call 112."))
    @st.cache_data(ttl=120, show_spinner=False)
    def v26_events():
        end = live_datetime.now(live_tz.utc)
        params = urllib.parse.urlencode({"format":"geojson", "starttime":(end-live_delta(days=7)).isoformat(), "endtime":end.isoformat(), "minlatitude":35, "maxlatitude":40, "minlongitude":27, "maxlongitude":34, "limit":200, "orderby":"time"})
        with urllib.request.urlopen("https://earthquake.usgs.gov/fdsnws/event/1/query?"+params, timeout=10) as response:
            payload=json.loads(response.read(3000000))
        out=[]
        for f in payload.get("features", []):
            try:
                lon,lat,depth=f["geometry"]["coordinates"][:3]; pr=f["properties"]
                mag=float(pr["mag"]); t=float(pr["time"])
                if all(math.isfinite(float(v)) for v in (lat,lon,depth,mag,t)):
                    out.append(dict(lat=lat,lon=lon,depth=depth,mag=mag,time=t,place=str(pr.get("place") or "")))
            except (KeyError,TypeError,ValueError): continue
        return out, end.isoformat()
    if st.button(ui("Kayıtları yenile", "Refresh records"), key="v26_refresh"):
        v26_events.clear()
    try:
        events, fetched=v26_events()
        st.caption("USGS · "+ui("Son 7 gün, bölgesel katalog · Sorgu (UTC): ", "Last 7 days, regional catalogue · Query (UTC): ")+fetched)
    except Exception:
        events=[]
        st.warning(ui("Deprem verisine erişilemedi. Bu, deprem olmadığı anlamına gelmez.", "Earthquake data unavailable. This does not mean no earthquakes occurred."))
    st.link_button("AFAD", "https://deprem.afad.gov.tr/last-earthquakes.html")
    st.link_button("Kandilli", "http://www.koeri.boun.edu.tr/sismo/2/son-depremler/")
    data=json.dumps(events, ensure_ascii=True).replace("<", "\\u003c")
    live_html = r'''<meta name="viewport" content="width=device-width,initial-scale=1"><style>body{font:15px system-ui;color:#12333a;background:#f4f8f7;margin:4px}button{background:#0f766e;color:white;border:0;border-radius:8px;padding:12px;margin:4px;min-height:44px}input{width:110px;padding:8px}article{background:white;padding:10px;border-bottom:1px solid #ccd8d7}small{color:#425b61}</style>
    <button id="gps">GPS / Konum</button><button id="motion">Sensör / Motion (10 s)</button><p id="status">Konum yalnızca bu panelde işlenir / Location stays in this panel.</p><label>Lat <input id="lat" type="number" step="any"></label> <label>Lon <input id="lon" type="number" step="any"></label><button id="manual">OK</button><p id="sensor"></p><div id="results"></div>
    <script>const events=__EVENTS__; const el=id=>document.getElementById(id); let pos=null;
    function distance(a,b,c,d){const r=Math.PI/180;const h=Math.sin((c-a)*r/2)**2+Math.cos(a*r)*Math.cos(c*r)*Math.sin((d-b)*r/2)**2;return 6371*2*Math.asin(Math.sqrt(Math.min(1,h)));}
    function render(){const root=el('results');root.replaceChildren();let rows=events.map(e=>({...e,dist:pos?distance(pos[0],pos[1],e.lat,e.lon):null}));if(pos)rows.sort((a,b)=>a.dist-b.dist);if(!rows.length)root.textContent='Kayıt yok veya veri alınamadı / No records or data unavailable';for(const e of rows.slice(0,12)){const a=document.createElement('article');a.textContent='M '+e.mag.toFixed(1)+' · '+e.place+' · '+new Date(e.time).toLocaleString()+' · '+e.lat.toFixed(3)+', '+e.lon.toFixed(3)+' · '+e.depth.toFixed(1)+' km depth'+(pos?' · '+e.dist.toFixed(1)+' km uzaklık / distance':'');root.append(a);}}
    el('gps').onclick=()=>{if(!navigator.geolocation){el('status').textContent='GPS unavailable';return;}navigator.geolocation.getCurrentPosition(p=>{pos=[p.coords.latitude,p.coords.longitude];el('lat').value=pos[0];el('lon').value=pos[1];el('status').textContent='GPS ± '+Math.round(p.coords.accuracy)+' m';render();},()=>{el('status').textContent='Konum izni yok veya erişim engelli. Elle girin / Enter manually.'},{enableHighAccuracy:true,timeout:12000,maximumAge:0});};
    el('manual').onclick=()=>{let a=Number(el('lat').value),b=Number(el('lon').value);if(el('lat').value&&el('lon').value&&Math.abs(a)<=90&&Math.abs(b)<=180){pos=[a,b];render();}};
    el('motion').onclick=async()=>{const b=el('motion');b.disabled=true;try{if(!window.DeviceMotionEvent)throw Error();if(typeof DeviceMotionEvent.requestPermission==='function'&&await DeviceMotionEvent.requestPermission()!=='granted')throw Error();let n=0,sum=0;const handler=e=>{const a=e.acceleration;if(a&&[a.x,a.y,a.z].every(Number.isFinite)){sum+=a.x*a.x+a.y*a.y+a.z*a.z;n++;el('sensor').textContent='RMS '+Math.sqrt(sum/n).toFixed(3)+' m/s² · '+n+' samples';}};window.addEventListener('devicemotion',handler);setTimeout(()=>{window.removeEventListener('devicemotion',handler);el('sensor').textContent+=(n?' · Deneysel / Experimental; not earthquake magnitude':'Sensör verisi yok / No sensor data');b.disabled=false;},10000);}catch(e){el('sensor').textContent='Sensör izni veya erişimi yok / Sensor unavailable';b.disabled=false;}};render();</script>'''
    live_components.html(live_html.replace("__EVENTS__",data), height=660, scrolling=True)
    st.caption(ui("Sensör ölçümü deprem büyüklüğü veya şiddeti değildir. GPS ve sensör izinleri tarayıcıya bağlıdır. Katalog kayıtları gecikebilir.", "Sensor readings are not earthquake magnitude or intensity. Permissions depend on browser. Catalogue records may be delayed."))
    st.stop()

# Approximate district town centres, not administrative boundaries.
DISTRICTS = {
    "Merkez": ("merkez", 37.7648, 30.5566),
    "Aksu": ("aksu", 37.798, 31.071),
    "Atabey": ("atabey", 37.950, 30.638),
    "Eğirdir": ("egirdir", 37.874, 30.850),
    "Gelendost": ("gelendost", 38.120, 31.016),
    "Gönen": ("gonen", 37.956, 30.511),
    "Keçiborlu": ("keciborlu", 37.942, 30.302),
    "Senirkent": ("senirkent", 38.104, 30.548),
    "Sütçüler": ("sutculer", 37.496, 30.984),
    "Şarkikaraağaç": ("sarkikaraagac", 38.079, 31.366),
    "Uluborlu": ("uluborlu", 38.086, 30.450),
    "Yalvaç": ("yalvac", 38.295, 31.177),
    "Yenişarbademli": ("yenisarbademli", 37.707, 31.386),
}
regional.validate_plan(DISTRICTS)
district = st.sidebar.selectbox(ui("İlçe", "District"), list(DISTRICTS), key="province_district")
district_slug, lat0, lon0 = DISTRICTS[district]
CENTER = (lat0, lon0)
if st.session_state.get("province_active") != district:
    for k in ("incident", "eta_signature", "rescue_current_signature", "route_rows", "route_layers", "active_graph", "rescue_original_graph", "alternative_result", "alternative_signature", "closure_result", "risk_result", "v2_pdf", "v2_html", "v2_areas", "v2_origins", "evac_signature", "rescue_animation_html", "dispatch_map", "simulated_closed_roads"):
        st.session_state.pop(k, None)
    st.session_state["guided_started"] = False
    st.session_state.pop("manual_dispatch_clock", None); st.session_state.pop("v34_dispatched_teams", None)
    st.session_state["province_active"] = district
    st.session_state["rescue_analysis"] = "route"
    st.session_state.pop("v32_regional_result", None)
    st.session_state.pop("v32_regional_pdf", None)
    st.session_state.pop("v32_regional_mode", None)
    st.session_state.pop("v32_last_pick", None)
    st.session_state.pop("v32_pick_revision", None)
assigned_hub = regional.HUB_FOR.get(district)
response_model = st.sidebar.radio(
    ui("Müdahale modeli", "Response model"), ["regional", "local"],
    format_func=lambda x: ui("Bölgesel ekip merkezi (2 ekip)", "Regional hub (2 teams)") if x == "regional" else ui("Yerel ağ deneyi (4 örnek ekip)", "Local network experiment (4 sample teams)"),
    key="v32_regional_mode"
) if assigned_hub else "local"
regional_mode = response_model == "regional"
st.sidebar.caption(ui("Bölgesel plan eğitim modelidir; gerçek idari görev bölgesi değildir.", "Regional plan is an educational model, not an official service area.") if regional_mode else ui("Yerel ağ deneyi: ilçe merkezi çevresinde dört örnek ekip. Bölgesel kadroya dahil değildir.", "Local network experiment: four sample teams near the district centre. Not part of the regional roster."))
TEAM_OFFSETS = [
    (-0.012, -0.014),
    ( 0.012, -0.014),
    (-0.012,  0.014),
    ( 0.012,  0.014),
]
# Independent hypothetical district rosters; not actual emergency units.
DISTRICT_TEAM_ROSTERS = {
    name: tuple(f"{name} Ekip {i}" for i in range(1, 5))
    for name in DISTRICTS
}
TEAM_NAMES = list(DISTRICT_TEAM_ROSTERS[district])
with st.sidebar.expander(ui("Bölgesel ekip merkezi", "Regional response hub"), expanded=regional_mode):
    st.caption(ui("12 çevre ilçe · 4 merkez · 8 varsayımsal ekip", "12 outlying districts · 4 hubs · 8 hypothetical teams"))
    if assigned_hub:
        st.write(f"**{assigned_hub}**")
        st.caption(" · ".join(regional.REGIONS[assigned_hub]))
        for team_name in regional.REGIONAL_TEAMS[assigned_hub]:
            st.write(team_name)
    else:
        st.write(ui("Isparta Merkez: bağımsız yerel senaryo", "Isparta centre: independent local scenario"))
    st.caption(ui("Bölgesel merkezler gerçek istasyon değildir.", "Regional hubs are not actual stations."))
if not regional_mode:
    with st.sidebar.expander(ui("Yerel ağ deneyindeki örnek ekipler", "Sample teams for local network experiment")):
        for team_name in TEAM_NAMES:
            st.write(tr(team_name))
        st.caption(ui("Bu dört bağımsız örnek ekip bölgesel kadroya dahil değildir.", "These four independent sample teams are not part of the regional roster."))
TEAM_COLORS = ["blue", "green", "purple", "darkred"]


@st.cache_resource(show_spinner=False, max_entries=2)
def _load_graph(network_type: str, dist_m: int, slug: str, center: tuple) -> nx.MultiDiGraph:
    from pathlib import Path

    data_dir = Path(__file__).resolve().parent / "data"

    if network_type == "walk":
        graph_path = data_dir / ("isparta_walk.graphml" if slug == "merkez" else f"{slug}_walk.graphml")
    else:
        graph_path = data_dir / ("isparta_drive.graphml" if slug == "merkez" else f"{slug}_drive.graphml")

    if graph_path.is_file():
        try:
            graph = ox.load_graphml(filepath=graph_path)
            if not graph.is_directed() or not graph.number_of_edges():
                raise ValueError("Invalid local graph")
            graph.graph["rescue_data_source"] = f"Local GraphML: {graph_path.name}"
        except (OSError, ValueError, TypeError, nx.NetworkXException):
            graph = None
    else:
        graph = None
    if graph is None:
        # Local GraphML is preferred. Never fabricate roads when a provider fails.
        import os
        from time import sleep
        from threading import Lock
        from requests.exceptions import RequestException
        from osmnx._errors import ResponseStatusCodeError, InsufficientResponseError

        # OSMnx settings are process-global: serialize temporary changes.
        # A shared resource lock also protects different Streamlit sessions.
        try:
            lock = ox.settings._rescue_download_lock
        except AttributeError:
            lock = ox.settings.__dict__.setdefault("_rescue_download_lock", Lock())
        endpoint = os.environ.get("RESCUE_OVERPASS_URL", "https://overpass.private.coffee/api").rstrip("/")
        with lock:
            previous_url = ox.settings.overpass_url
            previous_timeout = ox.settings.requests_timeout
            previous_agent = ox.settings.http_user_agent
            try:
                ox.settings.overpass_url = endpoint
                ox.settings.requests_timeout = 35
                ox.settings.http_user_agent = "Isparta Rescue AI educational research (https://isparta-rescue-ai.streamlit.app/)"
                ox.settings.use_cache = True
                for attempt in range(2):
                    try:
                        graph = ox.graph_from_point(center, dist=dist_m, network_type=network_type,
                                                    simplify=True, retain_all=True)
                        break
                    except (RequestException, ResponseStatusCodeError, InsufficientResponseError):
                        if attempt == 1:
                            raise
                        sleep(2 * 2 ** attempt)
            finally:
                ox.settings.overpass_url = previous_url
                ox.settings.requests_timeout = previous_timeout
                ox.settings.http_user_agent = previous_agent
        graph.graph["rescue_data_source"] = f"OpenStreetMap / Overpass ({endpoint})"
    graph.graph["rescue_loaded_at"] = datetime.now().isoformat(timespec="seconds")
    if not graph.is_directed() or graph.number_of_edges() == 0:
        raise ValueError("Yönlü yol ağı boş veya geçersiz.")
    # Match the requested network radius even when a larger local graph is available.
    nodes = [n for n, d in graph.nodes(data=True) if haversine_m(center, (float(d['y']), float(d['x']))) <= dist_m]
    if not nodes:
        raise ValueError("Selected network area contains no nodes.")
    result = graph.subgraph(nodes).copy()
    if result.number_of_edges() == 0:
        raise ValueError("Seçilen yarıçapta yol bağlantısı yok.")
    return result


def load_graph(network_type, dist_m):
    return _load_graph(network_type, dist_m, district_slug, CENTER)

def nearest_node(graph: nx.MultiDiGraph, lat: float, lon: float) -> Any:
    node = ox.distance.nearest_nodes(graph, X=lon, Y=lat)
    return node


def route_length(graph: nx.MultiDiGraph, route: list) -> float:
    return gm.length_m(graph, route)

def route_coords(graph: nx.MultiDiGraph, route: list) -> list[tuple[float, float]]:
    return gm.coordinates(graph, route)

def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(max(0.0, min(1.0, h))))


def team_points(radius_km: float) -> list[tuple[float, float]]:
    # Four hypothetical teams around the selected district centre.
    lat_scale = radius_km / 111.0
    lon_scale = radius_km / (111.0 * math.cos(math.radians(CENTER[0])))
    return [
        (CENTER[0] + dy * lat_scale / 0.012, CENTER[1] + dx * lon_scale / 0.014)
        for dy, dx in TEAM_OFFSETS
    ]


def road_team_points(graph, desired):
    """Explicit alternative simulation: distinct existing road nodes, not invented roads or actual stations."""
    available = set(graph.nodes)
    result = []
    for point in desired:
        if not available:
            raise ValueError("Dört farklı ekip düğümü için yeterli yol düğümü yok.")
        node = min(available, key=lambda n: (haversine_m(point, (float(graph.nodes[n]["y"]), float(graph.nodes[n]["x"]))), str(n)))
        available.remove(node)
        result.append((float(graph.nodes[node]["y"]), float(graph.nodes[node]["x"])))
    return result


def checked_node(graph, point, limit=300):
    node = nearest_node(graph, *point)
    data = graph.nodes[node]
    if haversine_m(point, (float(data["y"]), float(data["x"]))) > limit:
        raise nx.NetworkXNoPath("Location is outside the 300 m network access limit")
    return node


def add_route_layer(m: folium.Map, graph: nx.MultiDiGraph, route: list,
                    color: str, label: str, weight: int = 5) -> None:
    folium.PolyLine(
        route_coords(graph, route),
        color=color,
        weight=weight,
        opacity=0.9,
        tooltip=tr(label),
    ).add_to(m)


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
def _load_neighborhood_places(slug):
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parent / "data" / ("isparta_places.json" if slug == "merkez" else f"{slug}_places.json")

    if not path.exists():
        return []

    return json.loads(path.read_text(encoding="utf-8"))




def load_neighborhood_places():
    return _load_neighborhood_places(district_slug)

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


def style_mission_map(m):
    """Darken only the existing OSM basemap tiles; retain labels, markers and attribution."""
    from branca.element import Element
    m.get_root().header.add_child(Element("""
    <style>
    .leaflet-container {background:#142337!important;}
    .leaflet-tile-pane {filter:invert(.90) hue-rotate(180deg) saturate(.65) brightness(.90);}
    .leaflet-control-attribution {background:rgba(255,255,255,.94)!important;color:#152238!important;font-size:10px;white-space:normal;overflow-wrap:anywhere;max-width:100%;}
    .leaflet-control-attribution a {color:#174c79!important;}
    </style>
    """))
    return m


def build_map(incident, teams, routes=None, show_teams=True, radius_m=0, departed_team=None):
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

    style_mission_map(m)
    m.get_root().header.add_child(Element(tr("""
    <style>
    .leaflet-container {
        background: #142337 !important;
    }
    .leaflet-control-attribution {
        background: rgba(255,255,255,.94) !important;
        color: #152238 !important;
        font-size: 10px;
        white-space: normal;
        overflow-wrap: anywhere;
        max-width: 100%;
    }
    .leaflet-control-attribution a { color: #174c79 !important; }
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
            if TEAM_NAMES[i] == departed_team or (isinstance(departed_team, (list, tuple, set)) and TEAM_NAMES[i] in departed_team):
                continue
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

    # OSM tile layer supplies the native Leaflet attribution; do not overlay it.

    add_neighborhood_labels(m)
    return m


st.caption(ui("Tatbikat modu · Gerçek acil durumda 112 / resmî talimatlar.","Exercise mode · In a real emergency follow official instructions."))

with st.sidebar.expander(tr("⚙️ Simülasyon ayarları"), expanded=False):
    radius = 1.8 if regional_mode else st.slider(tr("Ekiplerin merkezden varsayımsal uzaklığı (km)"), 0.5, 4.0, 1.8, 0.1, key="i18n_widget_663")
    network_dist = st.select_slider(ui("Olay noktası seçim alanı", "Incident selection area") if regional_mode else tr("Yol ağı indirme alanı"), options=[3000, 4000, 5000, 6000, 7000], value=5000,
                                    format_func=lambda x: f"{x/1000:.0f} km", key="i18n_widget_664")
    network_mode = "Araç" if regional_mode else st.radio(tr("Ulaşım ağı"), ["Araç", "Yaya"], horizontal=True, key="i18n_widget_666", format_func=tr)
    placement = "offset" if regional_mode else st.radio(ui("Varsayımsal ekip yerleşimi", "Hypothetical team placement"),
                         ["offset", "road"], format_func=lambda x: ui("Sabit örnek konumlar", "Fixed sample locations") if x == "offset" else ui("Gerçek yol düğümlerinde örnek konumlar", "Sample locations on real road nodes"), key="v31_placement")
    st.caption(tr("Haritaya tıklayarak afet noktasını değiştirebilirsin."))
    if st.button(tr("Varsayılan afet noktasına dön"), use_container_width=True):
        st.session_state["incident"] = CENTER
        st.session_state["guided_started"] = False
        st.session_state["rescue_analysis"] = "route"
        st.rerun()

teams = team_points(radius)
if not regional_mode and placement == "road" and st.session_state.get("guided_started", False):
    try:
        with st.spinner(ui("Örnek ekip yerleşimi için gerçek yol ağı yükleniyor…", "Loading real road network for hypothetical team placement…")):
            teams = road_team_points(load_graph("drive" if network_mode == "Araç" else "walk", network_dist), teams)
    except Exception as exc:
        st.error(ui("Yol düğümü yerleşimi oluşturulamadı; sahte yol kullanılmadı.", "Road-based placement could not be created; no synthetic roads were used."))
        st.caption(str(exc))
        st.stop()
    st.info(ui("Ekipler mevcut yol düğümlerine yerleştirilen varsayımsal birimlerdir; gerçek istasyon konumları değildir.",
               "Teams are hypothetical units placed at existing road nodes, not actual station locations."))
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


def disaster_exposure(graph, u, v, incident, profile, data=None):
    if data is None:
        data = min(graph.get_edge_data(u,v).values(), key=lambda d: float(d["length"]))
    return gm.exposure(graph,u,v,data,incident,profile)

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
            graph, u, v, incident, profile, data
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


def append_pdf_route_maps(story, styles, graph, incident, profile, teams, layers, closed, destinations=None, starts=None, evacuation=None, facility_plan=None):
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
        risk=profile['risk']*disaster_exposure(graph,u,v,incident,profile,d)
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
    if facility_plan:
        # Persist the operator's map selection separately from the model recommendation.
        identity = facility_plan.get("displayed") or facility_plan["recommended"]
        row = next((r for r in facility_plan["rows"] if r["OSM"] == identity and r["coords"]), None)
        if row:
            inbound = facility_plan["direction"] == "inbound"
            title = "Tesis veya alan → olay" if inbound else "Olay → tesis veya alan"
            story.extend([PageBreak(), Paragraph("Seçilen OSM rotası", styles["Heading2"])])
            story.append(Paragraph(escape(f"{row['Tesis']} ({row['Tür']})"), styles["Normal"]))
            story.append(Paragraph(f'<link href="https://www.openstreetmap.org/{identity}" color="blue">OSM {identity}</link>', styles["Normal"]))
            draw(title, [(row["coords"], "#047857", title)],
                 [(incident, "Olay", "#dc2626", "X"), (row["point"], "OSM", "#047857", "s")], True)
            story.append(Paragraph(escape(
                f"Kuş uçuşu {row['Kuş uçuşu (m)']} m, ağda {row['Yol (m)']} m, "
                f"{row['edge_count']} yönlü kenar, model ETA {row['Model ETA (dk)']:.2f} dk."
            ), styles["Normal"]))
            story.append(Paragraph("Yeşil çizgi seçilen rotayı gösterir. En yakın yol düğümüne kadar olan mesafe süreye eklenmez. Bu seçim gerçek bir ekip sevki başlatmaz.", styles["Normal"]))
    for coords,label in evacuation:
        if not coords: continue
        story.extend([PageBreak(),Paragraph(escape(label),styles['Heading2'])])
        draw(label,[(coords,'#2563eb',label)],[(coords[0],'Başlangıç düğümü','#0369a1','o'),(coords[-1],'Varış düğümü','#15803d','s')],True)
        story.extend([link(coords[0],'Başlangıç düğümünü aç'),link(coords[-1],'Varış düğümünü aç')])
    story.append(Paragraph('Tüm haritalar senaryo modelidir. Gerçek afet koşullarında resmi talimatlar esas alınmalıdır.',styles['Normal']))


with st.sidebar.container(key="mobile_scenario"):
    sc1,sc2=st.columns(2)
    scenario_type=sc1.selectbox(tr("Afet türü"),["Deprem","Yangın","Sel","Heyelan","Diğer"],key="i18n_widget_813",format_func=tr)
    scenario_severity=sc2.selectbox(ui("Şiddet (model)","Severity (model)"),[1,2,3,4,5],index=2,key="i18n_widget_816")
with st.sidebar.expander(ui("Senaryo ayrıntıları","Scenario details")):
    scenario_title=st.text_input(tr("Senaryo adı"),value="Isparta afet senaryosu",key="i18n_widget_812")
    auto_closures=st.checkbox(tr("Otomatik yol kapanma simülasyonu"),value=True,key="i18n_widget_836")
    risk_alpha=st.slider(ui("Ortak risk ağırlığı (α)","Shared risk weight (α)"),0.,10.,gm.DEFAULT_ALPHA,key="v33_risk_alpha")
    scientific_mode=st.checkbox(ui("Bilimsel mod: varış animasyonunu bekleme","Research mode: do not wait for animation"),key="v33_science_mode")
selected_incident={"title":scenario_title,"incident_type":scenario_type}
severity_names={1:"Düşük",2:"Hafif",3:"Orta",4:"Yüksek",5:"Çok yüksek"}

scenario_profile = gm.scaled_profile(DISASTER_PROFILES[scenario_type], scenario_severity)

analysis_labels = {"route":ui("Operasyon merkezi","Operations"),"closure":ui("Yol kapanması","Road closures"),"risk":ui("Risk analizi","Risk analysis"),"coverage":ui("Ekip bölgeleri","Coverage"),"alternative":ui("Alternatif ulaşım","Transport"),"v2":ui("Tahliye merkezi","Evacuation"),"3d":ui("3D görünüm","3D view"),"compare":ui("Rota karşılaştırması","Route comparison"),"animation":ui("Animasyon","Animation"),"report":ui("Rapor merkezi","Reports"),"research":ui("Bilimsel deneyler","Research experiments")}
if "rescue_analysis" not in st.session_state:
    st.session_state.rescue_analysis = "route"
def choose_analysis(key):
    st.session_state.rescue_analysis = key
# Navigation is revealed only after a current analysis has completed.
def guided_navigation():
    with st.container():
        st.markdown(ui("### Sonraki adım", "### Next step"))
        for key in ("route", "alternative", "v2", "research", "report"):
            st.button(analysis_labels[key], key="analysis_"+key, type="primary" if st.session_state.rescue_analysis==key else "secondary", use_container_width=True, on_click=choose_analysis, args=(key,))
        with st.expander(ui("Gelişmiş analizler", "Advanced analysis")):
            for key in ("closure", "risk", "coverage", "3d", "compare", "animation"):
                st.button(analysis_labels[key], key="analysis_"+key, on_click=choose_analysis, args=(key,), use_container_width=True)
        if st.button(ui("Yeni senaryo", "New scenario"), key="guided_reset", use_container_width=True):
            st.session_state["guided_started"] = False
            st.session_state["rescue_analysis"] = "route"
            st.session_state.pop("eta_signature", None)
            st.session_state.pop("manual_dispatch_clock", None); st.session_state.pop("v34_dispatched_teams", None)
            st.rerun()
selected_analysis = st.session_state.rescue_analysis

def access_diagnostics(original, active, incident, teams):
    """Compare directed reachability before and after modeled closures."""
    target = nearest_node(original, *incident)
    before = nx.ancestors(original, target) | {target}
    after = (nx.ancestors(active, target) | {target}) if target in active else set()
    results = []
    for i, team in enumerate(teams):
        start = nearest_node(original, *team)
        node = original.nodes[start]
        snap = haversine_m(team, (float(node["y"]), float(node["x"])))
        reason = ("Yol ağına uzak" if snap > 300 else
                  "Temel ağda yönlü bağlantı yok" if start not in before else
                  "Senaryo kapanmaları erişimi kesiyor" if start not in after else
                  "Erişilebilir")
        results.append({"Ekip": TEAM_NAMES[i], "Ağa uzaklık (m)": round(snap, 1),
                        "Temel erişim": snap <= 300 and start in before,
                        "Senaryo erişimi": snap <= 300 and start in after,
                        "Tanı": reason})
    return results

def graph_summary(graph):
    return {"Düğüm": graph.number_of_nodes(), "Yönlü kenar": graph.number_of_edges(),
            "Zayıf bağlı bileşen": nx.number_weakly_connected_components(graph),
            "Güçlü bağlı bileşen": nx.number_strongly_connected_components(graph)}

def reinforcement_route(graph, origin, destination, profile, severity, apply_closures):
    start = checked_node(graph, origin)
    target = checked_node(graph, destination)
    active, closed = simulate_road_closures(graph, destination, profile, severity) if apply_closures else (graph, [])
    route = response_route(active, start, target, "Araç", traffic_factor, destination, profile)
    return active, route, closed


def get_network(mode: str, dist: int):
    network_type = "drive" if mode == "Araç" else "walk"
    return load_graph(network_type, dist)

def model_edge_seconds(graph, u, v, edges, mode, traffic_factor, incident=None, profile=None):
    return min(gm.edge_values(graph,u,v,d,mode,traffic_factor,incident,profile)[1] for d in edges.values())

def estimate_eta(graph, route, mode, traffic_factor, incident=None, profile=None):
    return gm.metrics(graph,route,mode,traffic_factor,incident,profile)[1]/60

def response_route(graph, start, target, mode, factor, incident, profile, objective="time", alpha=gm.DEFAULT_ALPHA):
    try:
        return gm.shortest_route(graph,start,target,mode,factor,incident,profile,objective,alpha)
    except gm.NoRoute as exc:
        raise nx.NetworkXNoPath(str(exc)) from exc

def dispatch_animation(layer, incident, profile, mode, factor, name, color, map_obj=None, elapsed_seconds=0, show_status=True):
    from branca.element import MacroElement, Template
    import json
    G, route = layer["graph"], layer["route"]
    points = route_coords(G, route)
    if not points:
        raise ValueError(ui("Rota bulunamadı", "No route found"))
    coords, times = [points[0]], [0.0]
    for u, v, key, edge in gm.route_edges(G,route):
        pts = gm.edge_points(G,u,v,edge)
        lengths = [0.0]
        for a,b in zip(pts,pts[1:]): lengths.append(lengths[-1]+haversine_m(a,b))
        seconds = gm.edge_values(G,u,v,edge,mode,factor,incident,profile)[1]
        base = times[-1]
        for pt,dist in zip(pts[1:],lengths[1:]):
            coords.append(pt); times.append(base+seconds*dist/max(lengths[-1],0.001))
    total = estimate_eta(G,route,mode,factor,incident,profile)*60
    if times[-1]>0: times=[t*total/times[-1] for t in times]
    m = map_obj if map_obj is not None else build_map(incident, [], show_teams=False, radius_m=profile["radius"])
    if len(coords)>1: folium.PolyLine(coords,color="#0d9488",weight=5,opacity=.85).add_to(m)
    if len(coords)>1 and map_obj is None: m.fit_bounds(coords+[incident],padding=(25,25))
    marker=folium.CircleMarker(coords[0],radius=10,color="#ffffff",weight=3,fill=True,fill_color=color,fill_opacity=1,tooltip=tr(name)).add_to(m)
    macro=MacroElement()
    macro._template=Template("""{% macro script(this, kwargs) %}
    (function(){
      const p={{this.coords}}, t={{this.times}}, marker={{this.marker}}, map={{this.map}};
      const duration=t[t.length-1], start=performance.now(); let index=0;
      const status=L.control({position:'topright'});
      let panel; status.onAdd=function(){ panel=L.DomUtil.create('div'); panel.style.cssText='background:#102431;color:white;padding:12px;border-radius:8px;font: bold 14px sans-serif'; return panel; }; if ({{this.show_status}}) status.addTo(map);
      function tick(now){ const elapsed=Math.min(duration,{{this.elapsed}}+(now-start)/1000*20); while(index+1<t.length && t[index+1]<=elapsed) index++;
        const j=Math.min(index+1,p.length-1), f=j===index?0:Math.max(0,Math.min(1,(elapsed-t[index])/Math.max(.001,t[j]-t[index])));
        marker.setLatLng([p[index][0]+(p[j][0]-p[index][0])*f,p[index][1]+(p[j][1]-p[index][1])*f]);
        if(panel) panel.textContent=(elapsed>=duration?{{this.arrived}}:{{this.moving}})+' · '+Math.max(0,(duration-elapsed)/60).toFixed(1)+{{this.unit}};
        if(elapsed<duration) requestAnimationFrame(tick);
      } requestAnimationFrame(tick);
    })(); {% endmacro %}""")
    macro.elapsed=json.dumps(float(elapsed_seconds)); macro.show_status=json.dumps(bool(show_status))
    macro.coords=json.dumps(coords); macro.times=json.dumps(times); macro.marker=marker.get_name(); macro.map=m.get_name()
    macro.unit=json.dumps(ui(" dk", " min")); macro.arrived=json.dumps(ui("Yol ağı hedefinde", "At network destination")); macro.moving=json.dumps(ui("Ekip yolda", "Team en route"))
    m.add_child(macro)
    return m if map_obj is not None else m.get_root().render()


with st.sidebar.expander(ui("Trafik ayarı", "Traffic setting")):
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
    auto_closures,
    risk_alpha
)

if st.session_state.get("rescue_current_signature") != eta_signature:
    for _stale_key in ("v2_pdf", "v2_html", "rescue_3d_location", "alternative_result", "alternative_signature"):
        st.session_state.pop(_stale_key, None)
    st.session_state.pop("manual_dispatch_clock", None); st.session_state.pop("v34_dispatched_teams", None)
    for key in ("v31_report", "v31_support_result", "v31_facility_result", "v31_facility_status", "v33_experiment_results", "v33_critical_results", "v33_route_compute_ms", "v34_facility_plan", "v33_facility_routes"):
        st.session_state.pop(key, None)
    st.session_state["rescue_current_signature"] = eta_signature

if st.session_state.get("eta_signature") != eta_signature or st.session_state.get("route_model_version") != 33:
    for key in [
        "route_rows",
        "route_layers",
        "closure_result",
        "risk_result",
        "active_graph",
        "rescue_original_graph",
        "simulated_closed_roads",
        "active_mode",
        "rescue_animation_html",
        "dispatch_map",
    ]:
        st.session_state.pop(key, None)

@st.cache_resource(show_spinner=False, max_entries=2, ttl=3600)
def load_regional_corridor(origin, destination, width):
    return regional.download_corridor(origin, destination, width)


@st.cache_resource(show_spinner=False, max_entries=2)
def load_local_regional_graph(hub):
    data_dir=Path(__file__).resolve().parent/"data"
    paths=[data_dir/(DISTRICTS[name][0]+"_drive.graphml") for name in regional.REGIONS[hub]]
    return regional.load_local_region(paths)


@st.cache_resource(show_spinner=False, max_entries=1)
def load_shared_province_graph():
    data_dir=Path(__file__).resolve().parent/"data"
    paths=[data_dir/(("isparta" if name=="Merkez" else row[0])+"_drive.graphml") for name,row in DISTRICTS.items()]
    return regional.load_local_region(paths)


def compare_regional_hubs(graph, incident, profile, severity, closures, factor, count, signature):
    if graph is None:
        raise ValueError("Yerel il grafı yüklenemedi.")
    target=checked_node(graph,incident)
    active,closed=simulate_road_closures(graph,incident,profile,severity) if closures else (graph,[])
    rows=[]; candidates=[]
    for hub in regional.REGIONS:
        center=DISTRICTS[hub][1:]
        start=nearest_node(graph,*center)
        origin=gm.node_point(graph,start)
        snap=haversine_m(center,origin)
        baseline=snap<=1000 and nx.has_path(graph,start,target)
        route=response_route(active,start,target,"Araç",factor,incident,profile) if baseline and nx.has_path(active,start,target) else []
        values=gm.metrics(active,route,"Araç",factor,incident,profile) if route else None
        eta=values[1]/60 if values else None; km=values[0]/1000 if values else None
        state="Rota bulundu" if route else ("Üs ağ dışında" if snap>1000 else "Yerel ağda yönlü bağlantı yok" if not baseline else "Model kapanması")
        rows.append({"Merkez":hub,"Durum":state,"ETA (dk)":round(eta,2) if eta is not None else None,
                     "Mesafe (km)":round(km,3) if km is not None else None,"Ağa uzaklık (m)":round(snap,1)})
        if route:
            candidates.append((eta,hub,{"signature":signature,"hub":hub,"district":district,"count":count,"start":origin,"hub_snap":snap,
                        "route":route,"coords":regional.route_geometry(active,route),"graph":active,"closed":len(closed),
                        "nodes":graph.number_of_nodes(),"edges":graph.number_of_edges(),"active_edges":active.number_of_edges(),
                        "source":graph.graph.get("rescue_data_source","Local OSM GraphML"),
                        "baseline_access":baseline,"clock":None,"manual_dispatch_version":1,"eta":eta,"km":km}))
    if candidates:
        result=min(candidates,key=lambda r:(r[0],r[1]))[2]
        result["comparison"]=rows
    else:
        result=None
    return result, rows


def regional_local_covers(graph,origin,destination):
    if graph is None:
        return False
    try:
        start=nearest_node(graph,*origin)
        if haversine_m(origin,(float(graph.nodes[start]["y"]),float(graph.nodes[start]["x"])))>1000:
            return False
        target=checked_node(graph,destination)
        return nx.has_path(graph,start,target)
    except (ValueError,nx.NetworkXNoPath,nx.NodeNotFound):
        return False


def regional_overview(show_map=False):
    with st.expander(ui("4 bölgesel ekip merkezi · 8 ekip", "4 regional response hubs · 8 teams"), expanded=show_map):
        st.caption(ui("12 çevre ilçe üçerli dört gruba ayrıldı. Isparta Merkez ayrı yerel senaryo. Bağlantılar görev ilişkisini gösterir, yol rotası veya resmî sınır değildir.",
                      "12 outlying districts are divided into four groups of three. Isparta centre is a separate local scenario. Links show assignments, not road routes or official borders."))
        st.dataframe(pd.DataFrame([{"Merkez": hub, "Sorumlu ilçeler": " · ".join(group), "Ekip": 2} for hub, group in regional.REGIONS.items()]),
                     hide_index=True, use_container_width=True)
        if show_map:
            overview = style_mission_map(folium.Map(location=DISTRICTS["Merkez"][1:], tiles="OpenStreetMap", control_scale=True))
            bounds = []
            for hub, group in regional.REGIONS.items():
                hub_point = DISTRICTS[hub][1:]
                color = regional.REGION_COLORS[hub]
                for member in group:
                    center = DISTRICTS[member][1:]; bounds.append(center)
                    if member != hub:
                        folium.PolyLine([hub_point,center],color=color,dash_array="5 7",weight=2,opacity=.75,
                                        tooltip=ui("Görev bağlantısı — rota değil","Assignment — not a route")).add_to(overview)
                    folium.CircleMarker(center,radius=11 if member == hub else 6,color=color,fill=True,
                                        fill_opacity=.85,weight=3,
                                        tooltip=f"{member} · {hub}"+(" · 2 ekip" if member == hub else "")).add_to(overview)
            overview.fit_bounds(bounds,padding=(18,18))
            st_folium(overview,height=330,use_container_width=True,returned_objects=[],key="v32_region_overview")


def regional_screen():
    hub = assigned_hub
    nominal_origin = DISTRICTS[hub][1:]
    st.markdown(ui("### Bölgesel müdahale merkezi", "### Regional response hub"))
    st.markdown(f'<div class="mobile-summary"><div><small>{ui("Sorumlu merkez","Assigned hub")}</small><strong>{hub}</strong></div><div><small>{ui("Sorumlu ilçe","District")}</small><strong>{district}</strong></div><div><small>{ui("Hazır ekip (model)","Model teams")}</small><strong>2</strong></div></div>',unsafe_allow_html=True)
    st.caption(ui("Sabit sorumlu merkez planı veya dört merkezin aynı yerel graf üzerinde karşılaştırılması seçilebilir. Ekipler aynı örnek merkezdeki varsayımsal birimlerdir.",
                  "Choose the fixed assigned hub or compare all four hubs on the same local graph. Teams are hypothetical units sharing a modeled base."))
    st.button(ui("Yerel ayrıntılı graf analizlerine geç","Open detailed local graph analyses"),key="v32_open_local",
              on_click=lambda: st.session_state.update(v32_regional_mode="local"))
    regional_overview(True)
    st.markdown(ui("**1 · Olay noktasını seç**", "**1 · Select incident location**"))
    picker = style_mission_map(folium.Map(location=CENTER,zoom_start=13,tiles="OpenStreetMap",control_scale=True))
    folium.CircleMarker(CENTER,radius=6,color="#75d8ff",fill=True,tooltip=ui("Yaklaşık ilçe merkezi","Approximate district centre")).add_to(picker)
    if st.session_state.get("guided_started",False):
        folium.Marker(incident,tooltip=ui("Model olay noktası","Modeled incident"),icon=folium.Icon(color="red",icon="exclamation-sign")).add_to(picker)
    click = st_folium(picker,height=300,use_container_width=True,returned_objects=["last_clicked"],key="v32_pick_"+district_slug+"_"+str(st.session_state.get("v32_pick_revision",0)))
    if click and click.get("last_clicked"):
        point = (float(click["last_clicked"]["lat"]),float(click["last_clicked"]["lng"]))
        if point != st.session_state.get("v32_last_pick"):
            st.session_state["v32_last_pick"]=point
            if haversine_m(point,CENTER)>network_dist-300:
                st.warning(ui("Nokta model alanı dışında.", "Point is outside the model area."))
            elif not st.session_state.get("guided_started",False) or haversine_m(point,incident)>15:
                st.session_state.update(incident=point,guided_started=True)
                st.session_state.pop("v32_regional_result",None); st.rerun()
    if st.button(ui("İlçe merkezinde olay oluştur","Create incident at district centre"),key="v32_center"):
        st.session_state.update(incident=CENTER,guided_started=True)
        st.session_state["v32_pick_revision"]=st.session_state.get("v32_pick_revision",0)+1
        st.session_state.pop("v32_last_pick",None)
        st.session_state.pop("v32_regional_result",None); st.rerun()
    if not st.session_state.get("guided_started",False):
        return
    st.markdown(ui("**2 · Bölgesel ekip sevki**", "**2 · Regional response dispatch**"))
    st.write(f"**{hub} → {district}**")
    distance = haversine_m(nominal_origin,incident)
    st.caption(ui(f"Merkezden olay noktasına {distance/1000:.1f} km kuş uçuşu. Bu, araç yolu uzunluğu veya ETA değildir.",
                  f"{distance/1000:.1f} km straight-line from centre to incident. Not driving distance or ETA."))
    count = st.radio(ui("Sevk planına alınacak ekip sayısı","Number of teams in dispatch plan"),[1,2],index=0,horizontal=True,key="v32_team_count_manual")
    width = st.radio(ui("Yol ağı arama koridoru","Road network search corridor"),[10,18],format_func=lambda x:f"±{x} km",horizontal=True,key="v32_corridor") if hub != district else 0
    force_external = st.checkbox(ui("Yerel kayıt yerine canlı OSM koridoru sorgula","Query live OSM corridor instead of local snapshots"),key="v32_force_live") if hub != district else False
    if hub != district:
        st.caption(ui("Önce yerel gerçek GraphML ağları ortak OSM düğümlerinden birleştirilir. Bağlantı yoksa veya canlı sorgu seçildiyse koridor indirilir. Geniş koridor daha fazla sapmayı kapsar; veri gelmezse rota uydurulmaz.",
                      "Local real GraphML networks are first combined at shared OSM nodes. If there is no connection or live search is requested, query a corridor. A wider corridor covers more detours; no route is invented."))
    dynamic=st.checkbox(ui("Dört merkezi aynı yerel ağda karşılaştır (dinamik öneri)","Compare four hubs on the same local graph"),key="v33_dynamic_hub")
    if dynamic:
        st.caption(ui("Yalnızca eldeki gerçek GraphML kapsamı değerlendirilir. Bağlantısız merkezler için gerçek erişim bilinmez; yollar uydurulmaz.", "Only available genuine GraphML coverage is evaluated. Disconnected hubs have unknown actual access; no roads are invented."))
    signature=(district,hub,tuple(incident),count,width,force_external,network_dist,traffic,scenario_type,scenario_severity,auto_closures,dynamic,"V33")
    if st.button(ui("Bölgesel rotayı hesapla","Calculate regional route"),key="v32_calculate",type="primary",use_container_width=True):
        st.session_state.pop("v32_regional_pdf",None)
        st.session_state.pop("v32_regional_result",None)
        st.session_state.pop("v33_hub_comparison",None)
        try:
            with st.spinner(ui("Yönlü gerçek yol ağı ve senaryo maliyetleri hesaplanıyor…","Computing real directed road network and scenario costs…")):
                if dynamic:
                    result,rows=compare_regional_hubs(load_shared_province_graph(),incident,scenario_profile,scenario_severity,auto_closures,traffic_factor,count,signature)
                    st.session_state["v33_hub_comparison"]=(signature,rows)
                    if result: st.session_state["v32_regional_result"]=result
                else:
                    sg = None if force_external else load_local_regional_graph(hub)
                    if not regional_local_covers(sg,nominal_origin,incident):
                        if hub == district:
                            sg = _load_graph("drive",network_dist,district_slug,CENTER)
                        else:
                            sg = load_regional_corridor(tuple(nominal_origin),tuple(incident),width)
                    # The centre coordinates are approximate, not a surveyed facility.
                    # Locate the hypothetical base on an existing OSM road node within
                    # 1 km of the nominal centre, then use that exact node as origin.
                    start = nearest_node(sg,*nominal_origin)
                    origin = (float(sg.nodes[start]["y"]),float(sg.nodes[start]["x"]))
                    hub_snap = haversine_m(nominal_origin,origin)
                    if hub_snap > 1000:
                        raise ValueError(ui("İlçe merkezine 1 km içinde varsayımsal üs kurmaya uygun yol düğümü yok.","No suitable modeled base road node within 1 km of the town centre."))
                    target = checked_node(sg,incident)
                    active, closed = simulate_road_closures(sg,incident,scenario_profile,scenario_severity) if auto_closures else (sg,[])
                    baseline_access=nx.has_path(sg,start,target)
                    route = []
                    if baseline_access and nx.has_path(active,start,target):
                        route=response_route(active,start,target,"Araç",traffic_factor,incident,scenario_profile)
                    result={"signature":signature,"hub":hub,"district":district,"count":count,"start":origin,"hub_snap":hub_snap,
                            "route":route,"coords":regional.route_geometry(active,route),"graph":active,"closed":len(closed),
                            "nodes":sg.number_of_nodes(),"edges":sg.number_of_edges(),"active_edges":active.number_of_edges(),
                            "source":sg.graph.get("rescue_data_source","OpenStreetMap"),
                            "baseline_access":baseline_access,"clock":None,"manual_dispatch_version":1,
                            "eta":estimate_eta(active,route,"Araç",traffic_factor,incident,scenario_profile) if route else None,
                            "km":route_length(active,route)/1000 if route else None}
                    st.session_state["v32_regional_result"]=result
        except Exception as exc:
            st.warning(ui("Bölgesel rota hesaplanamadı. Gerçek yol verisi veya 300 m olay erişim koşulu sağlanmadıkça rota ve ETA gösterilmez.",
                          "Regional route could not be computed. No route or ETA is shown without real road data and the 300 m incident access condition."))
            st.caption(str(exc))
    comparison=st.session_state.get("v33_hub_comparison")
    if dynamic and comparison and comparison[0]==signature:
        st.subheader(ui("Dört merkez karşılaştırması","Four-hub comparison"))
        st.dataframe(pd.DataFrame(comparison[1]),hide_index=True,use_container_width=True)
        st.caption(ui("Aynı graf, olay noktası, şiddet, taşıt ve trafik modeli. Sadece erişilebilen adaylar sıralanır.","Same graph, incident, severity, vehicle and traffic model. Reachable candidates only."))
    result=st.session_state.get("v32_regional_result")
    if not result or result["signature"] != signature:
        if dynamic and comparison and comparison[0]==signature:
            st.warning(ui("Eldeki ağda erişilebilen merkez bulunmadı. Gerçek erişim bilinmiyor.","No reachable hub on available graph; actual accessibility unknown."))
        return
    hub=result["hub"]
    if dynamic: st.success(ui(f"Model önerisi: {hub} merkezi",f"Model recommendation: {hub} hub"))
    # Old sessions used an automatic clock; require a new explicit approval.
    if result.get("manual_dispatch_version") != 1:
        result.update(clock=None,manual_dispatch_version=1)
    names=regional.REGIONAL_TEAMS[hub]
    status=ui("Sevk onayı bekleniyor","Awaiting dispatch approval") if result["route"] else ui("Yönlü bağlantı yok","No directed path")
    if result["route"] and result["clock"] is not None:
        status=ui("Model hedefinde","At modeled destination") if (time.monotonic()-result["clock"])*20 >= result["eta"]*60 else ui("Modelde yolda","En route in model")
    st.dataframe(pd.DataFrame([{"Ekip":name,"Durum":status if i<count else ui("Merkezde bekliyor","Standby at hub"),
                               "Mesafe (km)":result["km"] if i<count else None,"ETA (dk)":result["eta"] if i<count else None} for i,name in enumerate(names)]),
                 hide_index=True,use_container_width=True)
    if result["route"]:
        a,b=st.columns(2);a.metric(ui("Yol mesafesi","Road distance"),f"{result['km']:.2f} km");b.metric(ui("ETA (model)","Modeled ETA"),f"{result['eta']:.1f} {ui('dk','min')}")
        m=style_mission_map(folium.Map(location=incident,tiles="OpenStreetMap",control_scale=True))
        folium.PolyLine(result["coords"],color="#75d8ff",weight=5,tooltip=ui("Hesaplanan yönlü yol rotası","Computed directed road route")).add_to(m)
        folium.Marker(result["start"],tooltip=f"{hub} · {count} ekip",icon=folium.Icon(color="blue",icon="home")).add_to(m)
        folium.Marker(incident,tooltip=ui("Olay noktası","Incident"),icon=folium.Icon(color="red",icon="exclamation-sign")).add_to(m)
        m.fit_bounds(result["coords"]+[incident],padding=(18,18),max_zoom=15)
        layer={"graph":result["graph"],"route":result["route"]}
        st.write(ui(f"Önerilen ekip: {names[0]}", f"Recommended team: {names[0]}"))
        st.caption(ui("Aynı üs ve ETA nedeniyle eşitlikte ilk ekip seçilir.", "Same base and ETA; first team selected on ties."))
        dispatch_names=" + ".join(names[:count])
        if result["clock"] is None:
            st.info(ui("Sevk onayı bekleniyor. Ekipler henüz yola çıkmadı.", "Awaiting approval. Teams have not departed."))
            if st.button(ui(f"{dispatch_names} — " + ("Ekibi Yola Çıkar" if count==1 else "İki Ekibi Yola Çıkar"), f"{dispatch_names} — Dispatch " + ("team" if count==1 else "both teams")), key="regional_manual_dispatch", type="primary", use_container_width=True):
                result["clock"] = time.monotonic()
                st.rerun()
        else:
            dispatch_animation(layer,incident,scenario_profile,"Araç",traffic_factor,dispatch_names,"#38bdf8",map_obj=m,
                               elapsed_seconds=max(0,time.monotonic()-result["clock"])*20)
        st_folium(m,height=420,use_container_width=True,returned_objects=[],key="v32_dispatch_map")
        st.caption(ui("Aynı üs ve taşıt modeli nedeniyle iki ekip aynı rotayı ve ETA'yı paylaşır; çizgi gerçek OSM kenarlarını takip eder.",
                      "Teams share the same modeled base, vehicle cost, route and ETA; the line follows actual OSM edges."))
    else:
        st.warning(ui("Temel ağda bağlantı yok." if not result["baseline_access"] else "Senaryo kapanmaları rotayı kesiyor.",
                      "No baseline connection." if not result["baseline_access"] else "Modeled closures interrupt the route."))
        if width == 10:
            st.caption(ui("18 km koridor ve canlı OSM sorgusu seçip yeniden deneyebilirsiniz.","You can try the 18 km corridor with a live OSM query."))
    st.caption(ui(f"Kaynak: {result['source']} · {result['nodes']} düğüm · {result['edges']} yönlü kenar · {result['closed']} simüle kapanma. Varsayımsal üs gerçek yol düğümüne {result['hub_snap']:.0f} m merkez mesafesinde yerleştirildi.",
                  f"Source: {result['source']} · {result['nodes']} nodes · {result['edges']} directed edges · {result['closed']} modeled closures. Hypothetical base placed on a real road node {result['hub_snap']:.0f} m from centre coordinate."))
    if st.button(ui("Bölgesel PDF raporu hazırla","Prepare regional PDF report"),key="v32_create_pdf"):
        st.session_state["v32_regional_pdf"]=(signature,regional.make_report(result,DISTRICTS,incident,scenario_type,scenario_severity,traffic,auto_closures))
    pdf=st.session_state.get("v32_regional_pdf")
    if pdf and pdf[0]==signature:
        st.download_button(ui("Bölgesel PDF raporunu indir","Download regional PDF report"),pdf[1],file_name=f"bolgesel_mudahale_{district_slug}.pdf",mime="application/pdf",key="v32_download_pdf")


if regional_mode:
    regional_screen()
    st.stop()

# Stage 1: choose a point without loading a road graph.
if not st.session_state.get("guided_started", False):
    st.session_state["rescue_analysis"] = "route"
    regional_overview(False)
    st.markdown(ui("**1 · Afet noktasını seç**", "**1 · Select incident location**"))
    st.caption(ui(f"{district} · {scenario_type} · Ayarlar sol üstteki panelde.", f"{district} · {tr(scenario_type)} · Settings in the upper-left panel."))
    preview = style_mission_map(folium.Map(location=CENTER, zoom_start=13, tiles="OpenStreetMap", control_scale=True))
    state = st_folium(preview, height=380, use_container_width=True, returned_objects=["last_clicked"], key="guided_pick_"+district_slug)
    if state and state.get("last_clicked"):
        clicked = state["last_clicked"]
        point = (float(clicked["lat"]), float(clicked["lng"]))
        if haversine_m(point, CENTER) > network_dist-300:
            st.warning(ui("Seçilen nokta model alanı dışında. Merkeze yakın bir nokta seç.", "Outside model area. Choose a point nearer the centre."))
        else:
            st.session_state["incident"] = point
            st.session_state["guided_started"] = True
            st.session_state.pop("eta_signature", None)
            st.rerun()
    st.stop()

if "route_rows" not in st.session_state:
    selected_analysis = "route"
    st.session_state["rescue_analysis"] = "route"
elif selected_analysis != "route":
    guided_navigation()

if selected_analysis == "route":
    if assigned_hub:
        st.info(ui(f"Bölgesel sorumlu merkez: {assigned_hub} · 2 ekip. Yerel dört ekip ayrı bir ağ deneyidir.", f"Assigned regional hub: {assigned_hub} · 2 teams. The four local teams are a separate network experiment."))
    else:
        st.caption(ui("Isparta Merkez için ayrı yerel ağ deneyi.", "Separate local network experiment for Isparta centre."))

    if "route_rows" not in st.session_state and st.session_state.get("route_failed_signature") != eta_signature:
        for stale in ("route_rows", "route_layers", "active_graph", "rescue_original_graph", "active_mode", "dispatch_map", "closure_result", "risk_result", "rescue_animation_html", "simulated_closed_roads"):
            st.session_state.pop(stale, None)
        try:
            with st.spinner(tr("Yerel yol ağı analiz ediliyor...")):
                calc_started=time.perf_counter()
                original_graph = get_network(
                    network_mode, network_dist
                )

                target_node = nearest_node(
                    original_graph, *incident
                )

                target_data = original_graph.nodes[target_node]
                if haversine_m(incident, (float(target_data["y"]), float(target_data["x"]))) > 300:
                    raise ValueError(ui("Afet noktası yol ağından 300 metreden uzak.", "Incident is more than 300 metres from the road network."))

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
                        start_data = original_graph.nodes[start_node]
                        if haversine_m(team, (float(start_data["y"]), float(start_data["x"]))) > 300:
                            raise nx.NetworkXNoPath("Team outside modeled road access")
                        baseline = response_route(G,start_node,target_node,network_mode,traffic_factor,incident,scenario_profile,objective="distance")
                        baseline_eta = estimate_eta(G, baseline, network_mode, traffic_factor, incident, scenario_profile)
                        route = response_route(G, start_node, target_node, network_mode, traffic_factor, incident, scenario_profile)
                        distance = route_length(G, route)
                        eta = estimate_eta(
                            G, route, network_mode, traffic_factor, incident, scenario_profile
                        )

                        rows.append({
                            "Ekip": TEAM_NAMES[i],
                            "Mesafe (m)": round(distance, 1),
                            "ETA (dk)": eta,
                            "Baseline ETA": baseline_eta,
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
                st.session_state["rescue_original_graph"] = original_graph
                st.session_state["active_mode"] = network_mode
                st.session_state["eta_signature"] = eta_signature
                st.session_state.pop("manual_dispatch_clock", None); st.session_state.pop("v34_dispatched_teams", None)
                st.session_state["route_model_version"] = 33
                st.session_state["v33_route_compute_ms"]=(time.perf_counter()-calc_started)*1000
                st.rerun()

        except Exception as exc:
            st.session_state["route_failed_signature"] = eta_signature
            st.session_state["route_failure_message"] = str(exc)

    if "route_rows" not in st.session_state and st.session_state.get("route_failed_signature") == eta_signature:
        st.warning(ui("Yerel yol ağı analizi tamamlanamadı; ekip erişimi bilinmiyor. Bölgesel merkez ayrı modelde incelenebilir.", "Local road analysis incomplete; team access unknown. The regional hub can be evaluated separately."))
        with st.expander(ui("Teknik ayrıntı", "Technical details")):
            st.write(st.session_state.get("route_failure_message", ""))
        if st.button(ui("Tekrar dene", "Retry"), key="guided_retry"):
            st.session_state.pop("route_failed_signature", None)
            st.rerun()
        if st.button(ui("Konum seçimine dön", "Back to location selection"), key="guided_back"):
            st.session_state.pop("route_failed_signature", None)
            st.session_state["guided_started"] = False
            st.rerun()

    if "route_rows" in st.session_state:
        st.markdown(ui("**2 · Müdahale simülasyonu**", "**2 · Response simulation**"))
        df = pd.DataFrame(st.session_state["route_rows"]).sort_values("ETA (dk)",na_position="last",kind="stable")
        valid = df.dropna(subset=["ETA (dk)"])
        closed = st.session_state.get("simulated_closed_roads",[])
        name=valid.iloc[0]["Ekip"] if not valid.empty else None
        eta_text=f"{valid.iloc[0]['ETA (dk)']:.1f} {ui('dk','min')}" if name else "—"
        st.markdown(f'<div class="mobile-summary"><div><small>{ui("Önerilen ekip","Recommended team")}</small><strong>{tr(name) if name else "—"}</strong></div><div><small>ETA</small><strong>{eta_text}</strong></div><div><small>{ui("Erişim","Access")}</small><strong>{len(valid)}/{len(teams)}</strong></div></div>',unsafe_allow_html=True)
        if "v33_route_compute_ms" in st.session_state:
            st.caption(ui("Ağ yükleme + rota hesaplama: ","Network load + route computation: ")+f"{st.session_state['v33_route_compute_ms']:.0f} ms")
        if not name:
            st.error(ui("Modelde ulaşabilen yerel ekip yok.","No reachable local team in model."))
            if assigned_hub:
                st.caption(ui(f"Bölgesel plan: {assigned_hub} merkezindeki iki varsayımsal ekip ayrı graf senaryosunda incelenebilir.", f"Regional plan: the two hypothetical teams at {assigned_hub} can be evaluated in a separate graph scenario."))
            st.button(ui("Alternatif erişimi incele", "Check alternative access"), on_click=choose_analysis, args=("alternative",), key="v23_no_access")
        elif len(valid) < len(teams):
            st.warning(ui(f"{len(teams)-len(valid)} ekip için bağlantı yok.", f"{len(teams)-len(valid)} teams have no connection."))
        if len(valid) < len(teams) and placement == "offset":
            st.caption(ui("Sabit örnek ekipler yol ağından uzakta kalabilir. Yeni bir senaryo için gerçek yol düğümlerinde örnek yerleşim seçebilirsiniz; mevcut sonuç değiştirilmez.",
                          "Fixed sample teams may be too far from roads. Choose a new road-node placement scenario; the current result is not altered."))
            st.button(ui("Yol düğümlerinde yeni ekip senaryosu", "New road-node team scenario"),
                      key="v31_road_teams", on_click=lambda: st.session_state.update(v31_placement="road"))
        with st.expander(ui("Graf ve erişim tanısı", "Graph and access diagnostics")):
            original = st.session_state["rescue_original_graph"]
            active = st.session_state["active_graph"]
            st.dataframe(pd.DataFrame([graph_summary(original), graph_summary(active)],
                                      index=[ui("Temel ağ", "Baseline"), ui("Senaryo ağı", "Scenario")]))
            st.dataframe(pd.DataFrame(access_diagnostics(original, active, incident, teams)),
                         hide_index=True, use_container_width=True)
            st.caption(ui("Yönlü erişim aynı hedef ve başlangıç düğümleriyle karşılaştırılır; 300 m sınırı korunur.",
                          "Directed reachability uses identical target and start nodes; the 300 m limit is preserved."))
        layers=st.session_state.get("route_layers",[])
        # Dispatch only the recommended reachable team after explicit operator approval.
        clock = st.session_state.get("manual_dispatch_clock")
        planned = (name,) if name else ()
        if name and clock is None:
            st.info(ui("Önerilen ekip hazır; sevk onayı bekleniyor.", "Recommended team ready; awaiting dispatch approval."))
            count = st.selectbox(ui("Sevk edilecek varsayımsal ekip sayısı","Number of modeled teams to dispatch"), list(range(1,len(valid)+1)), key="v34_local_count")
            planned = tuple(valid.head(count)["Ekip"])
            label = " + ".join(planned)
            if st.button(ui(f"{label} — Ekibi Yola Çıkar" if count==1 else f"{label} — Ekipleri Yola Çıkar", f"{label} — Dispatch"), key="manual_dispatch", type="primary", use_container_width=True):
                st.session_state["v34_dispatched_teams"] = planned
                st.session_state["manual_dispatch_clock"] = time.monotonic()
                st.session_state.pop("v31_report",None)
                st.rerun()
        dispatched = tuple(st.session_state.get("v34_dispatched_teams", planned)) if clock is not None else ()
        dispatched = tuple(n for n in dispatched if n in set(valid["Ekip"]))
        duration = float(valid.loc[valid["Ekip"].isin(dispatched),"ETA (dk)"].max()) * 60 / 20 if dispatched else 0.0
        elapsed = max(0.0, time.monotonic() - clock) if clock is not None else 0.0
        m=build_map(incident,teams,radius_m=scenario_profile["radius"],departed_team=dispatched)
        folium.Circle(incident,radius=scenario_profile["radius"],color=scenario_profile["color"],fill=True,fill_opacity=.08).add_to(m)
        for layer in layers:
            best=not valid.empty and layer["label"].startswith(valid.iloc[0]["Ekip"]+" —")
            folium.PolyLine(route_coords(layer["graph"],layer["route"]),color="#22C55E" if best else "#94A3B8",weight=6 if best else 3,opacity=.9 if best else .55,tooltip=tr(layer["label"])).add_to(m)
        if closed:
            features=[{"type":"Feature","geometry":{"type":"LineString","coordinates":[[lon,lat] for lat,lon in item["coords"]]},"properties":{}} for item in closed if len(item["coords"])>=2]
            if features:
                folium.GeoJson({"type":"FeatureCollection","features":features},style_function=lambda _: {"color":"#FB7185","weight":3,"dashArray":"5 4"},interactive=False).add_to(m)
        for item in layers:
            team_name = item["label"].split(" — ")[0]
            if team_name not in dispatched:
                continue
            try:
                dispatch_animation(item,incident,scenario_profile,network_mode,traffic_factor,
                                   team_name,item["color"],map_obj=m,
                                   elapsed_seconds=elapsed*20,show_status=(team_name==name))
            except Exception as exc:
                st.warning(ui("Animasyon kullanılamıyor: ","Animation unavailable: ")+str(exc))
        @st.fragment(run_every=1 if clock is not None and elapsed < duration else None)
        def arrival_panel():
            if name and clock is None:
                return
            if not name:
                st.warning(ui("Ulaşabilen ekip yok; alternatif analizler açık.", "No reachable team; alternative analyses available."))
                return
            remaining = max(0.0, duration - (time.monotonic() - clock))
            if remaining > 0:
                st.progress(min(1.0, max(0.0, 1-remaining/max(duration,.001))),
                            text=ui(f"Model varışına {remaining:.0f} saniye (20×)", f"Model arrival in {remaining:.0f} seconds (20×)"))
            elif elapsed < duration:
                st.rerun()
            else:
                st.success(ui("Sevk edilen ekipler model hedefinde.", "Dispatched teams reached the modeled destination."))
        st.caption(ui("Afet konumu için haritaya dokun · Animasyon 20×","Tap map to set incident · Animation 20×"))
        state=st_folium(m,height=480,use_container_width=True,returned_objects=["last_clicked"],key="mobile_map_"+str(eta_signature))
        if state and state.get("last_clicked"):
            clicked=state["last_clicked"]
            point=(float(clicked["lat"]),float(clicked["lng"]))
            if haversine_m(point,CENTER)>network_dist-300:
                st.warning(ui("Yol ağı dışında.","Outside road network."))
            elif haversine_m(point,incident)>15:
                st.session_state["incident"]=point
                st.rerun()
        arrival_panel()
        if name and (clock is None or elapsed < duration) and not scientific_mode:
            if not st.checkbox(ui("Varışı beklemeden tesis ve alternatif rota planla","Plan facilities and alternative routes before arrival"),key="v34_prearrival"):
                st.stop()
        st.caption(ui("3 · Operasyon sonuçları", "3 · Operation results"))
        with st.expander(ui("Ekipler ve rota ayrıntıları","Team and route details"), expanded=True):
            if name and "Baseline ETA" in valid.columns:
                best = valid.iloc[0]
                gain = max(0.0, float(best["Baseline ETA"]) - float(best["ETA (dk)"]))
                st.metric(ui("En kısa mesafe rotasına göre model süre kazancı", "Modeled time saved vs shortest-distance route"), f"{gain:.2f} {ui('dk','min')}")
                st.caption(ui("Aynı açık yol ağı ve varsayımsal hızlar kullanılır. Dijkstra ile süre maliyeti her yönlü kenar için en aza indirilir; mesafe, ETA ve harita aynı kenar kimliklerini kullanır. Saha doğrulaması değildir.", "Same open network and assumed speeds. Dijkstra minimizes time over individual directed edges; distance, ETA and map use the same edge keys. Not field validation."))
            st.dataframe(tr(df[["Ekip","Mesafe (m)","ETA (dk)","Durum"]]),hide_index=True,use_container_width=True)
            st.caption(ui("Yeşil: önerilen rota · Gri: diğerleri · Pembe: model kapanması","Green: selected route · Gray: others · Pink: modeled closure"))
            st.caption(ui("ETA model tahminidir; güvenli geçiş garantisi değildir.","ETA is modeled; no safety guarantee."))
        if assigned_hub:
            st.button(ui(f"{assigned_hub} bölgesel müdahalesine geç", f"Open {assigned_hub} regional response"),
                      key="v32_open_regional", on_click=lambda: st.session_state.update(v32_regional_mode="regional"))
        # Optional real OSM facilities: never substitute invented locations.
        with st.expander(ui("Olay çevresi OSM kayıtları (planlama)","Nearby OSM records (planning)") if name and (clock is None or elapsed < duration) else ui("Varış sonrası önemli noktalar", "Post-arrival facilities") if name else ui("Olay çevresi önemli noktalar (varış yok)", "Nearby facilities (no arrival)")):
            st.caption(ui("OpenStreetMap kayıtları; açık olma, kapasite ve güvenli erişim doğrulanmamıştır. Mesafeler kuş uçuşudur.",
                          "OpenStreetMap records; opening status, capacity and safe access are unverified. Distances are straight-line."))
            facility_radius=st.radio(ui("OSM arama yarıçapı","OSM search radius"),[2000,5000,10000],format_func=lambda x:f"{x//1000} km",horizontal=True,key="v33_facility_radius")
            if st.session_state.get("v33_last_facility_radius",2000)!=facility_radius:
                for key in ("v31_facility_result","v31_facility_status","v31_report","v33_facility_routes","v34_facility_plan"):
                    st.session_state.pop(key,None)
            st.session_state["v33_last_facility_radius"]=facility_radius
            @st.cache_data(ttl=3600, show_spinner=False)
            def nearby_facilities(lat, lon, radius):
                return query_facilities(lat, lon, radius=radius)

            if st.button(ui("OSM noktalarını sorgula", "Query OSM facilities"), key="v31_facilities"):
                st.session_state.pop("v31_report", None)
                st.session_state.pop("v34_facility_plan", None)
                st.session_state.pop("v34_facility_excluded", None)
                st.session_state.pop("v34_visible_route", None)
                try:
                    with st.spinner(ui("OSM kayıtları sorgulanıyor; gerekirse yedek sunucu deneniyor…", "Querying OSM; trying backup if needed…")):
                        rows, source, fetched = nearby_facilities(*incident, facility_radius)
                    st.session_state["v31_facility_result"] = (eta_signature, rows, source, fetched, facility_radius)
                    st.session_state["v31_facility_status"] = (eta_signature, "ok")
                except FacilityQueryError:
                    st.session_state["v31_facility_status"] = (eta_signature, "unavailable")
            facility_result = st.session_state.get("v31_facility_result")
            facility_status = st.session_state.get("v31_facility_status")
            if facility_status == (eta_signature, "unavailable"):
                st.warning(ui("OSM sunucularından yanıt alınamadı. Daha sonra yeniden sorgulayın. Bu, bölgede tesis olmadığı anlamına gelmez.", "OSM providers unavailable. Retry later; this does not mean there are no facilities."))
            if facility_result and facility_result[0] == eta_signature:
                facilities = facility_result[1]
                if len(facility_result) >= 4:
                    st.caption(ui(f"Kaynak: OpenStreetMap / {facility_result[2]} · {facility_result[3]} · {facility_radius//1000} km, en fazla 20 kayıt; her türden en yakın kayıt öncelikli", f"Source: OpenStreetMap / {facility_result[2]} · {facility_result[3]} · {facility_radius//1000} km, up to 20 records; nearest record of each type prioritized"))
                if facility_status == (eta_signature, "unavailable"):
                    st.caption(ui("Önceki başarılı sorgu gösteriliyor.", "Showing previous successful query."))
                if not facilities:
                    st.info(ui("Sorguda kayıt bulunamadı; tesis bulunmadığı anlamına gelmez.", "No records returned; this does not establish absence of facilities."))
                else:
                    fm = style_mission_map(folium.Map(location=incident, zoom_start=13, tiles="OpenStreetMap"))
                    folium.Marker(incident, tooltip=ui("Olay noktası", "Incident"), icon=folium.Icon(color="red")).add_to(fm)
                    folium.Circle(incident, radius=facility_radius, color="#38bdf8", fill=False).add_to(fm)
                    kind_labels = {"hospital":ui("Hastane","Hospital"),"clinic":ui("Klinik","Clinic"),
                                   "fire_station":ui("İtfaiye","Fire station"),"police":ui("Polis","Police"),
                                   "afad":ui("AFAD isimli OSM kaydı","AFAD-named OSM record"),
                                   "ambulance_station":ui("Ambulans istasyonu","Ambulance station"),
                                   "assembly_point":ui("OSM toplanma alanı","OSM assembly point")}
                    kinds=st.multiselect(ui("Tesis türü","Facility types"), list(kind_labels),default=list(kind_labels),
                                         format_func=lambda k:kind_labels[k],key="v34_facility_kinds")
                    shown=[r for r in facilities if r[2] in kinds]
                    labels={f"{r[4]}/{r[5]}":f"{r[1] or kind_labels[r[2]]} · {kind_labels[r[2]]} · OSM {r[4]}/{r[5]}" for r in shown}
                    for distance, facility, kind, point, osm_type, osm_id in shown:
                        kind_label=kind_labels[kind]
                        st.text(f"{facility or kind_label} · {kind_label} · {distance:.0f} m")
                        st.link_button("OpenStreetMap", f"https://www.openstreetmap.org/{osm_type}/{osm_id}")
                        folium.Marker(point, tooltip=escape(f"{facility or kind_label} · {distance:.0f} m")).add_to(fm)
                    st.caption(ui("AFAD isim eşleşmesi ve OSM toplanma etiketi resmî doğrulama değildir. Tesisler örnek başlangıç/hedef olarak kullanılır.", "AFAD name matches and OSM assembly tags are not official verification. Facilities are hypothetical origins/destinations."))
                    st_folium(fm, height=320,use_container_width=True,returned_objects=[],key="v31_facility_map")
                    direction=st.radio(ui("Rota yönü","Route direction"),["inbound","outbound"],
                        format_func=lambda d:ui("Tesis / alternatif alan → olay","Facility / alternative area → incident") if d=="inbound" else ui("Olay → tesis / toplanma alanı","Incident → facility / assembly point"),
                        key="v34_facility_direction")
                    excluded=st.multiselect(ui("Senaryoda kullanılamaz varsayılan noktalar","Points assumed unavailable in this scenario"),list(labels),
                        format_func=lambda k:labels[k],key="v34_facility_excluded")
                    route_sig=(eta_signature,facility_result[3],facility_radius,tuple(shown),direction,tuple(sorted(excluded)))
                    plan=st.session_state.get("v34_facility_plan")
                    if plan and plan["signature"]!=route_sig:
                        st.session_state.pop("v34_facility_plan",None)
                        st.session_state.pop("v31_report",None)
                        plan=None
                    if st.button(ui("Tesis ve alternatif alan rotalarını hesapla","Calculate facility and alternative-area routes"),key="v33_facility_access"):
                        access_rows=[]
                        g=st.session_state["active_graph"]
                        original=st.session_state["rescue_original_graph"]
                        with st.spinner(ui("Mevcut yönlü graf üzerinde hesaplanıyor","Computing on existing directed graph")):
                            for straight,facility,kind,point,osm_type,osm_id in shown:
                                identity=f"{osm_type}/{osm_id}"
                                row={"Tesis":facility or kind_labels[kind],"Tür":kind_labels[kind],"OSM":identity,"Kuş uçuşu (m)":round(straight),"Yol (m)":None,"Model ETA (dk)":None,"Durum":"Eldeki ağda yönlü rota yok veya 300 m sınırı aşıldı","kind":kind,"coords":[],"edge_count":0,"point":point}
                                if identity in excluded:
                                    row["Durum"]="Senaryoda kullanılamaz"
                                else:
                                    try:
                                        incident_node=checked_node(original,incident)
                                        facility_node=checked_node(original,point)
                                        origin,target=(facility_node,incident_node) if direction=="inbound" else (incident_node,facility_node)
                                        route=response_route(g,origin,target,network_mode,traffic_factor,incident,scenario_profile)
                                        row.update({"Yol (m)":round(route_length(g,route),1),"Model ETA (dk)":estimate_eta(g,route,network_mode,traffic_factor,incident,scenario_profile),"Durum":"Model rotası bulundu","coords":route_coords(g,route),"edge_count":len(route)-1})
                                    except (nx.NetworkXNoPath,nx.NodeNotFound,ValueError):
                                        pass
                                access_rows.append(row)
                        reachable=[r for r in access_rows if r["Model ETA (dk)"] is not None]
                        response=[r for r in reachable if r["kind"] in ("afad","ambulance_station","fire_station")]
                        assembly=[r for r in reachable if r["kind"]=="assembly_point"]
                        candidates=(response or assembly) if direction=="inbound" else assembly
                        recommended=min(candidates,key=lambda r:(r["Model ETA (dk)"],r["OSM"]))["OSM"] if candidates else None
                        plan={"signature":route_sig,"rows":access_rows,"direction":direction,"recommended":recommended}
                        st.session_state["v34_facility_plan"]=plan
                        st.session_state.pop("v31_report",None)
                    if plan:
                        visible=[{k:(round(v,2) if k=="Model ETA (dk)" and v is not None else v) for k,v in r.items() if k not in ("kind","coords","point","edge_count")} for r in plan["rows"]]
                        st.dataframe(pd.DataFrame(visible),hide_index=True,use_container_width=True)
                        reachable=[r for r in plan["rows"] if r["coords"]]
                        recommended=plan["recommended"]
                        if recommended:
                            rec=next(r for r in reachable if r["OSM"]==recommended)
                            st.success(ui(f"Model önerisi: {rec['Tesis']} · {rec['Model ETA (dk)']:.2f} dk",f"Modeled recommendation: {rec['Tesis']} · {rec['Model ETA (dk)']:.2f} min"))
                            if direction=="inbound" and rec["kind"]=="assembly_point":
                                st.warning(ui("Müdahale tesisi erişilemiyor veya seçili değil. Toplanma alanı yalnızca varsayımsal alternatif ekip başlangıcıdır; gerçek ekip bulunduğu anlamına gelmez.","No eligible response facility. Assembly point is only a hypothetical alternative origin; no actual crew is implied."))
                        else:
                            st.info(ui("Bu yön için uygun öneri yok; diğer hesaplanmış rotalar ayrı incelenebilir.","No eligible recommendation for this direction; other computed routes can be inspected."))
                        if reachable:
                            options=[r["OSM"] for r in reachable]
                            chosen=st.selectbox(ui("Haritada gösterilecek hesaplanmış rota","Computed route to display"),options,index=options.index(recommended) if recommended in options else 0,format_func=lambda k:labels[k],key="v34_visible_route")
                            row=next(r for r in reachable if r["OSM"]==chosen)
                            if plan.get("displayed") != chosen:
                                plan["displayed"] = chosen
                                st.session_state.pop("v31_report", None)
                            rm=style_mission_map(folium.Map(location=incident,zoom_start=13,tiles="OpenStreetMap"))
                            folium.Marker(incident,tooltip=ui("Olay","Incident"),icon=folium.Icon(color="red")).add_to(rm)
                            folium.Marker(row["point"],tooltip=escape(row["Tesis"]),icon=folium.Icon(color="green")).add_to(rm)
                            if len(row["coords"])>1:
                                folium.PolyLine(row["coords"],color="#22c55e",weight=6,tooltip=ui("Yönlü Dijkstra rotası","Directed Dijkstra route")).add_to(rm)
                            rm.fit_bounds(row["coords"]+[incident,row["point"]],padding=(20,20),max_zoom=16)
                            st_folium(rm,height=390,use_container_width=True,returned_objects=[],key="v34_facility_route_map")
                            st.caption(ui(f"Model yol uzunluğu: {row['Yol (m)']} m · ETA {row['Model ETA (dk)']:.2f} dk · {row['edge_count']} yönlü kenar.",f"Modeled road length: {row['Yol (m)']} m · ETA {row['Model ETA (dk)']:.2f} min · {row['edge_count']} directed edges."))
                        st.caption(ui("Yol düğümüne erişim 300 m ile sınırlıdır. Düğüme kadar olan mesafe ETA'ya dahil değildir. Tesis açıklığı, kapasite ve güvenlik doğrulanmamıştır.","300 m network access limit. Snap distances are excluded from ETA. Availability, capacity and safety are not verified."))
        guided_navigation()
        st.caption(ui("Varış, 20× hızlandırılmış model saatine dayanır; gerçek ekip takibi değildir.", "Arrival follows the accelerated model clock; not real team tracking."))

if selected_analysis == "research":
    st.subheader(ui("Bilimsel deney laboratuvarı","Research experiment lab"))
    st.caption(ui("Gerçek yol ağı üzerinde kontrollü etki deneyleri; şiddet ve risk değerleri varsayımsaldır. Hesaplanmamış veriler gösterilmez.","Controlled experiments on real road topology; severity and risk are hypothetical. No uncomputed observations are shown."))
    st.latex(r"P^*=\arg\min_P \sum_{e\in P}w_e")
    st.latex(r"w_e^(r)=d_e(1+\alpha r_e)")
    st.caption(ui("Her noktada şiddet 1–5 için kapanmasız ve kapanmalı eşleştirilmiş senaryo: toplam 10–30 hesap. Aynı ekipler ve ağ korunur.","Ten to thirty matched scenarios: severity 1–5, closures off/on at each location; same graph and team positions."))
    G0=st.session_state.get("rescue_original_graph")
    if G0 is None:
        st.info(ui("Önce yerel rota analizini tamamla.","Complete local route analysis first."))
    else:
        npoints=st.radio(ui("Deney olay noktası sayısı","Number of incident locations"),[1,2,3],horizontal=True,key="v33_exp_points")
        signature=(eta_signature,npoints,"V33")
        st.caption(ui("İlk nokta seçilen olaydır; ek noktalar yaklaşık 400 m kuzey/güneyindeki gerçek yol düğümlerinden, ağ kapsaması varsa alınır. Veri tarihleri CSV'de kaydedilir.","First point is the chosen incident; extra points are actual road nodes approximately 400 m north/south where covered. Data timestamps are exported."))
        if st.button(ui("Kontrollü deneyleri çalıştır","Run controlled experiments"),key="v33_run_experiments",type="primary"):
            st.session_state.pop("v33_experiment_results",None)
            try:
                starts=[]
                for i,team in enumerate(teams):
                    try: starts.append((TEAM_NAMES[i],checked_node(G0,team)))
                    except (ValueError,nx.NetworkXNoPath,nx.NodeNotFound): continue
                points=[(tuple(incident),checked_node(G0,incident))]
                for offset in (.0036,-.0036):
                    if len(points)>=npoints: break
                    p=(incident[0]+offset,incident[1])
                    try:
                        node=checked_node(G0,p)
                        if node not in [n for _,n in points]: points.append((gm.node_point(G0,node),node))
                    except (ValueError,nx.NetworkXNoPath,nx.NodeNotFound): continue
                if len(points)<npoints: st.warning(ui(f"Ağda {len(points)} farklı uygun olay noktası bulunabildi.",f"Only {len(points)} distinct eligible points were found."))
                bar=st.progress(0.,text=ui("Ölçümler hesaplanıyor","Computing measurements"))
                rows=research.run(G0,starts,points,DISASTER_PROFILES[scenario_type],network_mode,traffic_factor,risk_alpha,simulate_road_closures,len(teams),district,scenario_type,progress=lambda x:bar.progress(x))
                for row in rows:
                    for name,node in starts: row["Başlangıç: "+name]=str(node)
                    row["Yol ağı yarıçapı (m)"]=network_dist
                    row["Ekip konumları"]=str(teams)
                st.session_state["v33_experiment_results"]=(signature,rows)
                st.session_state.pop("v31_report",None)
                bar.empty()
            except Exception as exc:
                st.warning(ui("Deney tamamlanamadı; ölçülmemiş sonuç yayımlanmadı.","Experiment incomplete; unmeasured results were not published."))
                st.caption(str(exc))
        saved=st.session_state.get("v33_experiment_results")
        if saved and saved[0]==signature:
            results=pd.DataFrame(saved[1])
            a,b,c=st.columns(3)
            a.metric(ui("Ölçülen senaryo","Measured scenarios"),len(results))
            b.metric(ui("Ortalama model erişimi","Mean model access"),f"{results['Erişim (%)'].mean():.1f}%")
            c.metric(ui("Ortalama hesaplama","Mean calculation"),f"{results['Hesaplama (ms)'].mean():.0f} ms")
            st.caption(ui("Açık: simüle kapanma etkin. Kapalı: aynı şiddette kapanmasız kontrol.","On: simulated closures enabled. Off: matched control with no closures."))
            access=results.groupby(["Şiddet","Kapanma"])["Erişim (%)"].mean().unstack()
            st.caption(ui("Şiddete göre model erişimi (%)","Accessibility (%) by model severity")); st.line_chart(access)
            results["En hızlı ETA (dk)"]=pd.to_numeric(results["En hızlı ETA (dk)"],errors="coerce")
            eta=results.groupby(["Şiddet","Kapanma"])["En hızlı ETA (dk)"].mean().unstack()
            st.caption(ui("Ulaşılabilen senaryolarda şiddete göre model ETA (dk)","Mean ETA by severity among reachable cases (min)")); st.line_chart(eta)
            st.dataframe(results,hide_index=True,use_container_width=True)
            st.download_button(ui("Ölçülen deney verisini CSV indir","Download measured CSV"),results.to_csv(index=False).encode("utf-8-sig"),"isparta_V33_deneyler.csv","text/csv",key="v33_exp_csv")
            st.caption(ui("ETA bulunmayan senaryolar ortalama ETA'ya katılmaz; erişim metriğinde yer alır. Hesaplama süresi cihaz ve ağ boyutuna bağlıdır.","Unreachable cases are excluded from mean ETA but included in accessibility. Runtime depends on hardware and network size."))
        st.subheader(ui("Kritik yönlü kenar deneyi","Critical directed edge experiment"))
        st.caption(ui("Önerilen rotanın en uzun beş kenarı tek tek çıkarılır; erişim öncesi/sonrası ölçülür. Tüm ağın merkezilik analizi değildir.","Individually remove up to five longest edges of the recommended route. Measure access before/after; this is not whole-network centrality."))
        if st.button(ui("Kritik kenarları ölç","Measure critical edges"),key="v33_critical_run"):
            try:
                active=st.session_state["active_graph"]
                starts=[]
                for i,team in enumerate(teams):
                    try: starts.append((TEAM_NAMES[i],checked_node(G0,team)))
                    except (ValueError,nx.NetworkXNoPath,nx.NodeNotFound): continue
                target=checked_node(G0,incident)
                valid=sorted([r for r in st.session_state["route_rows"] if r.get("ETA (dk)") is not None],key=lambda r:r["ETA (dk)"])
                if not valid: raise ValueError("Önerilen erişilebilir rota yok.")
                layer=next(d for d in st.session_state["route_layers"] if d["label"].startswith(valid[0]["Ekip"]+" —"))
                with st.spinner(ui("Tek kenar kaldırma deneyleri çalışıyor","Running single-edge removal experiments")):
                    results=research.critical_edges(active,starts,target,layer["route"],network_mode,traffic_factor,incident,scenario_profile)
                st.session_state["v33_critical_results"]=(eta_signature,results)
            except Exception as exc: st.warning(str(exc))
        saved_edges=st.session_state.get("v33_critical_results")
        if saved_edges and saved_edges[0]==eta_signature:
            frame=pd.DataFrame(saved_edges[1])
            st.dataframe(frame,hide_index=True,use_container_width=True)
            st.download_button(ui("Kenar deneylerini indir","Download edge experiments"),frame.to_csv(index=False).encode("utf-8-sig"),"isparta_V33_kritik_kenarlar.csv","text/csv",key="v33_critical_csv")

if selected_analysis == "report":
    df = pd.DataFrame(st.session_state.get("route_rows", []))
    if not df.empty:
        df = df.sort_values("ETA (dk)", na_position="last")
    closed_roads = st.session_state.get("simulated_closed_roads", [])
    # PROFESYONEL PDF RAPORU
    st.subheader(tr("📄 Profesyonel Simülasyon Raporu"))

    st.caption("Rapor, mevcut senaryoda hesaplanan sonuçları içerir. Tahliye analizi yapılmışsa haritalı tahliye raporu da eklenir.")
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
            from matplotlib import font_manager
            pdfmetrics.registerFont(TTFont("RescueSans", font_manager.findfont("DejaVu Sans")))
            pdfmetrics.registerFont(TTFont("RescueSansBold", font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans", weight="bold"))))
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

            # ÖNERİLEN EN HIZLI EKİP
            valid_rows = [
                row for row in st.session_state["route_rows"]
                if row["Mesafe (m)"] is not None
            ]

            best_team = (
                min(valid_rows, key=lambda x: x["ETA (dk)"])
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
                tr("AFET SİMÜLASYONU RAPORU") + " (V34)",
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
                ["İlçe", district],
                ["İlçe merkezine uzaklık", f"{haversine_m(CENTER, incident):.0f} m (kuş uçuşu)"],
                ["Konum doğruluğu", "Yaklaşık - kuş uçuşu"],

                ["Rapor tarihi (UTC)", datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M")]
            ]

            info_table = Table(
                tr(info_data),
                colWidths=[165, 315]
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
            elements.append(Paragraph("VERİ KAYNAĞI VE GRAF MODELİ", styles["Heading2"]))
            original = st.session_state.get("rescue_original_graph")
            active = st.session_state.get("active_graph")
            if original is not None and active is not None:
                elements.append(Paragraph(escape(
                    f"Kaynak: {original.graph.get('rescue_data_source', 'OpenStreetMap / GraphML')}; "
                    f"yükleme: {original.graph.get('rescue_loaded_at', 'bilinmiyor')}. "
                    f"Analiz yarıçapı: {network_dist} m; risk ağırlığı α: {risk_alpha}. Veri üretim tarihi: {original.graph.get('rescue_snapshot_timestamp', 'bilinmiyor')}. "
                    f"Başlangıç grafı: {original.number_of_nodes()} düğüm, {original.number_of_edges()} yönlü kenar. "
                    f"Açık graf: {active.number_of_nodes()} düğüm, {active.number_of_edges()} kenar. "
                    f"Zayıf bağlantılı bileşen: {nx.number_weakly_connected_components(active)}. "
                    "Dijkstra ile süre maliyeti en aza indirilir. Yol verisi OpenStreetMap katkıcılarına aittir. "
                    "Yükleme tarihi veri üretim tarihi değildir. Ekip, afet etkisi ve trafik değerleri model varsayımlarıdır."
                ), styles["Normal"]))
            elements.append(Spacer(1, 8))

            # EN YAKIN EKİP ÖZETİ
            elements.append(Paragraph(
                tr("<b>EN DÜŞÜK MODEL ETA DEĞERİNE SAHİP EKİP</b>"),
                styles["Heading2"]
            ))

            if best_team:
                summary_text = (
                    f"Önerilen ekip (en düşük model ETA): "
                    f"<b>{escape(str(best_team['Ekip']))}</b><br/>"
                    f"Yol ağı mesafesi: "
                    f"<b>{best_team['Mesafe (m)']:.1f} metre</b><br/>Model ETA: <b>{best_team['ETA (dk)']:.2f} dk</b>"
                )
            else:
                summary_text = (
                    "Rota bulunamadığı için önerilen ekip belirlenemedi."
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


            # Export the same directed reachability diagnostics as the UI.
            original_pdf = st.session_state.get("rescue_original_graph")
            active_pdf = st.session_state.get("active_graph")
            if original_pdf is not None and active_pdf is not None:
                elements.append(Paragraph(ui("Graf ve erişim tanısı", "Graph and access diagnostics"), styles["Heading2"]))
                for label, graph_pdf in ((ui("Temel ağ", "Baseline"), original_pdf),
                                         (ui("Senaryo ağı", "Scenario"), active_pdf)):
                    summary = graph_summary(graph_pdf)
                    elements.append(Paragraph(
                        f"{label}: " + "; ".join(f"{key}: {value}" for key, value in summary.items()),
                        styles["Normal"]))
                for row in access_diagnostics(original_pdf, active_pdf, incident, teams):
                    elements.append(Paragraph(
                        f"{row['Ekip']}: {row['Tanı']}; ağa uzaklık: {row['Ağa uzaklık (m)']} m; "
                        f"temel erişim: {'evet' if row['Temel erişim'] else 'hayır'}; "
                        f"senaryo erişimi: {'evet' if row['Senaryo erişimi'] else 'hayır'}",
                        styles["Normal"]))
                elements.append(Paragraph(
                    ui("Yönlü ağ erişimi, aynı düğümler ve 300 m ekip bağlantı sınırı ile karşılaştırılır. Kaynak: OpenStreetMap katkıcıları.",
                       "Directed reachability compares identical nodes and a 300 m team snapping limit. Source: OpenStreetMap contributors."),
                    styles["Normal"]))
                elements.append(Spacer(1, 8))
            elements.append(Paragraph(escape(ui("Ekip yerleşimi: ", "Team placement: ") + (ui("Gerçek yol düğümlerindeki varsayımsal ekipler", "Hypothetical teams on real network nodes") if placement == "road" else ui("Sabit örnek ekip koordinatları", "Fixed sample team coordinates"))), styles["Normal"]))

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
            from copy import deepcopy
            warning_style = deepcopy(styles["Normal"])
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

            plan = st.session_state.get("v34_facility_plan")
            if plan and plan["signature"][0] != eta_signature:
                plan = None
            append_pdf_route_maps(elements, styles, st.session_state["active_graph"], incident,
                                  scenario_profile, teams, st.session_state.get("route_layers", []),
                                  st.session_state.get("simulated_closed_roads", []), facility_plan=plan)

            elements.append(PageBreak())
            elements.append(Paragraph("EK ANALİZLER VE BİLİMSEL KAYNAKLAR", styles["Heading2"]))
            closure = st.session_state.get("closure_result")
            risk = st.session_state.get("risk_result")
            for heading, result, keys in (
                ("Tek yol kapanması", closure, ("team","normal","alternative","error")),
                ("Risk ağırlıklı rota", risk, ("team","normal_m","risk_m","normal_risk","route_risk")),
            ):
                elements.append(Paragraph(heading, styles["Heading3"]))
                if result:
                    for k in keys:
                        if k in result:
                            elements.append(Paragraph(escape(f"{k}: {result[k]}"), styles["Normal"]))
                else:
                    elements.append(Paragraph("Bu senaryoda analiz çalıştırılmadı.", styles["Normal"]))
            elements.append(Paragraph("Ekiplerin başlangıç koordinatları ve rota düğümleri", styles["Heading3"]))
            for i, point in enumerate(teams):
                elements.append(Paragraph(escape(f"{TEAM_NAMES[i]}: {point[0]:.6f}, {point[1]:.6f}"), styles["Normal"]))
            for item in st.session_state.get("route_layers", []):
                route = item["route"]
                elements.append(Paragraph(escape(f"{item['label']} | Düğüm sayısı: {len(route)} | Başlangıç: {route[0]} | Hedef: {route[-1]}"), styles["Normal"]))
            elements.append(Paragraph("Bölgesel müdahale ve önemli noktalar", styles["Heading3"]))
            if assigned_hub:
                elements.append(Paragraph(escape(f"Varsayımsal bölgesel plan: {assigned_hub} merkezi, {', '.join(regional.REGIONS[assigned_hub])}; iki bölgesel ekip. Bu rapor dört yerel örnek ekibin ayrı deneyidir. Bölgesel araç rotası kendi raporunda hesaplanır."), styles["Normal"]))
            else:
                elements.append(Paragraph("Isparta Merkez bağımsız yerel ağ deneyidir.", styles["Normal"]))
            facility_saved = st.session_state.get("v31_facility_result")
            facility_status = st.session_state.get("v31_facility_status")
            if facility_saved and facility_saved[0] == eta_signature:
                if len(facility_saved) >= 4:
                    elements.append(Paragraph(escape(f"OSM sorgu kaynağı: {facility_saved[2]} | {facility_saved[3]} | {(facility_saved[4] if len(facility_saved)>4 else 2000)//1000} km, en fazla 20 kayıt; her türden en yakın kayıt öncelikli."), styles["Normal"]))
                if facility_status == (eta_signature, "unavailable"):
                    elements.append(Paragraph("Son yenileme başarısız; önceki başarılı sorgu gösteriliyor.", styles["Normal"]))
                if not facility_saved[1]:
                    elements.append(Paragraph("Sorguda kayıt dönmedi; tesis bulunmadığını kanıtlamaz.", styles["Normal"]))
                for distance, facility, kind, point, osm_type, osm_id in facility_saved[1]:
                    elements.append(Paragraph(escape(f"{facility or kind} | {kind} | kuş uçuşu {distance:.0f} m | OSM {osm_type}/{osm_id}"), styles["Normal"]))
                elements.append(Paragraph("Tesislerin kapasitesi, açık olma durumu ve güvenli erişimi doğrulanmamıştır.", styles["Normal"]))
            elif facility_status == (eta_signature, "unavailable"):
                elements.append(Paragraph("OSM sorgusu tamamlanamadı; tesislerin varlığı bilinmiyor.", styles["Normal"]))
            else:
                elements.append(Paragraph("Bu senaryoda önemli nokta sorgusu yapılmadı.", styles["Normal"]))
            elements.append(Paragraph("Tesis ve alternatif alan rotaları (V34)",styles["Heading3"]))
            if plan and plan["signature"][0]==eta_signature:
                direction="Tesis / alan → olay" if plan["direction"]=="inbound" else "Olay → tesis / alan"
                elements.append(Paragraph(escape(f"Yön: {direction}. Önerilen OSM kimliği: {plan['recommended'] or 'yok'}. Seçili senaryo grafı, 300 m erişim sınırı, Dijkstra süre maliyeti."),styles["Normal"]))
                for row in plan["rows"]:
                    eta=row["Model ETA (dk)"]
                    metric=f"{row['Yol (m)']} m | {eta:.2f} dk | {row['edge_count']} yönlü kenar" if eta is not None else "Mesafe/ETA yok"
                    elements.append(Paragraph(escape(f"{row['Tesis']} | {row['Tür']} | OSM {row['OSM']} | {metric} | {row['Durum']}"),styles["Normal"]))
                elements.append(Paragraph("Toplanma alanı yalnızca alternatif model başlangıcı/hedefidir; gerçek ekip, tesis açıklığı ve güvenli erişim doğrulanmamıştır.",styles["Normal"]))
            else:
                elements.append(Paragraph("Bu senaryoda tesis rotası hesaplanmadı.",styles["Normal"]))
            if st.session_state.get("manual_dispatch_clock") is not None:
                elements.append(Paragraph(escape("Onaylanan model ekipleri: "+", ".join(st.session_state.get("v34_dispatched_teams",()))),styles["Normal"]))
            elements.append(Paragraph("Bilimsel kontrollü deneyler (V33)", styles["Heading3"]))
            exp=st.session_state.get("v33_experiment_results")
            if exp and exp[0][0]==eta_signature and exp[1]:
                frame=pd.DataFrame(exp[1]); frame["En hızlı ETA (dk)"]=pd.to_numeric(frame["En hızlı ETA (dk)"],errors="coerce")
                elements.append(Paragraph(escape(f"Ölçülen {len(frame)} senaryo; ortalama erişim {frame['Erişim (%)'].mean():.1f}%; ortalama hesaplama {frame['Hesaplama (ms)'].mean():.1f} ms. Aynı ağ ve ekip yerleşiminde eşleştirilmiş kapanmalı/kapanmasız ölçümler; CSV deney laboratuvarından alınabilir."),styles["Normal"]))
                for (severity,closure),group in frame.groupby(["Şiddet","Kapanma"]):
                    eta=group["En hızlı ETA (dk)"].mean()
                    elements.append(Paragraph(escape(f"Şiddet {severity}, kapanma {closure}: erişim ortalaması {group['Erişim (%)'].mean():.1f}%; erişilebilen senaryolarda ortalama ETA {eta:.2f} dk." if pd.notna(eta) else f"Şiddet {severity}, kapanma {closure}: erişim ortalaması {group['Erişim (%)'].mean():.1f}%; ETA yok."),styles["Normal"]))
            else:
                elements.append(Paragraph("Bu senaryoda kontrollü deney çalıştırılmadı.",styles["Normal"]))
            elements.append(Paragraph("Kaynakça", styles["Heading3"]))
            for source in (
                "Dijkstra, E. W. (1959). A note on two problems in connexion with graphs. DOI: 10.1007/BF01386390.",
                "Boeing, G. (2017). OSMnx. DOI: 10.1016/j.compenvurbsys.2017.05.004.",
                "OpenStreetMap contributors — https://www.openstreetmap.org/copyright",
                "NetworkX — https://networkx.org/",
            ):
                elements.append(Paragraph(escape(source), styles["Normal"]))
            elements.append(Paragraph('<link href="https://ispartarescueai.com" color="blue">https://ispartarescueai.com</link>', styles["Normal"]))
            elements.append(Paragraph("Proje ekibi: Oğuz Kağan Başaran, Mehmet Ali Çakmak.", styles["Normal"]))
            doc.build(
                elements,
                onFirstPage=add_page_number,
                onLaterPages=add_page_number
            )

            report_bytes = buffer.getvalue()
            if st.session_state.get("v2_pdf"):
                from pypdf import PdfWriter
                writer = PdfWriter()
                writer.append(BytesIO(report_bytes))
                writer.append(BytesIO(st.session_state["v2_pdf"]))
                combined = BytesIO()
                writer.write(combined)
                writer.close()
                report_bytes = combined.getvalue()
            st.session_state["v31_report"] = (eta_signature, english, report_bytes)
            st.success(tr("Profesyonel PDF raporu hazırlandı!"))
    saved_report = st.session_state.get("v31_report")
    if saved_report and saved_report[:2] == (eta_signature, english):
        st.download_button(
            tr("⬇️ Profesyonel PDF Raporunu İndir"),
            data=saved_report[2],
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
                    alternative = response_route(G,route[0],route[-1],network_mode,traffic_factor,incident,scenario_profile,objective="distance")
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
            graph, u, v, incident, profile, data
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
    if not isinstance(route,gm.Route):
        route=gm.from_nodes(graph,route,weight)
    length = gm.length_m(graph,route)
    exposure = sum(float(d["length"])*float(d.get("risk",0)) for _,_,_,d in gm.route_edges(graph,route))
    return length, exposure/length if length else 0.0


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
                        G, u, v, incident, scenario_profile, data
                    )

                    risk = scenario_profile["risk"] * exposure

                    data["risk"] = risk
                    data["risk_cost"] = (
                        float(data.get("length", 1))
                        * (1 + risk * risk_alpha)
                    )

                try:
                    risk_route = response_route(G,chosen["route"][0],chosen["route"][-1],network_mode,traffic_factor,incident,scenario_profile,objective="risk",alpha=risk_alpha)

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
            background: #e9efec !important;
        }
        .leaflet-control-attribution {
        background: rgba(255,255,255,.94) !important;
        color: #152238 !important;
        font-size: 10px;
        white-space: normal;
        overflow-wrap: anywhere;
        max-width: 100%;
    }
    .leaflet-control-attribution a { color: #174c79 !important; }
    .leaflet-control-scale-line {
            background: #152238 !important;
            color: white !important;
            border-color: #94A3B8 !important;
        }
        </style>
        """)))

        # OSM tile layer supplies the native Leaflet attribution; do not overlay it.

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
    ) or "alternative_result" not in st.session_state:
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
                        try:
                            start = checked_node(original, team)
                            target = checked_node(original, incident)
                            route = response_route(G, start, target, mode, traffic_factor, incident, scenario_profile)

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
        coords=gm.edge_points(graph,u,v,d); segments.append([(x,y) for y,x in coords]); risk=profile['risk']*disaster_exposure(graph,u,v,incident,profile,d)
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
    for i,p in enumerate(teams): story.append(Paragraph(f'<link href="https://www.openstreetmap.org/?mlat={p[0]}&amp;mlon={p[1]}#map=16/{p[0]}/{p[1]}" color="blue">{TEAM_NAMES[i]} — haritada aç</link>',styles['Normal']))
    append_pdf_route_maps(story, styles, graph, incident, profile, teams, [], closed, destinations, starts, [(coords, f"Tahliye güzergâhı {i+1}") for i,coords in enumerate(lines)])
    SimpleDocTemplate(buf,pagesize=A4).build(story); return buf.getvalue()


# V2: Graf teorisi tabanlı tahliye ve raporlama
if selected_analysis == "v2":
    st.header('Kapasite Kısıtlı Mekânsal Tahsis ve Topolojik Ağ Analizi')
    st.caption(f'Mekânsal afet senaryosu: {scenario_type} | Merkez: {incident[0]:.5f}, {incident[1]:.5f} | Etki yarıçapı: {scenario_profile["radius"]} m')
    st.warning('Isparta araştırma simülasyonu: alanlar, nüfus ve riskler varsayımsaldır; gerçek tahliye talimatı değildir.')
    areas = st.data_editor(pd.DataFrame([
        {'Alan':district+' örnek alan 1','Enlem':CENTER[0]-.0098,'Boylam':CENTER[1]-.0216,'Kapasite':500},
        {'Alan':district+' örnek alan 2','Enlem':CENTER[0]+.025,'Boylam':CENTER[1]-.015,'Kapasite':700},
        {'Alan':district+' örnek alan 3','Enlem':CENTER[0]+.0052,'Boylam':CENTER[1]+.0084,'Kapasite':400},
    ]), num_rows='dynamic', key='v2_areas')
    origins = st.data_editor(pd.DataFrame([{'Enlem':incident[0]+0.008,'Boylam':incident[1]+0.008,'Kişi':250}, {'Enlem':CENTER[0]+.0152,'Boylam':CENTER[1]-.0066,'Kişi':350}]), num_rows='dynamic', key='v2_origins')
    alpha = risk_alpha
    st.caption(f'Ortak risk ağırlığı α = {alpha:g}; senaryo ayarlarından değiştirilebilir.')
    team_choice = st.radio('Ekip konumu — haritada aç',TEAM_NAMES,horizontal=True,key='v2_team')
    team_point = teams[TEAM_NAMES.index(team_choice)]
    tm = folium.Map(location=team_point,zoom_start=15)
    folium.Marker(team_point,tooltip=team_choice).add_to(tm)
    st_folium(tm,height=280,use_container_width=True,returned_objects=[],key='v2_team_map')
    evac_signature = (eta_signature, areas.to_json(), origins.to_json(), alpha)
    if st.session_state.get("evac_signature") != evac_signature:
        st.session_state.pop("v2_pdf", None)
        st.session_state.pop("v2_html", None)
        st.session_state["evac_signature"] = evac_signature
    if st.button('Düğüm tabanlı tahliye ve risk analizi',key='v2_run'):
        st.session_state.pop('v2_pdf',None)
        st.session_state.pop('v2_html',None)
        try:
            for frame, count_col in ((areas, 'Kapasite'), (origins, 'Kişi')):
                if frame.empty or frame[['Enlem','Boylam',count_col]].isna().any().any():
                    raise ValueError('Koordinat ve kişi/kapasite alanları boş bırakılamaz.')
                for _, row in frame.iterrows():
                    lat, lon, count = float(row['Enlem']), float(row['Boylam']), float(row[count_col])
                    if not all(map(math.isfinite,(lat,lon,count))) or not 0 <= count <= 100000 or count != int(count) or haversine_m(CENTER,(lat,lon)) > network_dist:
                        raise ValueError('Geçersiz koordinat veya kapasite/nüfus değeri (0–100000 tam sayı, seçilen ağ alanı içinde).')
            G0 = get_network('Yaya',network_dist)
            G, closed = simulate_road_closures(G0,incident,scenario_profile,scenario_severity) if auto_closures else (G0.copy(),[])
            for u,v,k,d in G.edges(keys=True,data=True):
                d['v2risk'] = scenario_profile['risk']*disaster_exposure(G,u,v,incident,scenario_profile,d)
                d['v2cost'] = max(0.01,float(d.get('length',1)))*(1+alpha*d['v2risk'])
            # Yüksek riskli bağlantılar araştırma senaryosunda dışlanır.
            excluded = [(u,v,k) for u,v,k,d in G.edges(keys=True,data=True) if d['v2risk']>=0.75]
            for u,v,k in excluded:
                closed.append({'u':u,'v':v,'key':k,'coords':gm.edge_points(G,u,v,G[u][v][k])})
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
                        paths[i,j]=gm.from_nodes(G,routes[dest],'v2cost')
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
                        rows.append([str(i+1),name,count,round(route_length(G,route)),len(route)])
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
    # Single small query; avoid OSMnx's global timeout and automatic retries.
    import requests
    query = f'[out:json][timeout:7];way["building"](around:350,{lat:.6f},{lon:.6f});out geom 350;'
    response = requests.post('https://overpass-api.de/api/interpreter', data={'data': query}, timeout=(3, 10))
    response.raise_for_status()
    result = []
    for item in response.json().get('elements', []):
        points = [[float(p['lon']), float(p['lat'])] for p in item.get('geometry', [])]
        if len(points) < 4 or points[0] != points[-1]: continue
        tags = item.get('tags', {})
        try:
            h = float(str(tags.get('height', '')).replace(' m',''))
            if not math.isfinite(h) or h <= 0: raise ValueError()
        except (ValueError, TypeError):
            try: h = float(tags.get('building:levels', 3))*3
            except (ValueError, TypeError): h = 9
        if not math.isfinite(h) or h <= 0: h = 9
        result.append({'polygon': points, 'height': min(h,150)})
    return result


def rescue_demo_buildings(lat, lon):
    # Explicitly fictional geometry; never represented as actual Isparta buildings.
    rng = random.Random(42)
    result = []
    for i in range(-4,5):
        for j in range(-4,5):
            if i == 0 or j == 0: continue
            x = lon + (i*68+rng.uniform(-8,8))/(111000*math.cos(math.radians(lat)))
            y = lat + (j*68+rng.uniform(-8,8))/111000
            w = rng.uniform(14,33)/(111000*math.cos(math.radians(lat)))
            h = rng.uniform(12,28)/111000
            result.append({'polygon': [[x,y],[x+w,y],[x+w,y+h],[x,y+h],[x,y]], 'height': rng.uniform(9,30)})
    return result


def rescue_compare(G, start, end):
    result=[]
    for objective,label,color in [("distance",ui("En kısa","Shortest"),"#38bdf8"),("time",ui("En hızlı","Fastest"),"#fbbf24"),("risk",ui("Düşük model risk maliyeti","Lower model risk cost"),"#34d399")]:
        route=response_route(G,start,end,network_mode,traffic_factor,incident,scenario_profile,objective,risk_alpha)
        totals=gm.metrics(G,route,network_mode,traffic_factor,incident,scenario_profile)
        segments=[(gm.edge_points(G,u,v,d),gm.edge_values(G,u,v,d,network_mode,traffic_factor,incident,scenario_profile)[1]) for u,v,k,d in gm.route_edges(G,route)]
        result.append((label,color,totals,route_coords(G,route),segments))
    return result

# V17: self-contained canvas 3D projection, no WebGL, CDN or map token.
def rescue_3d_html(buildings, incident, teams, radius, language):
    import json
    lat, lon = incident
    def xy(p):
        return [(p[0]-lon)*111000*math.cos(math.radians(lat)), (p[1]-lat)*111000]
    data = {"buildings": [{"p":[xy(p) for p in item["polygon"]],"h":item["height"]} for item in buildings[:350]], "teams":[xy([p[1],p[0]]) for p in teams], "radius":radius, "en":language, "hazard":scenario_type, "color":scenario_profile["color"]}
    template = r'''<!doctype html><html><meta charset="utf-8"><style>body{margin:0;background:#0b1926;color:#e8f8f5;font:14px system-ui}#bar{display:flex;flex-wrap:wrap;gap:8px;padding:12px}button{background:#173b49;color:white;border:1px solid #477b81;border-radius:8px;padding:9px;cursor:pointer}canvas{width:100%;height:520px;display:block;touch-action:none}small{display:block;padding:8px;color:#b4cbd1}</style><div id="bar"></div><canvas id="c"></canvas><small id="note"></small><script>
const D=__DATA__, c=document.getElementById('c'),ctx=c.getContext('2d'),bar=document.getElementById('bar');let angle=.6,pitch=.58,zoom=1,mode=0,panX=0,panY=0,drag=null,dirty=true;const labels=D.en?['Manual','Orbit','Risk pulse','Reset','Zoom +','Zoom −','Building detail']:['Manuel','Kamera turu','Risk dalgası','Sıfırla','Yakınlaştır +','Uzaklaştır −','Bina detayı'];labels.forEach((l,i)=>{let b=document.createElement('button');b.textContent=l;b.onclick=()=>{if(i===3){angle=.6;pitch=.58;zoom=1;panX=panY=0;mode=0}else if(i===4)zoom=Math.min(8,zoom*1.3);else if(i===5)zoom=Math.max(.35,zoom/1.3);else if(i===6){zoom=4;mode=0}else mode=i;dirty=true};bar.append(b)});document.getElementById('note').textContent=D.en?'Drag to rotate • wheel to zoom • flat ground • Building source shown above; estimated heights':'Sürükle: döndür • tekerlek: yakınlaştır • düz arazi • Bina kaynağı yukarıda belirtilmiştir; tahmini yükseklikler';
let W,H,scale;function resize(){dirty=true;W=c.clientWidth;H=c.clientHeight;let d=Math.min(devicePixelRatio||1,2);c.width=W*d;c.height=H*d;ctx.setTransform(d,0,0,d,0,0)}new ResizeObserver(resize).observe(c);resize();function proj(p,z=0){let x=p[0]*Math.cos(angle)-p[1]*Math.sin(angle),y=p[0]*Math.sin(angle)+p[1]*Math.cos(angle);return [W/2+panX+x*scale,H/2+panY+y*scale*pitch-z*scale*.85,y]};function poly(p,fill,stroke){if(!p.length)return;ctx.beginPath();p.forEach((v,i)=>i?ctx.lineTo(v[0],v[1]):ctx.moveTo(v[0],v[1]));ctx.closePath();if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.stroke()}}function ring(r,color,fill){let p=Array.from({length:90},(_,i)=>proj([r*Math.cos(i*Math.PI/45),r*Math.sin(i*Math.PI/45)]));poly(p,fill,color)}function frame(t){requestAnimationFrame(frame);if(!dirty&&mode===0)return;dirty=false;if(mode===1&&!drag)angle+=.004;scale=Math.min(W,H)/Math.max(1600,D.radius*2.2)*zoom;ctx.clearRect(0,0,W,H);ctx.fillStyle='#0b1926';ctx.fillRect(0,0,W,H);for(let i=-3000;i<=3000;i+=200){for(let p of [[[-3000,i],[3000,i]],[[i,-3000],[i,3000]]]){ctx.beginPath();let a=proj(p[0]),b=proj(p[1]);ctx.moveTo(a[0],a[1]);ctx.lineTo(b[0],b[1]);ctx.strokeStyle='#203744';ctx.stroke()}}ring(D.radius,D.color,D.color+'22');if(mode===2){let f=(t%4000)/4000;if(D.hazard==='Deprem'){for(let j=0;j<3;j++)ring(D.radius*((f+j/3)%1),D.color,null)}else if(D.hazard==='Sel'){ring(D.radius*f,D.color,D.color+'55')}else if(D.hazard==='Yangın'){ring(D.radius*(.25+.75*f),D.color,D.color+'44')}else if(D.hazard==='Heyelan'){poly([[0,0],[D.radius*f,D.radius*.2],[D.radius*f,-D.radius*.2]].map(p=>proj(p)),D.color+'66',D.color)}else ring(D.radius*f,D.color,null);}let sorted=D.buildings.map(b=>({b,y:proj(b.p[0])[2]})).sort((a,b)=>a.y-b.y);for(let {b} of sorted){let base=b.p.map(p=>proj(p)),top=b.p.map(p=>proj(p,b.h));for(let i=0;i<base.length-1;i++)poly([base[i],base[i+1],top[i+1],top[i]],i%2?'#28616e':'#367b87','#102e3a');poly(top,'#79b4b8','#427a86')}for(let [i,p] of [[-1,[0,0]],...D.teams.entries()]){let q=proj(p,12);ctx.beginPath();ctx.arc(q[0],q[1],7,0,7);ctx.fillStyle=i<0?'#ff6b68':'#5eead4';ctx.fill();ctx.fillStyle='white';ctx.fillText(i<0?(D.en?'Incident':'Afet'):(D.en?'Team ':'Ekip ')+(i+1),q[0]+10,q[1]-8)}}requestAnimationFrame(frame);c.onpointerdown=e=>{dirty=true;drag=[e.clientX,e.clientY];c.setPointerCapture(e.pointerId);mode=0};c.onpointermove=e=>{if(!drag)return;dirty=true;angle+=(e.clientX-drag[0])*.009;pitch=Math.max(.15,Math.min(.95,pitch+(e.clientY-drag[1])*.003));drag=[e.clientX,e.clientY]};c.onpointerup=c.onpointercancel=()=>drag=null;c.addEventListener('wheel',e=>{e.preventDefault();dirty=true;zoom=Math.max(.35,Math.min(8,zoom*Math.exp(-e.deltaY*.001)))},{passive:false});</script></html>'''
    return template.replace('__DATA__',json.dumps(data,allow_nan=False))

if selected_analysis == "3d":
    import streamlit.components.v1 as components
    st.subheader(ui('3D Isparta haritası','3D Isparta map'))
    st.caption(ui('API anahtarı gerektirmez. Gerçek bina izleri isteğe bağlıdır; yükseklikler tahmini olabilir, arazi düzdür.','No API key. Real footprints are optional; heights may be estimated, terrain is flat.'))
    saved = st.session_state.get('rescue_3d_data')
    actual = saved[1] if saved and saved[0] == tuple(incident) else []
    demo = not actual
    if demo:
        st.info(ui('TEMSİLİ 3D MODEL — Binalar örnek geometrilerdir; gerçek Isparta binaları değildir.','DEMO MODEL — Buildings are illustrative, not actual Isparta buildings.'))
    else:
        st.success(ui('OpenStreetMap bina izleri yüklendi.','OpenStreetMap footprints loaded.'))
    buildings = actual or rescue_demo_buildings(*incident)
    components.html(rescue_3d_html(buildings,incident,teams,scenario_profile['radius'],english),height=640,scrolling=False)
    st.caption((ui('Görüntülenen temsili bina sayısı: ','Illustrative buildings displayed: ') if demo else ui('Görüntülenen OpenStreetMap bina sayısı: ','OpenStreetMap buildings displayed: ')) + str(min(len(buildings), 350)))
    if st.button(ui('Gerçek bina verisini getir (350 m)','Fetch real buildings (350 m)'),key='rescue_3d_load'):
        try:
            with st.spinner(ui('OpenStreetMap sorgulanıyor…','Querying OpenStreetMap…')):
                fetched = rescue_buildings(*incident)
            if fetched:
                st.session_state['rescue_3d_data'] = (tuple(incident), fetched)
                st.rerun()
            else:
                st.warning(ui('Bu alanda bina verisi bulunamadı. Mevcut sahne kullanılabilir.','No buildings found. The existing scene remains available.'))
        except Exception:
            st.warning(ui('Bina sunucusu yanıt vermedi. Mevcut sahne kullanılabilir; daha sonra tekrar dene.','Building service unavailable. The existing scene remains available; retry later.'))


if selected_analysis == "compare":
    st.subheader(ui('Üç farklı rota karşılaştırması','Three-way route comparison'))
    st.caption(ui('Aynı ekip, hedef ve açık yol ağı kullanılır. Risk maliyeti = mesafe + α × risk ağırlıklı mesafe. Gerçek güvenlik garantisi değildir.','Same team, destination and open road network. Risk cost = distance + α × risk-weighted distance. Not a safety guarantee.'))
    G=st.session_state.get('active_graph')
    if G is None: st.info(ui('Önce Ekip ve rota analizi sekmesinde rota analizini çalıştır.','Run team route analysis first.'))
    else:
        team_index=st.selectbox(ui('Karşılaştırılacak ekip','Team to compare'),range(len(teams)),format_func=lambda i:tr(TEAM_NAMES[i]),key='rescue_compare_team')
        try:
            comparison=rescue_compare(G,checked_node(st.session_state.get("rescue_original_graph", G),teams[team_index]),checked_node(st.session_state.get("rescue_original_graph", G),incident))
            rows=[]; m=build_map(incident,teams,radius_m=scenario_profile['radius'])
            for label,color,totals,coords,_ in comparison:
                rows.append({ui('Rota','Route'):label,ui('Mesafe (m)','Distance (m)'):round(totals[0]),ui('ETA (dk)','ETA (min)'):round(totals[1]/60,2),ui('Risk ağırlıklı mesafe (m)','Risk-weighted distance (m)'):round(totals[2],1)})
                if len(coords)>1: folium.PolyLine(coords,color=color,weight=5,opacity=.75,tooltip=label).add_to(m)
            st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
            st_folium(m,height=480,use_container_width=True,returned_objects=[],key='rescue_compare_map')
            st.caption(ui('Farklı hedef fonksiyonları aynı rotayı üretebilir.','Different objectives may produce identical routes.'))
        except (nx.NetworkXNoPath,nx.NodeNotFound,ValueError): st.warning(ui('Bu ekip için bağlantı yok.','No connection for this team.'))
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
                    try: label,_,totals,coords,segments=rescue_compare(G,checked_node(st.session_state.get("rescue_original_graph", G),team),checked_node(st.session_state.get("rescue_original_graph", G),incident))[1]
                    except (nx.NetworkXNoPath,nx.NodeNotFound,ValueError): continue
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
st.caption(ui("ISPARTA RESCUE AI · V34 · OpenStreetMap katkıcıları · Eğitim amaçlı simülasyon", "ISPARTA RESCUE AI · V34 · OpenStreetMap contributors · Educational simulation"))


