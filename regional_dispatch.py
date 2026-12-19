"""Balanced hypothetical response zones. Not official station locations or service boundaries."""
from __future__ import annotations
from shapely.geometry import LineString, Point
import os
import osmnx as ox
import networkx as nx
from threading import Lock

# Three user-suggested hubs are fixed. With the application's approximate district
# centre coordinates, Uluborlu and the assignment below minimize summed straight-
# line centre distance among balanced 3-district groups. This is not a road-ETA optimum.
REGIONS = {
    "Uluborlu": ("Uluborlu", "Keçiborlu", "Senirkent"),
    "Eğirdir": ("Eğirdir", "Atabey", "Gönen"),
    "Yalvaç": ("Yalvaç", "Gelendost", "Şarkikaraağaç"),
    "Sütçüler": ("Sütçüler", "Aksu", "Yenişarbademli"),
}
REGION_COLORS = {
    "Uluborlu": "#38bdf8", "Eğirdir": "#34d399",
    "Yalvaç": "#fbbf24", "Sütçüler": "#c084fc",
}
HUB_FOR = {district: hub for hub, districts in REGIONS.items() for district in districts}
REGIONAL_TEAMS = {hub: tuple(f"{hub} Bölge Ekibi {i}" for i in (1, 2)) for hub in REGIONS}


def validate_plan(district_names):
    districts = set(district_names) - {"Merkez"}
    if set(HUB_FOR) != districts or len(REGIONS) != 4:
        raise ValueError("Regional plan must cover all 12 outlying districts exactly once.")
    if sum(map(len, REGIONS.values())) != len(HUB_FOR):
        raise ValueError("Duplicate district in regional plan.")
    if any(len(group) != 3 or hub not in group for hub, group in REGIONS.items()):
        raise ValueError("Each hub must cover exactly three districts, including itself.")
    if any(len(teams) != 2 for teams in REGIONAL_TEAMS.values()):
        raise ValueError("Each hub must have exactly two hypothetical teams.")


def load_local_region(paths):
    """Combine only existing road snapshots by their actual OSM node IDs.

    No bridge, straight-line link or synthetic edge is inserted. Disconnected
    snapshots remain disconnected. Reject coordinate-conflicting node IDs.
    """
    from pathlib import Path
    graph = None
    filenames = []
    for path in paths:
        path = Path(path)
        if not path.is_file():
            continue
        try:
            part = ox.load_graphml(filepath=path)
            if not part.is_directed() or not part.number_of_edges():
                continue
            if graph is not None:
                if any(abs(float(graph.nodes[n]["x"])-float(part.nodes[n]["x"])) > .0001 or
                       abs(float(graph.nodes[n]["y"])-float(part.nodes[n]["y"])) > .0001
                       for n in set(graph).intersection(part)):
                    continue
                graph=nx.compose(graph,part)
            else:
                graph=part
            filenames.append(path.name)
        except (OSError,ValueError,TypeError,nx.NetworkXException):
            continue
    if graph is not None:
        graph.graph["rescue_data_source"] = "Local OSM GraphML: "+", ".join(filenames)
    return graph


def corridor_polygon(origin, target, width_km):
    """Bounded search corridor, not a route or administrative boundary."""
    if width_km not in (10, 18):
        raise ValueError("Only the 10 km or 18 km corridor is supported.")
    start = (origin[1], origin[0])
    end = (target[1], target[0])
    geometry = Point(start) if start == end else LineString([start, end])
    projected, crs = ox.projection.project_geometry(geometry, crs="EPSG:4326")
    area = projected.buffer(width_km * 1000)
    # Prevent accidental extremely large network downloads.
    if area.area > 3_500_000_000:
        raise ValueError("Requested corridor exceeds the 3,500 km² model search limit.")
    polygon, _ = ox.projection.project_geometry(area, crs=crs, to_latlong=True)
    return polygon


def download_corridor(origin, target, width_km):
    """Only genuine directed OSM road data; no estimated or synthetic substitutes."""
    polygon = corridor_polygon(origin, target, width_km)
    lock = ox.settings.__dict__.setdefault("_rescue_download_lock", Lock())
    endpoint = os.environ.get("RESCUE_OVERPASS_URL", "https://overpass.private.coffee/api").rstrip("/")
    with lock:
        previous = (ox.settings.overpass_url, ox.settings.requests_timeout, ox.settings.http_user_agent)
        try:
            ox.settings.overpass_url = endpoint
            ox.settings.requests_timeout = 60
            ox.settings.http_user_agent = "Isparta Rescue AI educational research (https://isparta-rescue-ai.streamlit.app/)"
            ox.settings.use_cache = True
            graph = ox.graph_from_polygon(polygon, network_type="drive", simplify=True, retain_all=True)
        finally:
            ox.settings.overpass_url, ox.settings.requests_timeout, ox.settings.http_user_agent = previous
    if not graph.is_directed() or not graph.number_of_edges():
        raise ValueError("No directed road data in selected search corridor.")
    graph.graph["rescue_data_source"] = f"OpenStreetMap / Overpass ({endpoint})"
    return graph


