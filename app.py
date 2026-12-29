import io
import math
import heapq
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="ISPARTA COĞRAFİ AFET & ERİŞİLEBİLİRLİK SİSTEMİ",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- 1. ISPARTA MERKEZ COĞRAFİ DÜĞÜM VE KENAR VERİLERİ (MODEL) ---
# Her düğüm için yaklaşık konum (enlem/boylam), yükseklik (m) ve yerleşim/topoğrafya notu
GEO_NODES = {
    "M1": {"name": "Kuzey Müdahale İstasyonu", "lat": 37.786, "lon": 30.556, "elev_m": 1065, "zone": "Kuzey Ovası / Yerleşim Kenarı"},
    "M2": {"name": "Doğu Müdahale İstasyonu", "lat": 37.772, "lon": 30.582, "elev_m": 1120, "zone": "Doğu Yamaç Geçişi"},
    "M3": {"name": "Batı Müdahale İstasyonu", "lat": 37.768, "lon": 30.532, "elev_m": 1045, "zone": "Batı Düzlük / Ulaşım Aksı"},
    "M4": {"name": "Güney Müdahale İstasyonu", "lat": 37.752, "lon": 30.558, "elev_m": 1110, "zone": "Güney Etek / Vadeye Yakın"},
    "H1": {"name": "Halıkent Kavşağı", "lat": 37.766, "lon": 30.566, "elev_m": 1075, "zone": "Yoğun Kentsel Kavşak"},
    "H2": {"name": "Ayazmana Yamaç Bağlantısı", "lat": 37.758, "lon": 30.576, "elev_m": 1185, "zone": "Eğimli Yamaç / Orman Eteği"},
    "H3": {"name": "Doğancı / Emre Hattı", "lat": 37.775, "lon": 30.542, "elev_m": 1055, "zone": "Kuzeybatı Yerleşim Koridoru"},
    "H4": {"name": "Kurtuluş / Sermet Aksı", "lat": 37.782, "lon": 30.552, "elev_m": 1060, "zone": "Merkez Kuzey Ana Arter"},
    "D1": {"name": "Darideresi Güney Boğazı", "lat": 37.744, "lon": 30.562, "elev_m": 1160, "zone": "Dere Yatağı / Heyelan-Taşkın Hassas"},
    "T1": {"name": "Hedef Tahliye / Müdahale Noktası", "lat": 37.762, "lon": 30.555, "elev_m": 1070, "zone": "Kentsel Müdahale Hedefi"},
}

# (u, v, mesafe_m, baz_sure_dk, egim_orani_0_1, zemin_tasin_risk_0_1, yol_genislik_hassasiyeti_0_1)
GEO_EDGES = [
    ("M1", "H4", 1450, 3.2, 0.04, 0.14, 0.15),
    ("H4", "H3", 1280, 2.9, 0.05, 0.20, 0.22),
    ("H4", "T1", 2150, 4.8, 0.05, 0.22, 0.25),
    ("M3", "H3", 1120, 2.5, 0.03, 0.16, 0.18),
    ("H3", "T1", 1640, 3.7, 0.06, 0.25, 0.28),
    ("M2", "H1", 1520, 3.4, 0.12, 0.18, 0.20),
    ("M2", "H2", 1390, 3.1, 0.19, 0.24, 0.26),
    ("H1", "T1", 1180, 2.8, 0.08, 0.26, 0.32),
    ("H2", "H1", 1050, 2.6, 0.16, 0.30, 0.35),
    ("H2", "D1", 1780, 4.5, 0.24, 0.44, 0.42),
    ("M4", "D1", 1220, 3.0, 0.18, 0.38, 0.36),
    ("M4", "T1", 1540, 3.6, 0.11, 0.20, 0.24),
    ("D1", "T1", 2240, 5.4, 0.22, 0.46, 0.45),
]


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_geo_risk(slope_r, ground_r, corridor_r, w_slope, w_ground, w_corridor, severity_factor):
    total_w = max(w_slope + w_ground + w_corridor, 1e-6)
    base_risk = (w_slope * slope_r + w_ground * ground_r + w_corridor * corridor_r) / total_w
    return min(1.0, base_risk * severity_factor)


def edge_cost(d_ij, t_ij, r_ij, d0, t0, alpha, beta, gamma):
    return alpha * (d_ij / max(d0, 1e-6)) + beta * (t_ij / max(t0, 1e-6)) + gamma * r_ij


