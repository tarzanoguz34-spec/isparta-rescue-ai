from pathlib import Path
import time
import osmnx as ox

DISTRICTS = {'Merkez': ('merkez', 37.7648, 30.5566), 'Aksu': ('aksu', 37.798, 31.071), 'Atabey': ('atabey', 37.95, 30.638), 'Eğirdir': ('egirdir', 37.874, 30.85), 'Gelendost': ('gelendost', 38.12, 31.016), 'Gönen': ('gonen', 37.956, 30.511), 'Keçiborlu': ('keciborlu', 37.942, 30.302), 'Senirkent': ('senirkent', 38.104, 30.548), 'Sütçüler': ('sutculer', 37.496, 30.984), 'Şarkikaraağaç': ('sarkikaraagac', 38.079, 31.366), 'Uluborlu': ('uluborlu', 38.086, 30.45), 'Yalvaç': ('yalvac', 38.295, 31.177), 'Yenişarbademli': ('yenisarbademli', 37.707, 31.386)}
DATA = Path(__file__).resolve().parents[1] / "data"
DATA.mkdir(exist_ok=True)
ox.settings.requests_timeout = 180
ox.settings.use_cache = True
failures = []
for name, (slug, lat, lon) in DISTRICTS.items():
    for mode in ("drive", "walk"):
        target = DATA / f"{'isparta' if slug == 'merkez' else slug}_{mode}.graphml"
        if target.exists():
            try:
                g = ox.load_graphml(target)
                if g.number_of_edges() > 0:
                    print(f"Existing: {target.name}", flush=True)
                    del g
                    continue
            except Exception:
                pass
        for attempt in range(3):
            temp = target.with_suffix(".tmp.graphml")
            try:
                g = ox.graph_from_point((lat, lon), dist=7500, network_type=mode, retain_all=True)
                if not g.number_of_edges():
                    raise ValueError("Empty network")
                ox.save_graphml(g, filepath=temp)
                if temp.stat().st_size > 95_000_000:
                    raise ValueError("File exceeds safe GitHub size limit")
                temp.replace(target)
                print(f"Created: {target.name}", flush=True)
                del g
                break
            except Exception as exc:
                temp.unlink(missing_ok=True)
                print(f"{name} {mode}: {exc}", flush=True)
                if attempt == 2:
                    failures.append(target.name)
                else:
                    time.sleep(30 * (attempt + 1))
        time.sleep(5)
print("Missing:", failures, flush=True)
raise SystemExit(bool(failures))
