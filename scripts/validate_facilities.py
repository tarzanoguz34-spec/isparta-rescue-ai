"""Offline unit tests: synthetic fixtures never become runtime map data."""
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from facility_query import (DEFAULT_ENDPOINTS, FacilityQueryError, endpoints, parse_payload,
                            query_facilities, RADIUS_M, MAX_RESULTS)

CENTER = (38.104, 30.548)
TEST_PROVIDERS = ("https://primary.invalid/api/interpreter", "https://backup.invalid/api/interpreter")


def node(i=1, lat=CENTER[0], lon=CENTER[1], **tags):
    return {"type": "node", "id": i, "lat": lat, "lon": lon, "tags": tags}


def response(elements, **extra):
    return io.BytesIO(json.dumps({"elements": elements, **extra}).encode())


class FacilityRegression(unittest.TestCase):
    def test_endpoint_preference_and_dedup(self):
        with patch.dict(os.environ, {"RESCUE_OVERPASS_URL": "https://overpass.private.coffee/api/"}):
            self.assertEqual(endpoints(), DEFAULT_ENDPOINTS)

    def test_fallback_after_http_error(self):
        seen = []
        def opener(req, timeout):
            seen.append(req.full_url)
            self.assertEqual(req.get_method(), "GET")
            self.assertEqual(timeout, 18)
            q = parse_qs(urlsplit(req.full_url).query)["data"][0]
            self.assertIn("around:2000", q)
            self.assertIn('["healthcare"', q)
            if len(seen) == 1:
                raise HTTPError(req.full_url, 429, "Busy", {}, None)
            return response([node(1, amenity="hospital", name="TEST ONLY")])
        rows, provider, date = query_facilities(*CENTER, opener=opener, providers=TEST_PROVIDERS)
        self.assertEqual(len(seen), 2)
        self.assertEqual(provider, "backup.invalid")
        self.assertEqual(rows[0][2:], ("hospital", CENTER, "node", 1))
        self.assertTrue(date.endswith("UTC"))

    def test_incomplete_response_retries(self):
        with patch("facility_query.urlopen", side_effect=[response([], remark="timeout"), response([])]) as opener:
            rows, source, _ = query_facilities(*CENTER, providers=TEST_PROVIDERS)
        self.assertEqual(rows, [])
        self.assertEqual(source, "backup.invalid")
        self.assertEqual(opener.call_count, 2)

    def test_empty_result_is_success(self):
        with patch("facility_query.urlopen", return_value=response([])) as opener:
            rows, source, _ = query_facilities(*CENTER, providers=TEST_PROVIDERS)
        self.assertEqual(rows, [])
        self.assertEqual(source, "primary.invalid")
        self.assertEqual(opener.call_count, 1)

    def test_all_providers_unavailable(self):
        with patch("facility_query.urlopen", side_effect=[TimeoutError(), URLError("offline")]) as opener:
            with self.assertRaises(FacilityQueryError):
                query_facilities(*CENTER, providers=TEST_PROVIDERS)
        self.assertEqual(opener.call_count, 2)

    def test_invalid_json_retries(self):
        with patch("facility_query.urlopen", side_effect=[io.BytesIO(b"<html>bad</html>"), response([])]) as opener:
            self.assertEqual(query_facilities(*CENTER, providers=TEST_PROVIDERS)[0], [])
        self.assertEqual(opener.call_count, 2)

    def test_filter_radius_dedup_sort_and_tags(self):
        clinic = {"type": "way", "id": 3, "center": {"lat": CENTER[0]+.004, "lon": CENTER[1]}, "tags": {"healthcare": "clinic"}}
        police = node(1, amenity="police", name="TEST ONLY")
        elements = [clinic, police, police, node(4, lat=CENTER[0]+.08, amenity="hospital"), node(5, amenity="cafe")]
        rows = parse_payload({"elements": elements}, CENTER)
        self.assertEqual([(r[2], r[4], r[5]) for r in rows], [("police", "node", 1), ("clinic", "way", 3)])
        self.assertTrue(all(0 <= r[0] <= RADIUS_M for r in rows))

    def test_custom_radius(self):
        item=node(8,lat=CENTER[0]+.03,amenity="hospital")
        self.assertEqual(parse_payload({"elements":[item]},CENTER),[])
        self.assertEqual(len(parse_payload({"elements":[item]},CENTER,radius=5000)),1)
        def opener(req,timeout):
            q=parse_qs(urlsplit(req.full_url).query)["data"][0]
            self.assertIn("around:5000",q)
            return response([item])
        rows,_,_=query_facilities(*CENTER,radius=5000,opener=opener,providers=TEST_PROVIDERS)
        self.assertEqual(len(rows),1)

    def test_response_and_assembly_classes(self):
        items=[node(1, emergency="ambulance_station"),node(2, emergency="assembly_point"),
               node(3, office="government",name="Isparta AFAD"),node(4, name="Afet ve Acil Durum Müdürlüğü"),node(5,name="AFADx")]
        rows=parse_payload({"elements":items},CENTER)
        self.assertEqual([r[2] for r in rows],["ambulance_station","assembly_point","afad","afad"])
        def opener(req,timeout):
            q=parse_qs(urlsplit(req.full_url).query)["data"][0]
            for token in ("ambulance_station","assembly_point","AFAD"):
                self.assertIn(token,q)
            return response(items)
        self.assertEqual(len(query_facilities(*CENTER,opener=opener,providers=TEST_PROVIDERS)[0]),4)

    def test_rare_classes_retained_with_cap(self):
        items=[node(i,lat=CENTER[0]+i/100000,amenity="hospital") for i in range(1,30)]
        items += [node(40,lat=CENTER[0]+.01,emergency="assembly_point")]
        rows=parse_payload({"elements":items},CENTER)
        self.assertEqual(len(rows),MAX_RESULTS)
        self.assertEqual(rows[-1][2],"assembly_point")

    def test_result_cap(self):
        rows = parse_payload({"elements": [node(i, lat=CENTER[0]+i/100000, amenity="hospital") for i in range(30, 0, -1)]}, CENTER)
        self.assertEqual(len(rows), MAX_RESULTS)
        self.assertEqual([r[5] for r in rows], list(range(1, 21)))

    def test_invalid_payload_rejected(self):
        for payload in [{}, {"elements": "bad"}, {"elements": [node(1, lat=float("nan"), amenity="hospital")]}, {"elements": [node(-1, amenity="clinic")]}]:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                parse_payload(payload, CENTER)

if __name__ == "__main__":
    unittest.main(verbosity=2)

