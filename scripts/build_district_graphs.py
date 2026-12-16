"""Build local OSM road graphs from a Geofabrik PBF snapshot, without Overpass."""
from pathlib import Path
import math
import os
import subprocess
import tempfile
from datetime import datetime, timezone
import networkx as nx
import osmnx as ox

DISTRICTS = {'Merkez': ('merkez', 37.7648, 30.5566), 'Aksu': ('aksu', 37.798, 31.071), 'Atabey': ('atabey', 37.95, 30.638), 'Eğirdir': ('egirdir', 37.874, 30.85), 'Gelendost': ('gelendost', 38.12, 31.016), 'Gönen': ('gonen', 37.956, 30.511), 'Keçiborlu': ('keciborlu', 37.942, 30.302), 'Senirkent': ('senirkent', 38.104, 30.548), 'Sütçüler': ('sutculer', 37.496, 30.984), 'Şarkikaraağaç': ('sarkikaraagac', 38.079, 31.366), 'Uluborlu': ('uluborlu', 38.086, 30.45), 'Yalvaç': ('yalvac', 38.295, 31.177), 'Yenişarbademli': ('yenisarbademli', 37.707, 31.386)}
DATA = Path(__file__).resolve().parents[1] / "data"
DATA.mkdir(exist_ok=True)
PBF = Path(os.environ["RESCUE_OSM_PBF"])
SOURCE = "https://download.geofabrik.de/europe/turkey-latest.osm.pbf"

def validate(g):
    if not isinstance(g, nx.MultiDiGraph) or not g.number_of_edges():
        raise ValueError("Empty or invalid directed multigraph")
    if not all(math.isfinite(float(d["length"])) and float(d["length"]) >= 0
               for _, _, d in g.edges(data=True)):
        raise ValueError("Invalid edge lengths")

def target_path(slug, mode):
    return DATA / f"{'isparta' if slug == 'merkez' else slug}_{mode}.graphml"

def usable(target):
    try:
        validate(ox.load_graphml(target))
        return True
    except Exception:
        return False

def main():
    stamp = subprocess.check_output(["osmium", "fileinfo", "-g", "header.option.osmosis_replication_timestamp", str(PBF)], text=True).strip()
    if not stamp:
        stamp = "Unknown snapshot timestamp"
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, (slug, lat, lon) in DISTRICTS.items():
            missing = [mode for mode in ("drive", "walk") if not usable(target_path(slug, mode))]
            if not missing:
                print(f"{name}: both existing graphs valid", flush=True)
                continue
            # 11 km buffered box, covering the application's 10 km analysis radius.
            bbox = ox.utils_geo.bbox_from_point((lat, lon), dist=11000)
            extract = Path(tmp) / f"{slug}.osm.pbf"
            try:
                subprocess.run(["osmium", "extract", "--strategy=complete_ways",
                                "--bbox", ",".join(str(v) for v in bbox),
                                "--output", str(extract), str(PBF)], check=True)
            except Exception as exc:
                failures.extend(f"{slug}/{mode}" for mode in missing)
                print(f"{name}: extract failed: {exc}", flush=True)
                extract.unlink(missing_ok=True)
                continue
            for mode in missing:
                target = target_path(slug, mode)
                temp = target.with_suffix(".tmp.graphml")
                try:
                    g = ox.graph.graph_from_pbf(extract, network_type=mode,
                                               simplify=True, retain_all=True)
                    validate(g)
                    g.graph["rescue_snapshot_source"] = SOURCE
                    g.graph["rescue_snapshot_timestamp"] = stamp
                    g.graph["rescue_build_time"] = datetime.now(timezone.utc).isoformat()
                    g.graph["rescue_network_type"] = mode
                    ox.save_graphml(g, filepath=temp)
                    if temp.stat().st_size > 95_000_000:
                        raise ValueError("GraphML exceeds GitHub safe file size")
                    validate(ox.load_graphml(temp))
                    temp.replace(target)
                    print(f"Created {target.name}: {g.number_of_nodes()} nodes, {g.number_of_edges()} edges", flush=True)
                    del g
                except Exception as exc:
                    failures.append(f"{slug}/{mode}")
                    print(f"{slug}/{mode}: {exc}", flush=True)
                    temp.unlink(missing_ok=True)
            extract.unlink(missing_ok=True)
    print("Missing:", failures, flush=True)
    raise SystemExit(bool(failures))

if __name__ == "__main__":
    main()
