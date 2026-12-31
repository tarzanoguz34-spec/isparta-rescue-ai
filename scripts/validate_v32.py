"""V32 balanced regional allocation plus real OSM inter-district routing."""
import sys
import time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from streamlit.testing.v1 import AppTest
import networkx as nx
import regional_dispatch as regional

districts={"Merkez","Aksu","Atabey","Eğirdir","Gelendost","Gönen","Keçiborlu","Senirkent","Sütçüler","Şarkikaraağaç","Uluborlu","Yalvaç","Yenişarbademli"}
regional.validate_plan(districts)
assert len(regional.HUB_FOR)==12 and sum(len(t) for t in regional.REGIONAL_TEAMS.values())==8
assert regional.HUB_FOR["Senirkent"]=="Uluborlu"
assert regional.HUB_FOR["Yenişarbademli"]=="Sütçüler"
print("PASS: four disjoint balanced response zones, twelve districts and eight teams")

# Real repository road files. Verify every output edge originates in a snapshot
# (no fabricated bridge). The resulting cross-district path is not a mock route.
a=regional.ox.load_graphml(ROOT/"data/uluborlu_drive.graphml")
b=regional.ox.load_graphml(ROOT/"data/senirkent_drive.graphml")
merged=regional.load_local_region([ROOT/"data/uluborlu_drive.graphml",ROOT/"data/senirkent_drive.graphml"])
assert set(a).intersection(b)
assert all(a.has_edge(u,v,k) or b.has_edge(u,v,k) for u,v,k in merged.edges(keys=True))
assert merged.is_directed()
print("PASS: local regional graph uses only existing OSM edges")

# Quantify the coverage of all eight cross-district links from the genuine local
# snapshots. Missing connections are not invented; the app requests an OSM corridor.
import ast, math
tree=ast.parse((ROOT/"legacy_v34.py").read_text(encoding="utf-8"))
coords=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
            and any(isinstance(t,ast.Name) and t.id=="DISTRICTS" for t in n.targets))
local_count=0; needs_corridor=[]
for hub, group in regional.REGIONS.items():
    graph=regional.load_local_region([ROOT/"data"/(coords[d][0]+"_drive.graphml") for d in group])
    assert graph is not None and graph.is_directed()
    origin=coords[hub][1:]
    start=regional.ox.distance.nearest_nodes(graph,X=origin[1],Y=origin[0])
    for d in group:
        if d==hub: continue
        target=coords[d][1:]
        end=regional.ox.distance.nearest_nodes(graph,X=target[1],Y=target[0])
        if nx.has_path(graph,start,end):
            local_count+=1
            assert nx.shortest_path_length(graph,start,end,weight="length")>0
        else:
            needs_corridor.append((hub,d))
assert local_count>=5
print(f"PASS: {local_count}/8 inter-district pairs covered by cached road topology; live corridor required for {needs_corridor}")

app=AppTest.from_file(str(ROOT/"legacy_v34.py"),default_timeout=90).run()
assert not app.exception, app.exception
app.selectbox(key="province_district").set_value("Senirkent").run()
assert not app.exception,app.exception
assert app.radio(key="v32_regional_mode").value=="regional"
app.checkbox(key="i18n_widget_836").uncheck().run()
app.button(key="v32_center").click().run()
assert not app.exception,app.exception
app.button(key="v32_calculate").click().run()
assert not app.exception,app.exception
result=app.session_state["v32_regional_result"]
assert result["hub"]=="Uluborlu" and result["district"]=="Senirkent" and result["count"]==1
assert result["clock"] is None
assert result["source"].startswith("Local OSM GraphML"),result["source"]
assert result["route"] and result["km"]>0 and result["eta"]>0
assert result["hub_snap"]<=1000
assert all(result["graph"].has_edge(u,v) for u,v in zip(result["route"],result["route"][1:]))
print(f"PASS: real Uluborlu–Senirkent route {result['km']:.2f} km, modeled ETA {result['eta']:.2f} min")
# The default plans one team, but no team moves until approval.
assert regional.REGIONAL_TEAMS["Uluborlu"][0] in app.button(key="regional_manual_dispatch").label
assert regional.REGIONAL_TEAMS["Uluborlu"][1] not in app.button(key="regional_manual_dispatch").label
app.run()
assert app.session_state["v32_regional_result"]["clock"] is None
app.button(key="regional_manual_dispatch").click().run()
assert not app.exception,app.exception
clock=app.session_state["v32_regional_result"]["clock"]
assert clock is not None
app.run()
assert app.session_state["v32_regional_result"]["clock"]==clock
assert not any(b.key=="regional_manual_dispatch" for b in app.button)
print("PASS: one recommended regional team waits for approval")
# Preserve the separate two-team research scenario, and require fresh approval.
app.radio(key="v32_team_count_manual").set_value(2).run()
assert not any(b.key=="regional_manual_dispatch" for b in app.button)
app.button(key="v32_calculate").click().run()
assert not app.exception,app.exception
both=app.session_state["v32_regional_result"]
assert both["count"]==2 and both["clock"] is None
assert both["route"]==result["route"] and math.isclose(both["eta"],result["eta"])
assert all(name in app.button(key="regional_manual_dispatch").label for name in regional.REGIONAL_TEAMS["Uluborlu"])
app.button(key="regional_manual_dispatch").click().run()
assert not app.exception,app.exception
assert app.session_state["v32_regional_result"]["clock"] is not None
print("PASS: optional two-team regional scenario also requires explicit approval")
app.button(key="v32_create_pdf").click().run()
assert not app.exception,app.exception
pdf=app.session_state["v32_regional_pdf"][1]
assert pdf.startswith(b"%PDF") and len(pdf)>1000
print("PASS: regional PDF")
# Bound the widest assigned straight-line scenario and prove endpoints are covered.
from shapely.geometry import Point
for width in [10,18]:
    polygon=regional.corridor_polygon((37.496,30.984),(37.707,31.386),width)
    assert polygon.covers(Point(30.984,37.496)) and polygon.covers(Point(31.386,37.707))
print("PASS: long-distance corridor contains both endpoints")
