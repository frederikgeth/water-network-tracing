"""Validate inferred Gold Coast reservoir sources against OpenStreetMap - VALIDATION ONLY.

OpenStreetMap data is ODbL (share-alike). It is downloaded into data/goldcoast/validation/ (gitignored), compared
with the built model, and only aggregate statistics are printed. Nothing from OSM is written into the model, its
outputs or the repository.

Run from the repository root after `wntrace build goldcoast`:
    .venv/bin/python cities/goldcoast/validate_osm.py
"""
import json
import math
import statistics
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import pyproj

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from wntrace.elevation import DEM  # noqa: E402
from wntrace.geom import SegIndex, cluster_points  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
VAL = ROOT / "data" / "goldcoast" / "validation"
BBOX = "-28.30,153.10,-27.65,153.60"  # south, west, north, east
QUERY = (f'[out:json][timeout:180];(way["man_made"="reservoir_covered"]({BBOX});'
         f'node["man_made"="reservoir_covered"]({BBOX});nwr["man_made"="water_tower"]({BBOX});'
         f'way["man_made"="storage_tank"]["content"="water"]({BBOX}););out geom tags;')
MIN_TANK_M2 = 200.0  # storage tanks smaller than this are private/small tanks, not network reservoirs


def fetch():
    VAL.mkdir(parents=True, exist_ok=True)
    path = VAL / "osm_water_storage_geom.json"
    if not path.exists():
        req = urllib.request.Request("https://overpass-api.de/api/interpreter",
                                     data=urllib.parse.urlencode({"data": QUERY}).encode(),
                                     headers={"User-Agent": "water-network-tracing validation (research)"})
        with urllib.request.urlopen(req, timeout=240) as r:
            path.write_bytes(r.read())
    return json.loads(path.read_text())["elements"]


def sites(elements):
    tr = pyproj.Transformer.from_crs(4326, 28356, always_xy=True)
    out = []
    for e in elements:
        kind = e.get("tags", {}).get("man_made")
        if e["type"] == "way" and "geometry" in e:
            pts = [tr.transform(p["lon"], p["lat"]) for p in e["geometry"]]
            area = abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:]))) / 2
            xy = (sum(p[0] for p in pts[:-1]) / max(1, len(pts) - 1), sum(p[1] for p in pts[:-1]) / max(1, len(pts) - 1))
        elif e["type"] == "node":
            xy, area = tr.transform(e["lon"], e["lat"]), None
        else:
            continue
        if kind == "storage_tank" and (area or 0) < MIN_TANK_M2:
            continue
        out.append((xy, kind))
    return cluster_points(out, 150)


def main():
    dem = DEM(ROOT / "data" / "goldcoast" / "dem.tif", 28356, 7844)
    osm = sites(fetch())
    model = ROOT / "models" / "goldcoast"
    nodes = json.loads((model / "goldcoast_nodes.geojson").read_text())["features"]
    src = [(f["properties"]["id"], tuple(f["geometry"]["coordinates"]), f["properties"]["elev_or_head"])
           for f in nodes if f["properties"]["kind"] == "reservoir"]
    links = json.loads((model / "goldcoast_links.geojson").read_text())["features"]
    pipes = [f for f in links if f["properties"]["kind"] == "PIPE" and not f["properties"]["synthetic"]]
    idx = SegIndex([[tuple(c) for c in f["geometry"]["coordinates"]] for f in pipes])
    on_net = [(xy, k) for xy, k in osm if idx.nearest(xy, 100)]
    dist = [min(math.dist(s[1], xy) for s in src) for xy, _ in on_net]
    level_err = []
    for xy, _ in on_net:
        s = min(src, key=lambda s: math.dist(s[1], xy))
        if math.dist(s[1], xy) <= 300:
            level_err.append(s[2] - ((dem(xy) or 0.0) + 5.0))
    print(f"OSM reservoir-scale sites (clustered 150 m): {len(osm)}; within 100 m of a modelled main: {len(on_net)}")
    for b in (100, 300, 1000):
        print(f"  with a model source within {b:4d} m: {sum(1 for d in dist if d <= b)}/{len(on_net)}")
    if level_err:
        print(f"  co-located (<= 300 m) sources: model head - (OSM site ground + 5 m): median "
              f"{statistics.median(level_err):+.1f} m, median |err| {statistics.median(abs(e) for e in level_err):.1f} m "
              f"(n = {len(level_err)})")
    far = sum(1 for s in src if min(math.dist(s[1], xy) for xy, _ in osm) > 1000)
    print(f"  model sources more than 1 km from any OSM site: {far}/{len(src)} (OSM coverage is incomplete)")


if __name__ == "__main__":
    main()