def route_geometry(graph, route):
    """Geometry of the same shortest parallel edge used in the app cost model."""
    points = []
    for u, v in zip(route[:-1], route[1:]):
        start = (float(graph.nodes[u]["y"]), float(graph.nodes[u]["x"]))
        end = (float(graph.nodes[v]["y"]), float(graph.nodes[v]["x"]))
        edge = min(graph.get_edge_data(u, v).values(), key=lambda d: float(d.get("length", 0)))
        geom = edge.get("geometry")
        p = [(float(y), float(x)) for x, y in geom.coords] if getattr(geom, "geom_type", None) == "LineString" else [start,end]
        if sum((a-b)**2 for a,b in zip(p[0],start)) > sum((a-b)**2 for a,b in zip(p[-1],start)):
            p.reverse()
        points.extend([start] + p + [end])
    if not points and route:
        node = graph.nodes[route[0]]
        points = [(float(node["y"]), float(node["x"]))]
    return points


def make_report(result, districts, incident, scenario_type, severity, traffic, closures):
    """Export a regional scenario with its computed source and route geometry."""
    from io import BytesIO
    from xml.sax.saxutils import escape
    from matplotlib import font_manager
    from matplotlib import pyplot as plt
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
    pdfmetrics.registerFont(TTFont("RegionalSans", font_manager.findfont("DejaVu Sans")))
    pdfmetrics.registerFont(TTFont("RegionalBold", font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans", weight="bold"))))
    styles = getSampleStyleSheet()
    styles["Normal"].fontName = "RegionalSans"
    styles["Title"].fontName = "RegionalBold"
    styles["Heading2"].fontName = "RegionalBold"
    story = [Paragraph("ISPARTA RESCUE AI · V32", styles["Title"]),
             Paragraph("Bölgesel müdahale simülasyonu", styles["Heading2"])]
    def paragraph(text): story.extend([Paragraph(escape(str(text)), styles["Normal"]), Spacer(1, 6)])
    paragraph("Eğitim amaçlı varsayımsal plan. Gerçek ekip, istasyon, resmî hizmet bölgesi veya güvenli geçiş garantisi değildir.")
    table = Table([["Bölge merkezi","Sorumlu ilçeler","Ekip"]]+[[hub, ", ".join(group), "2"] for hub, group in REGIONS.items()], colWidths=[100, 295, 45])
    table.setStyle(TableStyle([("FONTNAME",(0,0),(-1,-1),"RegionalSans"),("BACKGROUND",(0,0),(-1,0),colors.HexColor("#dbeafe")),("GRID",(0,0),(-1,-1),0.4,colors.grey),("VALIGN",(0,0),(-1,-1),"MIDDLE")]))
    story.extend([table, Spacer(1, 12)])
    paragraph(f"Senaryo: {scenario_type}; şiddet: {severity}; trafik: {traffic}; model kapanmaları: {'açık' if closures else 'kapalı'}.")
    paragraph(f"Sorumlu merkez: {result['hub']}; olay ilçesi: {result['district']}; olay koordinatı: {incident[0]:.6f}, {incident[1]:.6f}.")
    paragraph(f"Seçilen ekip sayısı: {result['count']}/2. Ekipler aynı varsayımsal yol düğümünden, aynı taşıt modeliyle hareket eder.")
    paragraph(f"Veri kaynağı: {result['source']}. Temel ağ: {result['nodes']} düğüm, {result['edges']} yönlü kenar. Model kapanması: {result['closed']} yönlü kenar.")
    paragraph(f"Merkez koordinatından seçilen gerçek yol düğümüne mesafe: {result['hub_snap']:.1f} m. Olay noktası için 300 m erişim sınırı korunur.")
    if result["route"]:
        paragraph(f"Graf rotası: {result['km']:.2f} km; model ETA: {result['eta']:.2f} dk (her seçilen ekip için aynı).")
        coords = result["coords"]
        fig, ax = plt.subplots(figsize=(7, 4))
        try:
            ax.plot([p[1] for p in coords], [p[0] for p in coords], color="#0369a1", linewidth=2)
            ax.scatter([coords[0][1],coords[-1][1]],[coords[0][0],coords[-1][0]],c=["#0891b2","#dc2626"],s=45)
            ax.set_xlabel("Boylam"); ax.set_ylabel("Enlem"); ax.set_title("OSM yol ağı güzergâhı")
            ax.grid(alpha=.25); fig.tight_layout()
            buf = BytesIO(); fig.savefig(buf,format="png",dpi=150); buf.seek(0)
            story.append(Image(buf,width=440,height=250))
        finally:
            plt.close(fig)
        paragraph("Kaynak: OpenStreetMap katkıcıları · https://www.openstreetmap.org/copyright")
    else:
        paragraph("Seçili model ağında sevk rotası bulunmadı. İnternet/veri kapsamı veya yönlü bağlantı/kapanma durumu ayrıca incelenmelidir.")
    paragraph("Dağılım, yaklaşık ilçe merkezleri arasındaki kuş uçuşu uzaklıklar üzerinde dengeli üçerli gruplama önerisidir; yol sürelerinin optimum olduğu iddia edilmez.")
    output = BytesIO()
    SimpleDocTemplate(output,pagesize=A4,rightMargin=45,leftMargin=45,topMargin=35,bottomMargin=35).build(story)
    return output.getvalue()
