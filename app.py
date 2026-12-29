import io
import json
import math
import heapq
import numpy as np
import pandas as pd
import streamlit as st

try:
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except Exception:
    HAS_PLOTLY = False

st.set_page_config(
    page_title="ISPARTA RESCUE AI · V35 Geographic Command Center",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- GECE LACİVERTİ + TURKUAZ/MAVİ KONTROL MERKEZİ TEMASI ---
st.markdown(
    """
    <style>
        .stApp {
            background-color: #070d19;
            color: #e6eef8;
        }
        [data-testid="stSidebar"] {
            background-color: #0c1526;
            border-right: 1px solid #1b2d4a;
        }
        .cmd-card {
            background: linear-gradient(145deg, #0e1a2f 0%, #0a1324 100%);
            border: 1px solid #1e3557;
            border-radius: 14px;
            padding: 16px 18px;
            margin-bottom: 12px;
        }
        .cmd-label {
            color: #8fa6c7;
            font-size: 0.82rem;
            letter-spacing: 0.03em;
            margin-bottom: 4px;
        }
        .cmd-value {
            font-size: 1.55rem;
            font-weight: 700;
            color: #38bdf8;
        }
        .risk-crit { color: #f87171; font-weight: 700; }
        .risk-mod  { color: #fb923c; font-weight: 700; }
        .risk-low  { color: #34d399; font-weight: 700; }
        .demo-badge {
            display: inline-block;
            background: rgba(56, 189, 248, 0.14);
            color: #38bdf8;
            border: 1px solid rgba(56, 189, 248, 0.45);
            border-radius: 999px;
            padding: 2px 10px;
            font-size: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.05em;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- 1. ISPARTA MERKEZ COĞRAFİ DÜĞÜM VE KENAR VERİLERİ (MODEL VERİSİ) ---
GEO_NODES = {
    "M1": {"name": "Kuzey İstasyon", "lat": 37.786, "lon": 30.556, "elev_m": 1065, "slope_idx": 0.12, "ground_r": 0.16, "zone": "Kuzey Yerleşim Koridoru"},
    "M2": {"name": "Doğu İstasyon", "lat": 37.772, "lon": 30.582, "elev_m": 1120, "slope_idx": 0.34, "ground_r": 0.24, "zone": "Doğu Yamaç Geçişi"},
    "M3": {"name": "Batı İstasyon", "lat": 37.768, "lon": 30.532, "elev_m": 1045, "slope_idx": 0.09, "ground_r": 0.18, "zone": "Batı Ovası / Ana Yol"},
    "M4": {"name": "Güney İstasyon", "lat": 37.752, "lon": 30.558, "elev_m": 1110, "slope_idx": 0.29, "ground_r": 0.38, "zone": "Güney Etek / Vadi Yakını"},
    "H1": {"name": "Halıkent Kavşağı", "lat": 37.766, "lon": 30.566, "elev_m": 1075, "slope_idx": 0.16, "ground_r": 0.25, "zone": "Kentsel Kavşak"},
    "H2": {"name": "Ayazmana Hattı", "lat": 37.758, "lon": 30.576, "elev_m": 1185, "slope_idx": 0.48, "ground_r": 0.36, "zone": "Yüksek Eğimli Yamaç"},
    "H3": {"name": "Doğancı / Emre", "lat": 37.775, "lon": 30.542, "elev_m": 1055, "slope_idx": 0.11, "ground_r": 0.21, "zone": "Merkez Batı Yerleşim"},
    "H4": {"name": "Kurtuluş / Sermet", "lat": 37.782, "lon": 30.552, "elev_m": 1060, "slope_idx": 0.10, "ground_r": 0.19, "zone": "Kuzey Merkez Arter"},
    "D1": {"name": "Darideresi Boğazı", "lat": 37.744, "lon": 30.562, "elev_m": 1160, "slope_idx": 0.44, "ground_r": 0.52, "zone": "Dere Yatağı / Heyelan-Taşkın"},
    "T1": {"name": "Hedef Müdahale Noktası", "lat": 37.762, "lon": 30.555, "elev_m": 1070, "slope_idx": 0.15, "ground_r": 0.22, "zone": "Hedef Bölge"},
}

# (u, v, mesafe_m, baz_sure_dk, egim_risk_0_1, zemin_risk_0_1, koridor_risk_0_1)
GEO_EDGES = [
    ("M1", "H4", 1450, 3.2, 0.10, 0.16, 0.15),
    ("H4", "H3", 1280, 2.9, 0.12, 0.20, 0.22),
    ("H4", "T1", 2150, 4.8, 0.14, 0.22, 0.25),
    ("M3", "H3", 1120, 2.5, 0.08, 0.18, 0.18),
    ("H3", "T1", 1640, 3.7, 0.15, 0.25, 0.28),
    ("M2", "H1", 1520, 3.4, 0.26, 0.22, 0.20),
    ("M2", "H2", 1390, 3.1, 0.42, 0.30, 0.26),
    ("H1", "T1", 1180, 2.8, 0.18, 0.26, 0.32),
    ("H2", "H1", 1050, 2.6, 0.35, 0.32, 0.35),
    ("H2", "D1", 1780, 4.5, 0.49, 0.48, 0.42),
    ("M4", "D1", 1220, 3.0, 0.38, 0.44, 0.36),
    ("M4", "T1", 1540, 3.6, 0.22, 0.24, 0.24),
    ("D1", "T1", 2240, 5.4, 0.46, 0.54, 0.45),
]


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_edge_risk(slope_r, ground_r, corridor_r, w_s, w_g, w_c, severity, hazard_type="Deprem"):
    tot_w = max(w_s + w_g + w_c, 1e-6)
    hazard_boost = {
        "Deprem": (1.05, 1.15, 1.05),
        "Sel / Taşkın": (0.95, 1.35, 1.00),
        "Heyelan / Eğim": (1.35, 1.20, 0.90),
    }.get(hazard_type, (1.0, 1.0, 1.0))

    raw = (
        w_s * (slope_r * hazard_boost[0])
        + w_g * (ground_r * hazard_boost[1])
        + w_c * (corridor_r * hazard_boost[2])
    ) / tot_w
    return float(min(1.0, max(0.0, raw * severity)))


def edge_cost(d_ij, t_ij, r_ij, d0, t0, alpha, beta, gamma):
    return alpha * (d_ij / max(d0, 1e-6)) + beta * (t_ij / max(t0, 1e-6)) + gamma * r_ij


def build_network(severity, closed_edges, w_s, w_g, w_c, hazard_type="Deprem"):
    closed_edges = closed_edges or set()
    adj = {k: [] for k in GEO_NODES}
    edge_records = []

    for u, v, d_m, t_base, s_r, g_r, c_r in GEO_EDGES:
        if f"{u}->{v}" in closed_edges or f"{v}->{u}" in closed_edges:
            continue
        r_eff = compute_edge_risk(s_r, g_r, c_r, w_s, w_g, w_c, severity, hazard_type)
        t_eff = t_base * (1.0 + 0.55 * (severity - 1.0) + 0.45 * r_eff)
        elev_diff = abs(GEO_NODES[v]["elev_m"] - GEO_NODES[u]["elev_m"])
        adj[u].append((v, d_m, t_eff, r_eff, elev_diff))
        adj[v].append((u, d_m, t_eff, r_eff, elev_diff))
        edge_records.append({
            "Hat": f"{u} ↔ {v}",
            "Mesafe (m)": d_m,
            "Yükselti Farkı (m)": elev_diff,
            "Süre (dk)": round(t_eff, 2),
            "Risk (r_ij)": round(r_eff, 3),
        })

    return adj, pd.DataFrame(edge_records)


def solve_route(adj, start, goal, mode, d0, t0, alpha, beta, gamma):
    # mode: "distance" (en kısa mesafe), "dijkstra_risk", "astar_risk"
    pq = [(0.0, start, [start], 0.0, 0.0, 0.0, 0.0)]
    best_seen = {}
    expanded = 0
    g_lat, g_lon = GEO_NODES[goal]["lat"], GEO_NODES[goal]["lon"]

    while pq:
        _, curr, path, tot_d, tot_t, tot_c, tot_elev = heapq.heappop(pq)
        metric_key = tot_d if mode == "distance" else tot_c
        if curr in best_seen and best_seen[curr] <= metric_key:
            continue
        best_seen[curr] = metric_key
        expanded += 1

        if curr == goal:
            return {
                "found": True,
                "path": path,
                "distance_m": tot_d,
                "eta_min": tot_t,
                "cost": tot_c,
                "elev_gain_m": tot_elev,
                "expanded": expanded,
            }

        for nxt, d_ij, t_ij, r_ij, elev_diff in adj.get(curr, []):
            step_c = edge_cost(d_ij, t_ij, r_ij, d0, t0, alpha, beta, gamma)
            nd = tot_d + d_ij
            nt = tot_t + t_ij
            nc = tot_c + step_c
            ne = tot_elev + elev_diff

            if mode == "distance":
                priority = nd
            elif mode == "dijkstra_risk":
                priority = nc
            else:
                h_d = haversine_m(GEO_NODES[nxt]["lat"], GEO_NODES[nxt]["lon"], g_lat, g_lon)
                h_t = h_d / 500.0
                h_val = edge_cost(h_d, h_t, 0.05, d0, t0, alpha, beta, gamma)
                priority = nc + h_val

            heapq.heappush(pq, (priority, nxt, path + [nxt], nd, nt, nc, ne))

    return {
        "found": False,
        "path": [],
        "distance_m": float("inf"),
        "eta_min": float("inf"),
        "cost": float("inf"),
        "elev_gain_m": 0.0,
        "expanded": expanded,
    }


def run_monte_carlo(n_runs, severity, w_s, w_g, w_c, hazard_type, d0, t0, alpha, beta, gamma, seed=2026):
    rng = np.random.default_rng(seed)
    edge_keys = [f"{u}->{v}" for u, v, _, _, _, _, _ in GEO_EDGES]
    rows = []

    for run_id in range(1, n_runs + 1):
        n_closed = int(rng.choice([0, 1, 2], p=[0.25, 0.50, 0.25]))
        closed = set(rng.choice(edge_keys, size=n_closed, replace=False)) if n_closed > 0 else set()
        sev_sim = severity * float(rng.uniform(0.85, 1.20))

        adj, _ = build_network(sev_sim, closed, w_s, w_g, w_c, hazard_type)
        r_std = solve_route(adj, "M4", "T1", "distance", d0, t0, alpha, beta, gamma)
        r_opt = solve_route(adj, "M4", "T1", "astar_risk", d0, t0, alpha, beta, gamma)

        rows.append({
            "Senaryo": run_id,
            "Kapanan Hat": n_closed,
            "Mesafe Rotası Süre (dk)": round(r_std["eta_min"], 2) if r_std["found"] else np.nan,
            "Riskli A* Süre (dk)": round(r_opt["eta_min"], 2) if r_opt["found"] else np.nan,
            "Yükselti Farkı (m)": round(r_opt["elev_gain_m"], 0) if r_opt["found"] else np.nan,
            "Erişim Başarısı": 1 if r_opt["found"] else 0,
        })

    return pd.DataFrame(rows)


def make_3d_terrain_fig(severity, w_s, w_g, w_c, hazard_type):
    if not HAS_PLOTLY:
        return None
    lons = np.linspace(30.525, 30.590, 32)
    lats = np.linspace(37.740, 37.792, 32)
    LON, LAT = np.meshgrid(lons, lats)

    # Ayazmana (doğu/KD yamaç) ve Darideresi (güney vadi) etkilerini yansıtan sentetik topoğrafya yüzeyi
    elev = (
        1060.0
        + 125.0 * np.exp(-(((LON - 30.577) / 0.014) ** 2 + ((LAT - 37.758) / 0.015) ** 2))
        + 95.0 * np.exp(-(((LON - 30.562) / 0.011) ** 2 + ((LAT - 37.744) / 0.012) ** 2))
        - 20.0 * np.exp(-(((LON - 30.542) / 0.018) ** 2 + ((LAT - 37.772) / 0.018) ** 2))
    )
    risk_surface = np.clip(
        (w_s * 0.45 + w_g * 0.35 + w_c * 0.20) * (elev - 1030.0) / 170.0 * (severity / 1.4),
        0.05,
        1.0,
    )

    fig = go.Figure(
        data=[
            go.Surface(
                x=LON,
                y=LAT,
                z=elev,
                surfacecolor=risk_surface,
                colorscale="Turbo",
                colorbar=dict(title="Model Risk (0-1)"),
            )
        ]
    )
    fig.update_layout(
        title=f"3B Topoğrafi ve Risk Yüzeyi ({hazard_type} · Model)",
        scene=dict(
            xaxis_title="Boylam (°D)",
            yaxis_title="Enlem (°K)",
            zaxis_title="Yükseklik (m)",
            bgcolor="#08101e",
        ),
        paper_bgcolor="#0b1426",
        font=dict(color="#e6eef8"),
        height=430,
        margin=dict(l=0, r=0, t=42, b=0),
    )
    return fig


# --- SABİT SOL NAVİGASYON VE GELİŞMİŞ AYARLAR ---
with st.sidebar:
    st.markdown("### ISPARTA RESCUE AI · V35")
    st.markdown('<span class="demo-badge">MODEL SİMÜLASYONU</span>', unsafe_allow_html=True)
    panel_choice = st.radio(
        "Komuta Paneli",
        [
            "Ana Kontrol Merkezi",
            "Coğrafi Analiz",
            "Akıllı Navigasyon",
            "Afet Simülasyonu",
            "Matematik Laboratuvarı",
            "Bilimsel Deneyler",
            "Rapor Merkezi",
            "Proje Hakkında",
        ],
    )
    st.divider()
    with st.expander("Gelişmiş Model Parametreleri", expanded=False):
        hazard_type = st.selectbox("Senaryo Türü", ["Deprem", "Sel / Taşkın", "Heyelan / Eğim"])
        severity = st.slider("Şiddet Katsayısı", 1.0, 2.5, 1.4, 0.1)
        w_s = st.slider("Eğim Ağırlığı", 0.0, 1.0, 0.35, 0.05)
        w_g = st.slider("Zemin / Vadi Ağırlığı", 0.0, 1.0, 0.35, 0.05)
        w_c = st.slider("Koridor Ağırlığı", 0.0, 1.0, 0.30, 0.05)
        alpha = st.slider("Mesafe Katsayısı (α)", 0.0, 2.0, 0.35, 0.05)
        beta = st.slider("Süre Katsayısı (β)", 0.0, 2.0, 0.40, 0.05)
        gamma = st.slider("Risk Katsayısı (γ)", 0.0, 3.0, 0.55, 0.05)
        d0 = st.number_input("Referans Mesafe d₀ (m)", min_value=100.0, value=1500.0, step=100.0)
        t0 = st.number_input("Referans Süre t₀ (dk)", min_value=0.5, value=4.0, step=0.5)
        all_edge_keys = [f"{u}->{v}" for u, v, _, _, _, _, _ in GEO_EDGES]
        closed_edges = st.multiselect("Kapalı Hatlar", options=all_edge_keys, default=["H2->D1"])

adj_curr, df_edges_curr = build_network(severity, set(closed_edges), w_s, w_g, w_c, hazard_type)
base_std = solve_route(adj_curr, "M4", "T1", "distance", d0, t0, alpha, beta, gamma)
base_opt = solve_route(adj_curr, "M4", "T1", "astar_risk", d0, t0, alpha, beta, gamma)

mean_risk = float(df_edges_curr["Risk (r_ij)"].mean()) if not df_edges_curr.empty else 1.0
if mean_risk >= 0.55:
    risk_label, risk_cls = "Kritik", "risk-crit"
elif mean_risk >= 0.32:
    risk_label, risk_cls = "Orta", "risk-mod"
else:
    risk_label, risk_cls = "Düşük", "risk-low"

reach_pct = (sum(1 for n in ["M1", "M2", "M3", "M4"] if solve_route(adj_curr, n, "T1", "astar_risk", d0, t0, alpha, beta, gamma)["found"]) / 4.0) * 100.0
eta_val = f"{base_opt['eta_min']:.1f} dk" if base_opt["found"] else "Ulaşılamaz"
if base_std["found"] and base_opt["found"] and base_std["eta_min"] > 0:
    improv_pct = ((base_std["eta_min"] - base_opt["eta_min"]) / base_std["eta_min"]) * 100.0
    improv_str = f"%{improv_pct:.1f}"
else:
    improv_str = "0.0%"

# --- ÜST BAŞLIK ---
st.markdown(
    """
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
        <div>
            <h2 style="margin:0;color:#f1f5f9;">ISPARTA RESCUE AI · V35</h2>
            <div style="color:#94a3b8;font-size:0.95rem;">Geographic Intelligence Command Center · Coğrafi Afet ve Erişilebilirlik Sistemi</div>
        </div>
        <span class="demo-badge">MODEL SİMÜLASYONU · 112 İÇİN RESMİ KAYNAK DEĞİLDİR</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- PANELLER ---
if panel_choice == "Ana Kontrol Merkezi":
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(f'<div class="cmd-card"><div class="cmd-label">Risk Seviyesi (Model)</div><div class="cmd-value {risk_cls}">{risk_label}</div></div>', unsafe_allow_html=True)
    c2.markdown(f'<div class="cmd-card"><div class="cmd-label">İstasyon Erişilebilirliği</div><div class="cmd-value">%{reach_pct:.1f}</div></div>', unsafe_allow_html=True)
    c3.markdown(f'<div class="cmd-card"><div class="cmd-label">Müdahale Süresi (M4→T1)</div><div class="cmd-value">{eta_val}</div></div>', unsafe_allow_html=True)
    c4.markdown(f'<div class="cmd-card"><div class="cmd-label">Rota Süre Değişimi</div><div class="cmd-value">{improv_str}</div></div>', unsafe_allow_html=True)

    st.markdown("#### Coğrafi Risk Haritası (Isparta Merkez Model Noktaları)")
    map_df = pd.DataFrame([
        {"lat": v["lat"], "lon": v["lon"], "Nokta": f"{k} - {v['name']}", "Yükseklik_m": v["elev_m"]}
        for k, v in GEO_NODES.items()
    ])
    st.map(map_df, latitude="lat", longitude="lon", size=75)

    left_col, right_col = st.columns(2)
    with left_col:
        st.markdown("#### Algoritma Süre Karşılaştırması (dk)")
        bar_df = pd.DataFrame({
            "Yaklaşım": ["Kısa Mesafe", "Risk Ağırlıklı A*"],
            "Süre (dk)": [
                round(base_std["eta_min"], 2) if base_std["found"] else 0.0,
                round(base_opt["eta_min"], 2) if base_opt["found"] else 0.0,
            ],
        }).set_index("Yaklaşım")
        st.bar_chart(bar_df, height=220)

    with right_col:
        st.markdown("#### Senaryo Durum Özeti")
        st.write(f"- **Senaryo türü:** {hazard_type} (Şiddet: {severity:.1f})")
        st.write(f"- **Kapalı hat sayısı:** {len(closed_edges)}")
        st.write(f"- **Önerilen güzergah:** {' → '.join(base_opt['path']) if base_opt['found'] else 'Rota bulunamadı'}")
        st.caption("Not: Gösterilen değerler tanımlı model parametrelerinden hesaplanır; gerçek saha verisi değildir.")

elif panel_choice == "Coğrafi Analiz":
    st.subheader("Coğrafi Katmanlar ve 3B Arazi Modeli")
    fig_3d = make_3d_terrain_fig(severity, w_s, w_g, w_c, hazard_type)
    if fig_3d is not None:
        st.plotly_chart(fig_3d, use_container_width=True)
    else:
        st.info("3B grafik için plotly paketi gerekir; düğüm ve hat tabloları aşağıdadır.")

    st.dataframe(
        pd.DataFrame([
            {
                "Kod": k,
                "Bölge": v["name"],
                "Yükseklik (m)": v["elev_m"],
                "Eğim İndeksi": v["slope_idx"],
                "Zemin Riski": v["ground_r"],
                "Karakter": v["zone"],
            }
            for k, v in GEO_NODES.items()
        ]),
        use_container_width=True,
    )
    st.dataframe(df_edges_curr, use_container_width=True)

elif panel_choice == "Akıllı Navigasyon":
    st.subheader("Çift Rota Karşılaştırması ve Animasyonlu Sevkiyat")
    c_start, c_goal, c_step = st.columns([2, 2, 2])
    start_node = c_start.selectbox("Çıkış Noktası", list(GEO_NODES.keys()), index=3, format_func=lambda k: f"{k} - {GEO_NODES[k]['name']}")
    goal_node = c_goal.selectbox("Hedef Nokta", list(GEO_NODES.keys()), index=9, format_func=lambda k: f"{k} - {GEO_NODES[k]['name']}")

    r_dist = solve_route(adj_curr, start_node, goal_node, "distance", d0, t0, alpha, beta, gamma)
    r_dijk = solve_route(adj_curr, start_node, goal_node, "dijkstra_risk", d0, t0, alpha, beta, gamma)
    r_astar = solve_route(adj_curr, start_node, goal_node, "astar_risk", d0, t0, alpha, beta, gamma)

    st.dataframe(
        pd.DataFrame([
            {
                "Rota Modeli": "En Kısa Mesafe",
                "Güzergah": " → ".join(r_dist["path"]) if r_dist["found"] else "Yok",
                "Mesafe (m)": round(r_dist["distance_m"], 1) if r_dist["found"] else None,
                "Süre (dk)": round(r_dist["eta_min"], 2) if r_dist["found"] else None,
                "Yükselti Farkı (m)": round(r_dist["elev_gain_m"], 0) if r_dist["found"] else None,
            },
            {
                "Rota Modeli": "Risk Ağırlıklı Dijkstra",
                "Güzergah": " → ".join(r_dijk["path"]) if r_dijk["found"] else "Yok",
                "Mesafe (m)": round(r_dijk["distance_m"], 1) if r_dijk["found"] else None,
                "Süre (dk)": round(r_dijk["eta_min"], 2) if r_dijk["found"] else None,
                "Yükselti Farkı (m)": round(r_dijk["elev_gain_m"], 0) if r_dijk["found"] else None,
            },
            {
                "Rota Modeli": "Risk Ağırlıklı A*",
                "Güzergah": " → ".join(r_astar["path"]) if r_astar["found"] else "Yok",
                "Mesafe (m)": round(r_astar["distance_m"], 1) if r_astar["found"] else None,
                "Süre (dk)": round(r_astar["eta_min"], 2) if r_astar["found"] else None,
                "Yükselti Farkı (m)": round(r_astar["elev_gain_m"], 0) if r_astar["found"] else None,
            },
        ]),
        use_container_width=True,
    )

    if r_astar["found"] and len(r_astar["path"]) > 1:
        step_idx = c_step.slider("Sevk İlerleme Adımı", 1, len(r_astar["path"]), len(r_astar["path"]))
        active_path = r_astar["path"][:step_idx]
        st.write(f"**Aktif Sevkiyat Hattı:** {' → '.join(active_path)}")
        if step_idx == len(r_astar["path"]):
            st.success("Ekip hedef düğüme ulaştı (simülasyon durumu).")
        anim_df = pd.DataFrame([
            {"lat": GEO_NODES[n]["lat"], "lon": GEO_NODES[n]["lon"]}
            for n in active_path
        ])
        st.map(anim_df, latitude="lat", longitude="lon", size=110)

elif panel_choice == "Afet Simülasyonu":
    st.subheader("Afet Senaryosu ve Hat Kapanma Etkisi")
    st.write(f"**Seçili Afet Türü:** {hazard_type} | **Şiddet:** {severity:.1f} | **Kapalı Hatlar:** {', '.join(closed_edges) if closed_edges else 'Yok'}")
    st.dataframe(df_edges_curr, use_container_width=True)

elif panel_choice == "Matematik Laboratuvarı":
    st.subheader("Maliyet Fonksiyonu ve Graf Algoritmaları")
    st.latex(r"M_{ij} = \alpha \frac{d_{ij}}{d_0} + \beta \frac{t_{ij}}{t_0} + \gamma r_{ij}")
    u0, v0, d_val, t_val, sr, gr, cr = GEO_EDGES[0]
    r0 = compute_edge_risk(sr, gr, cr, w_s, w_g, w_c, severity, hazard_type)
    t0_eff = t_val * (1.0 + 0.55 * (severity - 1.0) + 0.45 * r0)
    m_sample = edge_cost(d_val, t0_eff, r0, d0, t0, alpha, beta, gamma)
    st.code(
        f"Örnek Kenar ({u0} -> {v0}):\n"
        f"alpha*(d/d0) = {alpha*(d_val/d0):.4f}\n"
        f"beta*(t/t0)  = {beta*(t0_eff/t0):.4f}\n"
        f"gamma*r_ij   = {gamma*r0:.4f}\n"
        f"M_ij         = {m_sample:.4f}",
        language="text",
    )

elif panel_choice == "Bilimsel Deneyler":
    st.subheader("Çoklu Senaryo Deneyleri (100 / 500 / 1000) ve Duyarlılık Analizi")
    n_runs = st.selectbox("Senaryo Sayısı", [100, 500, 1000], index=0)
    if st.button("Simülasyonu Çalıştır"):
        st.session_state["mc_df"] = run_monte_carlo(n_runs, severity, w_s, w_g, w_c, hazard_type, d0, t0, alpha, beta, gamma)

    if "mc_df" in st.session_state:
        mc = st.session_state["mc_df"]
        m1, m2, m3 = st.columns(3)
        m1.metric("Başarı Oranı", f"%{mc['Erişim Başarısı'].mean()*100:.1f}")
        m2.metric("Ort. Mesafe Rotası Süresi", f"{mc['Mesafe Rotası Süre (dk)'].mean():.2f} dk")
        m3.metric("Ort. Riskli A* Süresi", f"{mc['Riskli A* Süre (dk)'].mean():.2f} dk")
        st.line_chart(mc[["Mesafe Rotası Süre (dk)", "Riskli A* Süre (dk)"]].dropna())
        st.dataframe(mc.head(30), use_container_width=True)

    st.markdown("#### γ (Risk Katsayısı) Duyarlılık Tablosu")
    sens_rows = []
    for g_item in np.linspace(0.0, 2.0, 9):
        out_r = solve_route(adj_curr, "M4", "T1", "astar_risk", d0, t0, alpha, beta, float(g_item))
        sens_rows.append({
            "Gamma (γ)": round(float(g_item), 2),
            "Maliyet": round(out_r["cost"], 3) if out_r["found"] else None,
            "Süre (dk)": round(out_r["eta_min"], 2) if out_r["found"] else None,
            "Rota": " → ".join(out_r["path"]) if out_r["found"] else "Yok",
        })
    st.session_state["sens_df"] = pd.DataFrame(sens_rows)
    st.dataframe(st.session_state["sens_df"], use_container_width=True)

elif panel_choice == "Rapor Merkezi":
    st.subheader("CSV ve JSON Deney Çıktıları")
    if "sens_df" not in st.session_state:
        st.info("Önce 'Bilimsel Deneyler' veya 'Ana Kontrol Merkezi' üzerinden duyarlılık tablosunu oluşturabilirsiniz.")
    else:
        sdf = st.session_state["sens_df"]
        st.download_button("Duyarlılık Tablosu (CSV)", sdf.to_csv(index=False), "duyarlilik_v35.csv", "text/csv")

    summary_payload = {
        "edition": "V35 Geographic Intelligence Command Center",
        "data_mode": "synthetic_simulation_model",
        "hazard_type": hazard_type,
        "severity": severity,
        "recommended_route_m4_t1": base_opt["path"] if base_opt["found"] else [],
        "recommended_eta_min": round(base_opt["eta_min"], 2) if base_opt["found"] else None,
    }
    st.download_button(
        "Senaryo Özeti (JSON)",
        json.dumps(summary_payload, ensure_ascii=False, indent=2),
        "ozet_v35.json",
        "application/json",
    )

elif panel_choice == "Proje Hakkında":
    st.subheader("Amaç, Özgün Değer ve Metodolojik Notlar")
    st.write(
        "- **Amaç:** Isparta merkez için eğim, vadi/zemin hassasiyeti ve yol koridoru katmanlarını birleştiren "
        "risk ağırlıklı rota ve erişilebilirlik modelini incelemek."
    )
    st.write(
        "- **Özgün Değer:** Kısa mesafe yaklaşımı ile topoğrafi ve risk duyarlı A* / Dijkstra rotalarını "
        "çoklu senaryo ve duyarlılık analizleriyle karşılaştırmak."
    )
    st.write(
        "- **Veri Notu:** Bu sürüm tanımlı model düğümleri, kenarları ve simülasyon katsayılarıyla çalışır; "
        "canlı AFAD veya OpenStreetMap ağ servislerine bağlı değildir."
    )
