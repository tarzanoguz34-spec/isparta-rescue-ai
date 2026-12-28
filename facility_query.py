"""Read genuine nearby OSM facility records without changing road topology."""
from datetime import datetime, timezone
import json
from http.client import HTTPException
import logging
import math
import os
import re
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

RADIUS_M = 2000
SUPPORTED_RADII = (2000,5000,10000)
MAX_RESULTS = 20
KINDS = {"hospital", "clinic", "fire_station", "police", "afad", "ambulance_station", "assembly_point"}
AFAD_NAME = re.compile(r"\bAFAD\b|Afet ve Acil Durum", re.IGNORECASE)
DEFAULT_ENDPOINTS = ("https://overpass.private.coffee/api/interpreter",
                     "https://overpass-api.de/api/interpreter")
log = logging.getLogger(__name__)


class FacilityQueryError(RuntimeError):
    """All configured providers failed; this is NOT an empty result."""


def endpoints():
    configured = os.environ.get("RESCUE_OVERPASS_URL", "").strip().rstrip("/")
    if configured and not configured.endswith("/interpreter"):
        configured += "/interpreter"
    return tuple(dict.fromkeys(e for e in (configured, *DEFAULT_ENDPOINTS)
                               if e and urlsplit(e).scheme == "https" and urlsplit(e).hostname))


def make_query(lat, lon, radius=RADIUS_M):
    if radius not in SUPPORTED_RADII: raise ValueError("Unsupported radius")
    area = f"around:{radius},{lat:.7f},{lon:.7f}"
    return (
        f'[out:json][timeout:12];(nwr({area})["amenity"~"^(hospital|clinic|fire_station|police)$"];'
        f'nwr({area})["healthcare"~"^(hospital|clinic)$"];'
        f'nwr({area})["emergency"~"^(ambulance_station|assembly_point)$"];'
        f'nwr({area})["name"~"(^|[^[:alnum:]])AFAD([^[:alnum:]]|$)|Afet ve Acil Durum",i];'
        f'nwr({area})["name:tr"~"(^|[^[:alnum:]])AFAD([^[:alnum:]]|$)|Afet ve Acil Durum",i];);out center;'
    )


def distance_m(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 2*6_371_000*math.asin(math.sqrt(max(0.0, min(1.0, h))))


def coordinates(lat, lon):
    lat, lon = float(lat), float(lon)
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid coordinates")
    return lat, lon


def parse_payload(payload, center, radius=RADIUS_M):
    if radius not in SUPPORTED_RADII: raise ValueError("Unsupported radius")
    if not isinstance(payload, dict) or payload.get("remark") or not isinstance(payload.get("elements"), list):
        raise ValueError("Incomplete or invalid Overpass response")
    records = {}
    for item in payload["elements"]:
        if not isinstance(item, dict):
            raise ValueError("Invalid OSM element")
        tags = item.get("tags")
        if not isinstance(tags, dict):
            raise ValueError("Invalid OSM tags")
        kind = tags.get("amenity")
        if kind not in KINDS:
            kind = tags.get("healthcare")
        if kind not in KINDS:
            kind = tags.get("emergency")
        if kind not in KINDS and any(isinstance(tags.get(k), str) and AFAD_NAME.search(tags[k]) for k in ("name","name:tr")):
            kind = "afad"
        if kind not in KINDS:
            continue
        osm_type, osm_id = item.get("type"), item.get("id")
        if osm_type not in ("node", "way", "relation") or type(osm_id) is not int or osm_id <= 0:
            raise ValueError("Invalid OSM identity")
        point = item.get("center", item)
        if not isinstance(point, dict) or "lat" not in point or "lon" not in point:
            raise ValueError("Missing OSM coordinates")
        p = coordinates(point["lat"], point["lon"])
        distance = distance_m(center, p)
        name = tags.get("name:tr") or tags.get("name") or ""
        if not isinstance(name, str):
            raise ValueError("Invalid OSM name")
        if distance <= radius:
            records[(osm_type, osm_id)] = (distance, name, kind, p, osm_type, osm_id)
    ordered = sorted(records.values(), key=lambda row: (row[0], row[4], row[5]))
    # Keep the nearest record of every returned class, then fill by distance.
    first = {}
    for row in ordered:
        first.setdefault(row[2], row)
    keep = list(first.values())
    selected = {(r[4], r[5]) for r in keep}
    keep += [r for r in ordered if (r[4], r[5]) not in selected][:MAX_RESULTS-len(keep)]
    return sorted(keep, key=lambda row: (row[0], row[4], row[5]))


def query_facilities(lat, lon, *, radius=RADIUS_M, opener=None, providers=None):
    """GET a short, read-only query; cache only successful responses in UI."""
    center = coordinates(lat, lon)
    opener = opener or urlopen
    providers = endpoints() if providers is None else providers
    query = make_query(*center, radius=radius)
    for endpoint in providers:
        host = urlsplit(endpoint).hostname
        try:
            request = Request(
                endpoint + "?" + urlencode({"data": query}),
                headers={"User-Agent": "Isparta Rescue AI educational research (https://isparta-rescue-ai.streamlit.app/)",
                         "Accept": "application/json"},
            )
            with opener(request, timeout=18) as response:
                payload = json.load(response)
            rows = parse_payload(payload, center, radius=radius)
            return rows, host, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        except (OSError, URLError, HTTPException, ValueError, TypeError, OverflowError) as exc:
            log.warning("OSM facility provider %s failed (%s)", host, type(exc).__name__)
    raise FacilityQueryError("No complete response from OSM providers")