def build_geo_graph(
    severity_factor=1.0,
    closed_edges=None,
    w_slope=0.35,
    w_ground=0.35,
    w_corridor=0.30,
):
    closed_edges = closed_edges or set()
    adj = {k: [] for k in GEO_NODES}
    table_rows = []

    for u, v, d_m, t_min, slope_r, ground_r, corr_r in GEO_EDGES:
        key = f"{u}->{v}"
        rev_key = f"{v}->{u}"
        if key in closed_edges or rev_key in closed_edges:
            continue

        r_eff = compute_geo_risk(slope_r, ground_r, corr_r, w_slope, w_ground, w_corridor, severity_factor)
        # Eğim ve coğrafi risk arttıkça ulaşım süresi artar
        t_eff = t_min * (1.0 + 0.55 * (severity_factor - 1.0) + 0.45 * r_eff)
        elev_diff = abs(GEO_NODES[v]["elev_m"] - GEO_NODES[u]["elev_m"])

        adj[u].append((v, d_m, t_eff, r_eff, elev_diff))
        adj[v].append((u, d_m, t_eff, r_eff, elev_diff))

        table_rows.append({
            "Hat": f"{u} ↔ {v}",
            "Mesafe (m)": d_m,
            "Yükselti Farkı (m)": elev_diff,
            "Tahmini Süre (dk)": round(t_eff, 2),
            "Coğrafi Risk (0-1)": round(r_eff, 3),
        })

    return adj, pd.DataFrame(table_rows)


def find_route(adj, start, goal, mode, d0, t0, alpha, beta, gamma):
    pq = [(0.0, start, [start], 0.0, 0.0, 0.0, 0.0)]
    visited = {}
    expanded = 0
    goal_lat, goal_lon = GEO_NODES[goal]["lat"], GEO_NODES[goal]["lon"]

    while pq:
        f_score, curr, path, tot_d, tot_t, tot_cost, tot_elev = heapq.heappop(pq)
        if curr in visited and visited[curr] <= tot_cost:
            continue
        visited[curr] = tot_cost
        expanded += 1

        if curr == goal:
            return {
                "found": True,
                "path": path,
                "distance_m": tot_d,
                "eta_min": tot_t,
                "cost": tot_cost,
                "elev_gain_m": tot_elev,
                "expanded": expanded,
            }

        for nxt, d_ij, t_ij, r_ij, elev_diff in adj.get(curr, []):
            if mode == "distance":
                step_w = d_ij
            else:
                step_w = edge_cost(d_ij, t_ij, r_ij, d0, t0, alpha, beta, gamma)

            new_d = tot_d + d_ij
            new_t = tot_t + t_ij
            new_cost = tot_cost + step_w
            new_elev = tot_elev + elev_diff

            h = 0.0
            if mode == "astar":
                h_dist = haversine_m(GEO_NODES[nxt]["lat"], GEO_NODES[nxt]["lon"], goal_lat, goal_lon)
                h_time = h_dist / 500.0
                h = edge_cost(h_dist, h_time, 0.05, d0, t0, alpha, beta, gamma)

            heapq.heappush(pq, (new_cost + h, nxt, path + [nxt], new_d, new_t, new_cost, new_elev))

    return {
        "found": False,
        "path": [],
        "distance_m": float("inf"),
        "eta_min": float("inf"),
        "cost": float("inf"),
        "elev_gain_m": 0.0,
        "expanded": expanded,
    }


def run_geo_simulations(n_sims, severity, alpha, beta, gamma, d0, t0, w_slope, w_ground, w_corridor, seed=42):
    rng = np.random.default_rng(seed)
    edge_keys = [f"{u}->{v}" for u, v, _, _, _, _, _ in GEO_EDGES]
    rows = []

    for i in range(1, n_sims + 1):
        n_closed = int(rng.choice([0, 1, 2], p=[0.25, 0.5, 0.25]))
        closed = set(rng.choice(edge_keys, size=n_closed, replace=False)) if n_closed > 0 else set()
        sev_sim = severity * float(rng.uniform(0.85, 1.20))

        adj, _ = build_geo_graph(
            severity_factor=sev_sim,
            closed_edges=closed,
            w_slope=w_slope,
            w_ground=w_ground,
            w_corridor=w_corridor,
        )
        std_r = find_route(adj, "M4", "T1", "distance", d0, t0, alpha, beta, gamma)
        geo_r = find_route(adj, "M4", "T1", "astar", d0, t0, alpha, beta, gamma)

        rows.append({
            "Senaryo": i,
            "Kapanan Hat": n_closed,
            "Kısa Mesafe Süresi (dk)": round(std_r["eta_min"], 2) if std_r["found"] else np.nan,
            "Coğrafi Riskli Rota Süresi (dk)": round(geo_r["eta_min"], 2) if geo_r["found"] else np.nan,
            "Kümülatif Yükselti Değişimi (m)": round(geo_r["elev_gain_m"], 0) if geo_r["found"] else np.nan,
            "Erişim Durumu": 1 if geo_r["found"] else 0,
        })

    return pd.DataFrame(rows)


