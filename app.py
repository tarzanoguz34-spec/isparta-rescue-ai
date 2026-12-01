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
    initial_sidebar_state="expanded",
)
# ISPARTA RESCUE AI — Arka plan tasarımı
with open(".devcontainer/isparta_arka_plan.png.png", "rb") as image_file:
    background_image = base64.b64encode(
        image_file.read()
    ).decode()

st.markdown(
    f"""
    <style>
    .stApp {{
        background-image:
            linear-gradient(
                rgba(3, 10, 28, 0.35),
                rgba(3, 10, 28, 0.50)
            ),
            url("data:image/png;base64,{background_image}");
        background-size: cover;
        background-position: center;
        background-attachment: fixed;
    }}

    [data-testid="stHeader"] {{
        background: rgba(0, 0, 0, 0);
    }}

    .block-container {{
        padding-top: 2rem;
    }}
    </style>
    """,
    unsafe_allow_html=True
)
st.markdown("""
<style>
.brand-header {
    text-align: center;
    padding: 25px 15px 20px 15px;
    background: rgba(5, 15, 38, 0.72);
    border: 1px solid rgba(255,255,255,0.22);
    border-radius: 18px;
    margin-bottom: 22px;
    backdrop-filter: blur(8px);
}
.sponsor {
    color: #fbbf24;
    font-size: 15px;
    font-weight: 800;
    letter-spacing: 3px;
}
.brand-title {
    color: white;
    font-size: 38px;
    font-weight: 900;
    margin: 12px 0 5px 0;
    text-shadow: 0 3px 15px #000;
}
.brand-subtitle {
    color: #dbeafe;
    font-size: 16px;
}
</style>

<div class="brand-header">
    <div class="sponsor">IŞIKKENT AİHL SPONSORLUĞUNDA</div>
    <div class="brand-title">🚑 ISPARTA RESCUE AI</div>
    <div class="brand-subtitle">
        Daha Güvenli Bir Isparta İçin...
    </div>
</div>
""", unsafe_allow_html=True)

