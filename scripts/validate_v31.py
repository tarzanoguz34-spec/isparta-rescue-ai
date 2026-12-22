"""End-to-end Streamlit regression on the repository's real Senirkent GraphML.

No replacement topology and no bypass of the existing 26 district tests.
The test advances the modeled animation clock only to exercise the post-arrival UI.
It does not contact the optional external facility or reinforcement providers.
"""
from pathlib import Path
import time
import io
import json
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def check():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
    assert not app.exception, app.exception
    app.selectbox(key="province_district").set_value("Senirkent").run()
    app.radio(key="v32_regional_mode").set_value("local").run()
    assert not app.exception, app.exception
    app.session_state["incident"] = (38.104, 30.548)
    app.session_state["guided_started"] = True
    app.run()
    assert not app.exception, app.exception
    original = app.session_state["rescue_original_graph"]
    assert "Local GraphML" in original.graph["rescue_data_source"]
    rows = app.session_state["route_rows"]
    assert len(rows) == 4 and all(r["ETA (dk)"] is None for r in rows)
    print("PASS: fixed hypothetical placements reproduce Senirkent 0/4")
    app.button(key="v31_road_teams").click().run()
    assert not app.exception, app.exception
    rows = app.session_state["route_rows"]
    assert len(rows) == 4 and all(r["ETA (dk)"] is not None for r in rows)
    layers = app.session_state["route_layers"]
    assert len(layers) == 4
    for layer in layers:
        assert all(layer["graph"].has_edge(u, v) for u, v in zip(layer["route"], layer["route"][1:]))
    print("PASS: road-node placement provides 4/4 routes on unchanged genuine topology")
    # A reachable route is not permission to dispatch. Old automatic clocks are ignored.
    app.session_state["dispatch_clock"] = time.monotonic() - 100000
    app.run()
    assert not app.exception, app.exception
    assert "manual_dispatch_clock" not in app.session_state
    assert not any(b.key == "v31_facilities" for b in app.button)
    expected = min(rows, key=lambda row: row["ETA (dk)"])["Ekip"]
    assert expected in app.button(key="manual_dispatch").label
    app.button(key="manual_dispatch").click().run()
    assert not app.exception, app.exception
    clock = app.session_state["manual_dispatch_clock"]
    app.run()
    assert app.session_state["manual_dispatch_clock"] == clock
    assert not any(b.key == "manual_dispatch" for b in app.button)
    print("PASS: fastest local team requires explicit approval; dispatch clock persists")
    # Explicitly simulate completion of the model clock, not a real arrival.
    app.session_state["manual_dispatch_clock"] = time.monotonic() - 100000
    app.run()
    assert not app.exception, app.exception
    assert any(b.key == "v31_facilities" for b in app.button)
    assert any(b.key == "v32_open_regional" for b in app.button)
    # Mock external HTTP only: do not publish synthetic facilities as real data.
    from facility_query import endpoints
    with patch("facility_query.urlopen", side_effect=TimeoutError("test timeout")) as request:
        app.button(key="v31_facilities").click().run()
    assert not app.exception, app.exception
    assert request.call_count == len(endpoints())
    assert app.session_state["v31_facility_status"][1] == "unavailable"
    assert "v31_facility_result" not in app.session_state
    app.run()
    assert app.session_state["v31_facility_status"][1] == "unavailable"
    payload = {"elements": [{"type":"node", "id":9000000001, "lat":38.104,
                              "lon":30.548, "tags":{"amenity":"clinic","name":"TEST ONLY"}}]}
    with patch("facility_query.urlopen", side_effect=[TimeoutError("test timeout"), io.BytesIO(json.dumps(payload).encode())]) as request:
        app.button(key="v31_facilities").click().run()
    assert not app.exception, app.exception
    assert request.call_count == 2
    saved = app.session_state["v31_facility_result"]
    assert len(saved[1]) == 1 and saved[1][0][1] == "TEST ONLY"
    assert saved[2] and saved[3].endswith("UTC")
    assert app.session_state["v31_facility_status"][1] == "ok"
    print("PASS: facility outage persists, backup succeeds, source and marker render")
    app.button(key="analysis_report").click().run()
    assert not app.exception, app.exception
    app.button(key="create_pdf").click().run()
    assert not app.exception, app.exception
    report = app.session_state["v31_report"][2]
    assert report.startswith(b"%PDF") and len(report) > 1000
    from pypdf import PdfReader
    pdf_text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(report)).pages)
    assert "TEST ONLY" in pdf_text and saved[2] in pdf_text
    print("PASS: post-arrival navigation and PDF generation")
    app.button(key="analysis_alternative").click().run()
    assert not app.exception, app.exception
    assert len(app.session_state["alternative_result"]["rows"]) == 8
    print("PASS: vehicle and walking alternatives")


if __name__ == "__main__":
    check()