# --- YAN PANEL: COĞRAFİ KATMAN VE MODEL AYARLARI ---
st.sidebar.title("🧭 Coğrafi Risk & Model Ayarları")
severity = st.sidebar.slider("Afet / Meteorolojik Şiddet Katsayısı", 1.0, 2.5, 1.4, 0.1)

st.sidebar.markdown("**Mekânsal Risk Katman Ağırlıkları**")
w_slope = st.sidebar.slider("Topoğrafya / Eğim Hassasiyeti", 0.0, 1.0, 0.35, 0.05)
w_ground = st.sidebar.slider("Zemin / Vadide Taşkın-Heyelan Riski", 0.0, 1.0, 0.35, 0.05)
w_corridor = st.sidebar.slider("Yerleşim & Yol Koridoru Hassasiyeti", 0.0, 1.0, 0.30, 0.05)

st.sidebar.markdown("**Rota Maliyet Katsayıları**")
alpha = st.sidebar.slider("Mesafe Ağırlığı (α)", 0.0, 2.0, 0.35, 0.05)
beta = st.sidebar.slider("Süre Ağırlığı (β)", 0.0, 2.0, 0.40, 0.05)
gamma = st.sidebar.slider("Coğrafi Risk Ağırlığı (γ)", 0.0, 3.0, 0.55, 0.05)
d0 = st.sidebar.number_input("Referans Mesafe d₀ (m)", min_value=100.0, value=1500.0, step=100.0)
t0 = st.sidebar.number_input("Referans Süre t₀ (dk)", min_value=0.5, value=4.0, step=0.5)

all_edges = [f"{u}->{v}" for u, v, _, _, _, _, _ in GEO_EDGES]
closed_edges = st.sidebar.multiselect("Kapanan Coğrafi Hatlar", options=all_edges, default=["H2->D1"])

st.title("🗺️ ISPARTA COĞRAFİ AFET ERİŞİLEBİLİRLİK ANALİZİ")
st.caption("Coğrafya Perspektifi · Tatbikat ve Mekânsal Simülasyon Modeli (Gerçek acil durumda 112 ve resmi kurum talimatları esas alınır.)")

adj_now, df_edges_now = build_geo_graph(
    severity_factor=severity,
    closed_edges=set(closed_edges),
    w_slope=w_slope,
    w_ground=w_ground,
    w_corridor=w_corridor,
)

tab1, tab2, tab3, tab4 = st.tabs([
    "🏔️ Mekânsal Katmanlar & Formül",
    "🧭 Rota & Topoğrafya Analizi",
    "🧪 Çoklu Senaryo Deneyi (100+)",
    "📑 Duyarlılık & CSV Rapor",
])

with tab1:
    st.subheader("Coğrafi Risk ve Erişilebilirlik Maliyet Modeli")
    st.latex(r"M_{ij} = \alpha \frac{d_{ij}}{d_0} + \beta \frac{t_{ij}}{t_0} + \gamma r_{ij}")
    st.markdown(
        "Bu modelde kenar riski ($r_{ij}$); **eğim/topoğrafya**, **vadi-zemin hassasiyeti** ve **kentsel yol koridoru** "
        "katmanlarının ağırlıklı birleşimi ve afet şiddeti katsayısı ile üretilir."
    )
    node_df = pd.DataFrame([
        {
            "Kod": k,
            "Bölge / Nokta": v["name"],
            "Yükseklik (m)": v["elev_m"],
            "Coğrafi Karakter": v["zone"],
            "Enlem": v["lat"],
            "Boylam": v["lon"],
        }
        for k, v in GEO_NODES.items()
    ])
    st.dataframe(node_df, use_container_width=True)
    st.dataframe(df_edges_now, use_container_width=True)