st.caption("Eğitim amaçlı afet müdahale simülasyonu")
st.markdown("""
<style>
div[data-testid="stTabs"] {
    background: rgba(5, 15, 38, 0.82);
    padding: 22px;
    border-radius: 18px;
    border: 1px solid rgba(255,255,255,0.20);
    box-shadow: 0 8px 30px rgba(0,0,0,0.35);
}

div[data-testid="stTextInput"] label {
    color: white !important;
    font-weight: 600;
}

div[data-testid="stButton"] button {
    background: linear-gradient(90deg, #b91c1c, #1d4ed8);
    color: white;
    border: none;
    border-radius: 10px;
    font-weight: bold;
    width: 100%;
    min-height: 45px;
}

div[data-testid="stButton"] button:hover {
    border: 1px solid white;
    color: white;
}
</style>
""", unsafe_allow_html=True)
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
        raise FileNotFoundError(str(graph_path))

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
        tooltip=label,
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
        name="Mahalle isimleri",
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
        tiles=None,
        control_scale=True,
        prefer_canvas=True,
        min_zoom=10,
        max_zoom=18
    )

    m.get_root().header.add_child(Element("""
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
    """))

    folium.GeoJson(
        local_operation_roads(),
        name="Yerel Isparta yol ağı",
        style_function=lambda f: {
            "color": "#8495AC" if f["properties"]["major"] else "#40536D",
            "weight": 2.5 if f["properties"]["major"] else 1.0,
            "opacity": 0.85
        },
        interactive=False
    ).add_to(m)

    colors = [
        "#3B82F6",
        "#22C55E",
        "#A855F7",
        "#F43F5E"
    ]

    folium.Marker(
        incident,
        tooltip="Afet noktası",
        popup="Varsayımsal afet konumu",
        icon=folium.Icon(
            color="red",
            icon="warning-sign"
        )
    ).add_to(m)

    if show_teams:
        for i, point in enumerate(teams):
            folium.Marker(
                point,
                tooltip=TEAM_NAMES[i],
                popup=f"{TEAM_NAMES[i]} — Kurtarma birimi",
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
            tooltip=item["label"]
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

    m.get_root().html.add_child(Element("""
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
        ISPARTA RESCUE AI | Yerel yol ağı |
        <a href="https://www.openstreetmap.org/copyright"
           style="color:#93C5FD">
           OpenStreetMap contributors
        </a>
    </div>
    """))

    add_neighborhood_labels(m)
    return m


st.markdown(
    """
    <div style="padding: 0.4rem 0 0.8rem 0">
      <div style="font-size:0.82rem;letter-spacing:0.18em;color:#60a5fa;font-weight:700">
        ISPARTA · AFET VE KURTARMA SİMÜLASYONU
      </div>
      <h1 style="margin:0.15rem 0 0 0">🚑 ISPARTA RESCUE AI</h1>
      <p style="color:#94a3b8;margin-top:0.3rem">
        Harita tabanlı ekip erişimi, rota optimizasyonu ve senaryo analizi
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.warning(
    "Bu uygulama eğitim ve proje gösterimi için hazırlanmış bir simülasyondur. "
    "Veriler, yol durumu ve sonuçlar gerçek zamanlı doğrulanmadığından gerçek acil müdahalede kullanılmamalıdır."
)

with st.sidebar:
    st.header("⚙️ Simülasyon ayarları")
    radius = st.slider("Ekiplerin merkezden varsayımsal uzaklığı (km)", 0.5, 4.0, 1.8, 0.1)
    network_dist = st.select_slider("Yol ağı indirme alanı", options=[3000, 4000, 5000, 6000, 7000], value=5000,
                                    format_func=lambda x: f"{x/1000:.0f} km")
    network_mode = st.radio("Ulaşım ağı", ["Araç", "Yaya"], horizontal=True)
    st.caption("Haritaya tıklayarak afet noktasını değiştirebilirsin.")
    if st.button("Varsayılan afet noktasına dön", use_container_width=True):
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


st.subheader("Afet senaryosu")
scenario_title = st.text_input("Senaryo adı", value="Isparta afet senaryosu")
scenario_type = st.selectbox("Afet türü", ["Deprem", "Yangın", "Sel", "Heyelan", "Diğer"])
selected_incident = {"title": scenario_title, "incident_type": scenario_type}

scenario_severity = st.slider(
    "Simülasyon afet şiddeti",
    min_value=1,
    max_value=5,
    value=3
)

severity_names = {
    1: "Düşük",
    2: "Hafif",
    3: "Orta",
    4: "Yüksek",
    5: "Çok yüksek"
}

st.caption(
    "Şiddet seviyesi: "
    + severity_names[scenario_severity]
)

auto_closures = st.checkbox(
    "Otomatik yol kapanma simülasyonu",
    value=False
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
    "Eğitim amaçlı afet simülasyonu. "
    "Gerçek zamanlı tehlike verisi değildir."
)

sc1, sc2, sc3 = st.columns(3)

sc1.metric(
    "Simülasyon etki alanı",
    f"{scenario_profile['radius']} m"
)

sc2.metric(
    "Azami risk puanı",
    f"{scenario_profile['risk']:.2f}"
)

sc3.metric(
    "Azami ek gecikme",
    f"%{scenario_profile['delay'] * 100:.0f}"
)


# First map is interactive and does not require downloading road data.
left, right = st.columns([1.55, 1])
with left:
    st.subheader("🗺️ Isparta operasyon haritası")
    st.caption("Harita üzerinde bir noktaya tıklayarak varsayımsal afet konumunu seç.")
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
        returned_objects=["last_clicked"],
        key=f"operation_map_{st.session_state['map_focus_version']}"
    )
    if map_state and map_state.get("last_clicked"):
        clicked = map_state["last_clicked"]
        new_point = (float(clicked["lat"]), float(clicked["lng"]))
        if haversine_m(new_point, incident) > 15:
            st.session_state["incident"] = new_point
            incident = new_point
            st.rerun()

with right:
    st.subheader("📍 Senaryo özeti")
    st.metric("Kurtarma ekibi", "4", help="Dört ekip konumu simülasyon için varsayılmıştır.")
    st.metric("Afet noktası", f"{incident[0]:.5f}, {incident[1]:.5f}")
    neighborhood_name, neighborhood_distance = nearest_neighborhood(incident)

    st.metric("En yakın mahalle", neighborhood_name)

    st.caption(
        "Mahalle merkezine kuş uçuşu uzaklık: "
        + neighborhood_distance_text(incident)
    )

    st.caption(
        "Yaklaşık konum bilgisi; resmi mahalle sınırı değildir."
    )

    st.metric("Ekiplerin merkezden uzaklığı", f"{radius:.1f} km")
    st.markdown("**Ekip konumları**")
    for name, point in zip(TEAM_NAMES, teams):
        st.write(f"• **{name}:** {point[0]:.4f}, {point[1]:.4f}")

st.divider()
tab_route, tab_closure, tab_risk, tab_coverage, tab_alternative = st.tabs(
    [
        "🧭 Ekip ve rota analizi",
        "🚧 Yol kapanması",
        "⚠️ Risk analizi",
        "🧩 Ekip bölgeleri",
        "🚑 Alternatif ulaşım"
    ]
)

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


with tab_route:
    st.subheader("En yakın ekibin yol ağına göre belirlenmesi")
    st.write("Hesaplama, seçilen ulaşım ağı üzerinde OpenStreetMap yol verisiyle yapılır.")

    traffic = st.selectbox(
        "Simülasyon trafik yoğunluğu",
        ["Akıcı", "Normal", "Yoğun", "Çok yoğun"],
        index=1,
        key="eta_traffic"
    )

    traffic_factor = {
        "Akıcı": 1.0,
        "Normal": 1.25,
        "Yoğun": 1.60,
        "Çok yoğun": 2.20
    }[traffic]

    if network_mode == "Yaya":
        st.caption("Trafik katsayısı yaya ulaşımına uygulanmaz.")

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

    if st.session_state.get("eta_signature") != eta_signature:
        for key in [
            "route_rows",
            "route_layers",
            "closure_result",
            "risk_result",
            "active_graph",
            "simulated_closed_roads",
            "active_mode"
        ]:
            st.session_state.pop(key, None)

    if st.button("Rota analizini çalıştır", type="primary", key="route_run"):
        try:
            with st.spinner("Isparta yol ağı indiriliyor... Lütfen bekleyin. İlk indirme internet bağlantısına göre zaman alabilir."):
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

                st.session_state["route_rows"] = rows
                st.session_state["route_layers"] = route_layers
                st.session_state["active_graph"] = G
                st.session_state["active_mode"] = network_mode
                st.session_state["eta_signature"] = eta_signature

        except Exception as exc:
            st.error(f"Yol ağı alınamadı veya rota hesaplanamadı: {exc}")
            st.info("İnternet bağlantısını kontrol edip yeniden deneyebilirsin. OpenStreetMap hizmeti geçici olarak yanıt vermiyor olabilir.")

    # ROTA SONUÇLARI
    if "route_rows" in st.session_state and st.session_state.get("active_mode") == network_mode:
        closed_roads = st.session_state.get(
            "simulated_closed_roads", []
        )

        st.metric(
            "Simülasyonda kapatılan yol bağlantısı (yönlü)",
            len(closed_roads)
        )

        if closed_roads:
            st.warning(
                "Rotalar simüle edilen yol kapanmaları "
                "dikkate alınarak hesaplandı."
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
                    name="Kapalı yol bağlantıları",
                    style_function=lambda f: {
                        "color": "#FB7185",
                        "weight": 2.2,
                        "opacity": 0.85,
                        "dashArray": "5 4"
                    },
                    interactive=False
                ).add_to(closure_preview)

            with st.expander(
                "Simüle edilen kapalı yollar haritası"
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
            display_df,
            use_container_width=True,
            hide_index=True
        )

        eta_valid = df.dropna(subset=["ETA (dk)"])

        reachable = len(eta_valid)
        total_teams = len(teams)
        unreachable = total_teams - reachable

        accessibility = (
            reachable / total_teams
            if total_teams else 0.0
        )

        st.subheader("Ekip Ulaşılabilirlik Analizi")

        u1, u2, u3, u4 = st.columns(4)

        u1.metric("Toplam ekip", total_teams)
        u2.metric("Ulaşabilen", reachable)
        u3.metric("Ulaşamayan", unreachable)
        u4.metric(
            "Ulaşılabilirlik",
            f"%{accessibility * 100:.0f}"
        )

        st.progress(accessibility)

        if reachable == 0:
            st.error(
                "KRİTİK ULAŞIM KESİNTİSİ: "
                "Hiçbir ekip mevcut simülasyon "
                "koşullarında afet noktasına ulaşamıyor."
            )

        elif unreachable > 0:
            st.warning(
                "KISMİ ULAŞIM KESİNTİSİ: "
                f"{unreachable} ekip için rota bulunamadı."
            )

        else:
            st.success(
                "Tüm ekipler simülasyon koşullarında "
                "afet noktasına ulaşabiliyor."
            )


        if not eta_valid.empty:
            fastest = eta_valid.iloc[0]

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "Önerilen ekip",
                fastest["Ekip"]
            )

            c2.metric(
                "Tahmini ulaşım süresi",
                f"{fastest['ETA (dk)']:.2f} dk"
            )

            c3.metric(
                "Trafik durumu",
                traffic if network_mode == "Araç" else "Yaya"
            )

            st.success(
                f"Simülasyonda en hızlı tahmini ulaşım: "
                f"{fastest['Ekip']} | "
                f"{fastest['ETA (dk)']:.2f} dakika"
            )

        st.info(
            "ETA, hesaplanan en kısa rotanın yol türleri ve "
            "varsayımsal hızları üzerinden tahmin edilir. "
            "Canlı trafik veya gerçek müdahale süresi değildir."
        )

        valid = df.dropna(subset=["Mesafe (m)"])

        if not valid.empty:
            best = valid.sort_values("Mesafe (m)").iloc[0]

            st.success(
                f"Bu simülasyonda en kısa yol ağı mesafesi: "
                f"**{best['Ekip']} — {best['Mesafe (m)']:.1f} m**"
            )

            route_map = build_map(
                incident, teams, st.session_state.get("route_layers", [])
            )

            st_folium(
                route_map,
                height=480,
                use_container_width=True,
                key="route_map"
            )

        st.caption(
            "Mesafeler yol ağı uzunluğudur; trafik, ekip kapasitesi "
            "ve gerçek saha koşulları hesaba katılmaz."
        )

       # PROFESYONEL PDF RAPORU
    st.subheader("📄 Profesyonel Simülasyon Raporu")

    if st.button("PDF Raporunu Hazırla", key="create_pdf"):

        if "route_rows" not in st.session_state:
            st.warning("Önce rota analizini çalıştırmalısın.")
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
                "ISPARTA RESCUE AI",
                title_style
            ))

            subtitle_style = styles["Heading2"]
            subtitle_style.textColor = red

            elements.append(Paragraph(
                "AFET SİMÜLASYONU RAPORU",
                subtitle_style
            ))

            elements.append(Spacer(1, 8))

            # SENARYO BİLGİLERİ
            elements.append(Paragraph(
                "<b>AFET SENARYOSU BİLGİLERİ</b>",
                styles["Heading2"]
            ))

            info_data = [
                ["Senaryo adı", Paragraph(incident_title, styles["Normal"])],
                ["Afet türü", Paragraph(incident_type, styles["Normal"])],
                ["Enlem", f"{incident[0]:.6f}"],
                ["Boylam", f"{incident[1]:.6f}"],
                ["En yakın mahalle", nearest_neighborhood(incident)[0]],
                ["Merkeze uzaklık", neighborhood_distance_text(incident)],
                ["Konum doğruluğu", "Yaklaşık - kuş uçuşu"],

                ["Rapor tarihi", datetime.now().strftime("%d.%m.%Y %H:%M")]
            ]

            info_table = Table(
                info_data,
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
                "<b>EN YAKIN EKİP ANALİZİ</b>",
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
                [[Paragraph(summary_text, styles["Normal"])]],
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
                "<b>KURTARMA EKİPLERİ ULAŞIM TABLOSU</b>",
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
                table_data,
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
                    "<b>TAHMİNİ MÜDAHALE SÜRESİ ANALİZİ</b>",
                    styles["Heading2"]
                ))

                elements.append(Paragraph(
                    f"En düşük tahmini süreye sahip ekip: {escape(str(fastest_pdf['Ekip']))}<br/>"
                    f"Tahmini ulaşım: {fastest_pdf['ETA (dk)']:.2f} dakika<br/>"
                    f"Ulaşım türü: {network_mode}<br/>"
                    f"Trafik: {traffic if network_mode == 'Araç' else 'Uygulanmaz'}<br/>"
                    "Süreler varsayımsal hızlara dayanır. "
                    "Gerçek müdahale süreleri değildir.",
                    styles["Normal"]
                ))

                elements.append(Spacer(1, 8))


            # GELISMIS PDF ANALIZI
            from reportlab.platypus import PageBreak

            elements.append(PageBreak())

            elements.append(Paragraph(
                "ISPARTA RESCUE AI",
                title_style
            ))

            elements.append(Paragraph(
                "AFET ETKİSİ VE ULAŞILABİLİRLİK",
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
                disaster_data,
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
                f"<b>Durum değerlendirmesi:</b> {status_pdf}",
                styles["Normal"]
            ))

            elements.append(Spacer(1, 10))

            elements.append(Paragraph(
                "ALTERNATİF ULAŞIM ANALİZİ",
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
                    alt_table_data,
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
                        "<b>En düşük tahmini ulaşım süresi:</b> "
                        f"{escape(str(fastest_alt_pdf['Ekip']))} | "
                        f"{escape(str(fastest_alt_pdf['Ulaşım']))} | "
                        f"{fastest_alt_pdf['ETA (dk)']:.2f} dakika",
                        styles["Normal"]
                    ))
                else:
                    elements.append(Paragraph(
                        "KRİTİK ERİŞİM KESİNTİSİ: "
                        "Araç ve yaya ağlarında bağlantı bulunamadı.",
                        styles["Normal"]
                    ))

            else:
                elements.append(Paragraph(
                    "Mevcut senaryo için alternatif ulaşım "
                    "analizi henüz çalıştırılmamıştır.",
                    styles["Normal"]
                ))

            elements.append(Spacer(1, 10))

            elements.append(Paragraph(
                "<b>Hesaplama yöntemi:</b> Yerel OpenStreetMap "
                "yol ağı, varsayımsal afet risk modeli, "
                "simüle edilen yol kapanmaları ve tahmini "
                "ulaşım hızları kullanılmıştır. Ağ dışındaki "
                "erişim mesafeleri hesaplamaya dahil değildir. "
                "Risk puanları gerçek tehlike olasılığı değildir.",
                styles["Normal"]
            ))

            elements.append(Spacer(1, 10))

            # EĞİTİM UYARISI
            warning_style = styles["Normal"]
            warning_style.textColor = red

            elements.append(Paragraph(
                "<b>ÖNEMLİ UYARI</b><br/>"
                "Bu rapor yalnızca eğitim ve araştırma amaçlı "
                "bir simülasyon çıktısıdır. Gerçek afet, acil durum "
                "ve kurtarma operasyonlarında kullanılamaz. "
                "Mesafeler gerçek zamanlı trafik ve saha koşullarını "
                "yansıtmaz.",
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
                    40, 27, "ISPARTA RESCUE AI | Eğitim Projesi"
                )
                canvas.drawRightString(
                    A4[0] - 40, 27, f"Sayfa {doc.page}"
                )
                canvas.restoreState()

            doc.title = "ISPARTA RESCUE AI - Afet Simülasyonu Raporu"
            doc.author = "ISPARTA RESCUE AI"
            doc.subject = "Afet ve Kurtarma Operasyonları Simülasyonu"
            doc.creator = "ISPARTA RESCUE AI Raporlama Sistemi"
            doc.keywords = ["Isparta", "Rescue AI", "Afet", "ETA", "Simülasyon"]

            doc.build(
                elements,
                onFirstPage=add_page_number,
                onLaterPages=add_page_number
            )

            st.success("Profesyonel PDF raporu hazırlandı!")

            st.download_button(
                "⬇️ Profesyonel PDF Raporunu İndir",
                data=buffer.getvalue(),
                file_name="isparta_rescue_ai_profesyonel_rapor.pdf",
                mime="application/pdf"
            )

with tab_closure:
    st.subheader("Tek bir yol kesiminin kapanması senaryosu")
    st.write("Önce rota analizini çalıştır. Ardından seçilen ekibin rotasındaki bir yol kesimi geçici olarak kapatılarak alternatif aranır.")
    if "route_layers" not in st.session_state or not st.session_state.get("route_layers"):
        st.info("Önce “Ekip ve rota analizi” sekmesinde rota hesapla.")
    else:
        route_layers = st.session_state["route_layers"]
        chosen_label = st.selectbox("Kapatma senaryosu için ekip", [x["label"] for x in route_layers])
        chosen = next(x for x in route_layers if x["label"] == chosen_label)
        route = chosen["route"]
        if len(route) >= 3:
            edge_index = st.slider("Kapatılacak yol kesimi (rota üzerindeki sıra)", 1, len(route)-2, max(1, len(route)//2))
            if st.button("Yol kapanmasını simüle et", key="closure_run"):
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
                st.warning(result["error"])
            else:
                delta = result["alternative"] - result["normal"]
                c1, c2, c3 = st.columns(3)
                c1.metric("Normal rota", f"{result['normal']:.0f} m")
                c2.metric("Alternatif rota", f"{result['alternative']:.0f} m")
                c3.metric("Mesafe farkı", f"{delta:+.0f} m", f"{(delta/result['normal']*100):+.1f}%")
                closure_map = build_map(incident, teams, [
                    {"graph": result["graph"], "route": result["route"], "color": "orange",
                     "label": "Alternatif rota"}
                ])
                st_folium(closure_map, height=440, use_container_width=True, key="closure_map")
        else:
            st.caption("Henüz kapanma sonucu yok.")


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



with tab_risk:
    st.subheader("Afet Risk ve Tehlike Analizi")

    st.caption(
        "ISPARTA RESCUE AI | Simülasyon risk haritası"
    )

    st.info(
        "Risk puanları afet merkezine olan uzaklık ve "
        "varsayımsal senaryo parametrelerinden hesaplanır. "
        "Gerçek afet tehlikesi veya güvenli yol garantisi değildir."
    )

    active_graph = st.session_state.get("active_graph")

    if active_graph is None:
        st.info("Önce rota analizini çalıştır.")

    else:
        closed_roads = st.session_state.get(
            "simulated_closed_roads", []
        )

        st.markdown("""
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
        """, unsafe_allow_html=True)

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
                name="Simülasyon risk katmanı",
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
            "Renkli yollar simülasyon etki alanındadır. "
            "Gri yollar modelin etki alanı dışındadır."
        )

        st.divider()

        st.subheader("Risk ağırlıklı alternatif rota")

        route_layers = st.session_state.get(
            "route_layers", []
        )

        if not route_layers:
            st.error(
                "Mevcut simülasyon koşullarında "
                "hiçbir ekip afet noktasına ulaşamıyor."
            )

        else:
            chosen_label = st.selectbox(
                "Risk analizi yapılacak ekip",
                [x["label"] for x in route_layers],
                key="risk_team"
            )

            chosen = next(
                x for x in route_layers
                if x["label"] == chosen_label
            )

            if st.button(
                "Risk ağırlıklı rotayı hesapla",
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
                    st.error("Risk ağırlıklı rota bulunamadı.")

            result = st.session_state.get("risk_result")

            if result and result.get("team") == chosen_label:
                a, b = st.columns(2)

                a.metric(
                    "Normal rota uzunluğu",
                    f"{result['normal_m']:.0f} m"
                )

                b.metric(
                    "Risk ağırlıklı rota uzunluğu",
                    f"{result['risk_m']:.0f} m"
                )

                c, d = st.columns(2)

                c.metric(
                    "Normal rota ortalama risk puanı",
                    f"{result['normal_risk']:.3f}"
                )

                d.metric(
                    "Alternatif rota ortalama risk puanı",
                    f"{result['route_risk']:.3f}"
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

                st.subheader("Rota Optimizasyon Performansı")

                p1, p2, p3 = st.columns(3)

                p1.metric(
                    "Risk azalması",
                    f"%{risk_reduction:.2f}"
                    if risk_reduction is not None else "—"
                )

                p2.metric(
                    "Mesafe farkı",
                    f"{extra_m:+.0f} m"
                )

                p3.metric(
                    "Mesafe değişimi",
                    f"%{extra_pct:+.2f}"
                )

                if alternative_risk < normal_risk:
                    st.success(
                        "Risk ağırlıklı rota, simülasyon "
                        "modelinde daha düşük ortalama "
                        "risk puanı sağlamaktadır."
                    )
                else:
                    st.info(
                        "Bu senaryoda daha düşük ortalama "
                        "risk puanına sahip rota bulunamadı."
                    )

                st.markdown("""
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
                """, unsafe_allow_html=True)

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
                    "Risk puanları varsayımsal simülasyon "
                    "değerleridir. Gerçek güvenli geçiş "
                    "veya müdahale garantisi değildir."
                )



with tab_coverage:
    st.subheader("Ekip Koordinasyon ve Kapsama Merkezi")
    st.caption("ISPARTA RESCUE AI | Mekânsal görev bölgesi analizi")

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
            tiles=None,
            control_scale=True,
            prefer_canvas=True
        )

        m.get_root().header.add_child(Element("""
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
        """))

        @st.cache_data(show_spinner=False)
        def local_coverage_roads(lat, lon, extent):
            graph = load_graph("drive", 10000)
            lon_scale = 111.0 * math.cos(math.radians(lat))

            boundary = box(
                lon - extent / lon_scale,
                lat - extent / 111.0,
                lon + extent / lon_scale,
                lat + extent / 111.0
            )

            features = []
            seen = set()

            for u, v, data in graph.edges(data=True):
                geom = data.get("geometry")

                if geom is None:
                    geom = LineString([
                        (graph.nodes[u]["x"], graph.nodes[u]["y"]),
                        (graph.nodes[v]["x"], graph.nodes[v]["y"])
                    ])

                if not geom.intersects(boundary):
                    continue

                geom = geom.intersection(boundary)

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
                    "properties": {
                        "major": major
                    }
                })

            return {
                "type": "FeatureCollection",
                "features": features
            }

        roads = local_coverage_roads(lat0, lon0, pad)

        folium.GeoJson(
            roads,
            name="Yerel Isparta yol ağı",
            style_function=lambda f: {
                "color": "#8495AC" if f["properties"]["major"] else "#40536D",
                "weight": 2.5 if f["properties"]["major"] else 1.1,
                "opacity": 0.85
            }
        ).add_to(m)

        m.get_root().html.add_child(Element("""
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
            Yerel yol ağı |
            <a href="https://www.openstreetmap.org/copyright"
               style="color:#93C5FD">
               OpenStreetMap contributors
            </a>
        </div>
        """))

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
                tooltip=f"{TEAM_NAMES[i]} | {area:.2f} km²",
                popup=folium.Popup(
                    f"<b>{TEAM_NAMES[i]}</b><br>"
                    f"Geometrik kapsama: {area:.2f} km²",
                    max_width=250
                )
            ).add_to(m)

            folium.Marker(
                teams[i],
                tooltip=TEAM_NAMES[i],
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
                    f"<b>{TEAM_NAMES[i]}</b><br>"
                    f"Varsayımsal ekip konumu<br>"
                    f"Bölge alanı: {area:.2f} km²",
                    max_width=250
                )
            ).add_to(m)

        folium.Marker(
            incident,
            tooltip="Afet noktası",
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
        cols[0].metric("Kurtarma ekibi", len(teams))
        cols[1].metric("Toplam analiz alanı", f"{sum(areas):.1f} km²")
        cols[2].metric("Görev bölgesi", len(areas))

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
                st.markdown(f"""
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
                """, unsafe_allow_html=True)

        st.info(
            "Görev bölgeleri Voronoi yöntemiyle hesaplanan "
            "varsayımsal geometrik alanlardır. Gerçek operasyon "
            "sınırlarını veya müdahale sürelerini göstermez."
        )

    except Exception as exc:
        st.error(f"Bölgeleme çizilemedi: {exc}")


st.divider()
st.caption("ISPARTA RESCUE AI · İlk Streamlit prototipi · Açık harita verisi: OpenStreetMap · Simülasyon amaçlıdır.")


with tab_alternative:
    st.subheader("Alternatif Ulaşım ve Erişim Merkezi")

    st.caption(
        "ISPARTA RESCUE AI | Çok modlu ulaşım simülasyonu"
    )

    st.info(
        "Araç ve yaya yol ağları aynı afet senaryosu "
        "altında ayrı ayrı değerlendirilir."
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
        "Alternatif ulaşımı analiz et",
        type="primary",
        key="alternative_run"
    ):
        st.session_state.pop(
            "alternative_result", None
        )

        try:
            with st.spinner(
                "Araç ve yaya yol ağları analiz ediliyor..."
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
                f"Alternatif ulaşım analizi başarısız: {exc}"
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
            st.markdown("### 🚑 Araç ulaşımı")

            st.metric(
                "Ulaşabilen ekip",
                f"{len(drive_df)}/{total}"
            )

            st.progress(
                len(drive_df) / total if total else 0.0
            )

            st.metric(
                "Kapalı yol bağlantısı (yönlü)",
                alternative["closure_counts"]["Araç"]
            )

            if not drive_df.empty:
                st.metric(
                    "En düşük ETA",
                    f"{drive_df['ETA (dk)'].min():.2f} dk"
                )
            else:
                st.error("Araç bağlantısı bulunamadı.")

        with b:
            st.markdown("### 🚶 Yaya ulaşımı")

            st.metric(
                "Ulaşabilen ekip",
                f"{len(walk_df)}/{total}"
            )

            st.progress(
                len(walk_df) / total if total else 0.0
            )

            st.metric(
                "Kapalı yol bağlantısı (yönlü)",
                alternative["closure_counts"]["Yaya"]
            )

            if not walk_df.empty:
                st.metric(
                    "En düşük ETA",
                    f"{walk_df['ETA (dk)'].min():.2f} dk"
                )
            else:
                st.error("Yaya bağlantısı bulunamadı.")

        st.divider()

        st.subheader("Karşılaştırmalı ulaşım sonuçları")

        alt_display = alt_df.sort_values(
            "ETA (dk)",
            na_position="last"
        ).copy()

        for column in ["Mesafe (m)", "ETA (dk)"]:
            alt_display[column] = alt_display[column].map(
                lambda value: "—" if pd.isna(value) else f"{value:g}"
            )

        st.dataframe(
            alt_display,
            use_container_width=True,
            hide_index=True
        )

        valid_alt = alt_df.dropna(
            subset=["ETA (dk)"]
        )

        if valid_alt.empty:
            st.error(
                "KRİTİK ERİŞİM KESİNTİSİ: "
                "Simülasyonda araç veya yaya "
                "bağlantısı bulunamadı."
            )

        else:
            best_alt = valid_alt.sort_values(
                "ETA (dk)"
            ).iloc[0]

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "En hızlı ekip",
                best_alt["Ekip"]
            )

            c2.metric(
                "Ulaşım yöntemi",
                best_alt["Ulaşım"]
            )

            c3.metric(
                "Tahmini süre",
                f"{best_alt['ETA (dk)']:.2f} dk"
            )

            if drive_df.empty and not walk_df.empty:
                st.warning(
                    "Araç bağlantısı bulunamadı. "
                    "Yaya ağında simüle edilmiş "
                    "alternatif bağlantılar mevcut."
                )

            st.subheader("Alternatif güzergâh haritası")

            selected_mode = st.radio(
                "Haritada gösterilecek ulaşım türü",
                ["Araç", "Yaya"],
                horizontal=True,
                key="alternative_map_mode"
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
            "ETA değerleri en kısa ağ rotaları üzerinden "
            "hesaplanan varsayımsal sürelerdir. "
            "Araç ve yaya ağlarının geometrileri farklı olabilir. "
            "Yaya bağlantısı gerçek güvenli geçiş garantisi değildir. "
            "Ağ dışındaki erişim mesafeleri ETA hesabına dahil değildir. "
            "Bu sistem gerçek acil müdahale yönlendirmesi için kullanılmaz."
        )