with tab2:
    st.subheader("En Kısa Mesafe vs. Coğrafi Risk Ağırlıklı Rota")
    c1, c2 = st.columns(2)
    start_k = c1.selectbox("Başlangıç Noktası", list(GEO_NODES.keys()), index=3, format_func=lambda k: f"{k} - {GEO_NODES[k]['name']}")
    goal_k = c2.selectbox("Hedef Nokta", list(GEO_NODES.keys()), index=9, format_func=lambda k: f"{k} - {GEO_NODES[k]['name']}")

    r_dist = find_route(adj_now, start_k, goal_k, "distance", d0, t0, alpha, beta, gamma)
    r_geo = find_route(adj_now, start_k, goal_k, "astar", d0, t0, alpha, beta, gamma)

    m1, m2, m3 = st.columns(3)
    m1.metric("Coğrafi Riskli Süre", f"{r_geo['eta_min']:.2f} dk" if r_geo["found"] else "Ulaşılamaz")
    m2.metric("Kümülatif Yükselti Farkı", f"{r_geo['elev_gain_m']:.0f} m" if r_geo["found"] else "-")
    m3.metric("Genişletilen Düğüm", f"{r_geo['expanded']}")

    comp = pd.DataFrame([
        {
            "Yaklaşım": "Yalnızca Mesafe Odaklı",
            "Güzergah": " → ".join(r_dist["path"]) if r_dist["found"] else "Yok",
            "Mesafe (m)": round(r_dist["distance_m"], 1) if r_dist["found"] else None,
            "Süre (dk)": round(r_dist["eta_min"], 2) if r_dist["found"] else None,
            "Yükselti Farkı (m)": round(r_dist["elev_gain_m"], 0) if r_dist["found"] else None,
        },
        {
            "Yaklaşım": "Coğrafi Risk + A* Modeli",
            "Güzergah": " → ".join(r_geo["path"]) if r_geo["found"] else "Yok",
            "Mesafe (m)": round(r_geo["distance_m"], 1) if r_geo["found"] else None,
            "Süre (dk)": round(r_geo["eta_min"], 2) if r_geo["found"] else None,
            "Yükselti Farkı (m)": round(r_geo["elev_gain_m"], 0) if r_geo["found"] else None,
        },
    ])
    st.dataframe(comp, use_container_width=True)
    st.map(pd.DataFrame([{"lat": v["lat"], "lon": v["lon"], "ad": v["name"]} for v in GEO_NODES.values()]), latitude="lat", longitude="lon", size=80)

with tab3:
    st.subheader("Çoklu Coğrafi Senaryo Simülasyonu")
    n_s = st.slider("Senaryo Sayısı", 50, 300, 100, 25)
    if st.button("Senaryoları Çalıştır"):
        st.session_state["geo_sim"] = run_geo_simulations(
            n_s, severity, alpha, beta, gamma, d0, t0, w_slope, w_ground, w_corridor
        )

    if "geo_sim" in st.session_state:
        sdf = st.session_state["geo_sim"]
        k1, k2, k3 = st.columns(3)
        k1.metric("Erişim Başarı Oranı", f"%{sdf['Erişim Durumu'].mean()*100:.1f}")
        k2.metric("Ort. Mesafe Odaklı Süre", f"{sdf['Kısa Mesafe Süresi (dk)'].mean():.2f} dk")
        k3.metric("Ort. Coğrafi Riskli Süre", f"{sdf['Coğrafi Riskli Rota Süresi (dk)'].mean():.2f} dk")
        st.line_chart(sdf[["Kısa Mesafe Süresi (dk)", "Coğrafi Riskli Rota Süresi (dk)"]])
        st.dataframe(sdf.head(25), use_container_width=True)

with tab4:
    st.subheader("γ (Coğrafi Risk Ağırlığı) Duyarlılık Tablosu")
    sens = []
    for g_val in np.linspace(0.0, 2.0, 9):
        out = find_route(adj_now, "M4", "T1", "astar", d0, t0, alpha, beta, float(g_val))
        sens.append({
            "Gamma (γ)": round(float(g_val), 2),
            "Maliyet": round(out["cost"], 3) if out["found"] else None,
            "Süre (dk)": round(out["eta_min"], 2) if out["found"] else None,
            "Güzergah": " → ".join(out["path"]) if out["found"] else "Yok",
        })
    sens_df = pd.DataFrame(sens)
    st.dataframe(sens_df, use_container_width=True)

    buf = io.StringIO()
    sens_df.to_csv(buf, index=False)
    st.download_button("📥 Duyarlılık CSV İndir", buf.getvalue(), "isparta_cografi_duyarlilik.csv", "text/csv")
