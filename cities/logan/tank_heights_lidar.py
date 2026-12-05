"""Reservoir top water levels for Logan from Queensland LiDAR point clouds (ELVIS; Logan 2023 LGA and Redland 2022
LGA, classified LAS, AHD, EPSG:7856; Public Domain Mark, State of Queensland). LiDAR only: no other footprint source.

For each published reservoir point:
  1. Non-ground points (not classes 2, 7, 18) within 60 m that stand more than `MIN_H` above the local ground are
     rasterised at 1 m; building-class (6) cells are used when there are enough of them, else all of them.
  2. The connected group of high cells nearest the point (within 40 m) is the tank; its area gives the radius r.
  3. ground = median of ground points (class 2) in a ring r+3 to r+15 m from the tank centre;
     eave = median height of points in the annulus 0.75-0.95 r (wall top / roof edge);
     top water level (TWL) = eave - FREEBOARD.
  4. If that structure is smaller than MIN_R (Springwood Low 1, a 35 ML partly buried tank whose roof stands under
     MIN_H above the uphill ground), the largest building-class structure of any height within NEAR is taken instead
     (marked low_profile; its "depth" above the ring ground is not a water depth).
Writes models/logan/tank_heights_lidar.json. Run from the repository root:
    .venv/bin/python cities/logan/tank_heights_lidar.py data/logan/lidar/las [asset ids to recompute only]
"""
import glob
import json
import math
import sys
from collections import deque

import laspy
import numpy as np
import pyproj

FREEBOARD = 0.5  # m between top water level and wall top / roof edge (ASSUMPTION, as for Springfield)
MIN_H = 2.5      # m above local ground for a cell to count as part of a structure
SEARCH = 60.0    # m, points read around each reservoir point
NEAR = 40.0      # m, the tank must lie this close to the published point
MIN_R = 4.0      # m, a smaller structure is not taken as the tank: the search is repeated for a low-profile tank

to7856 = pyproj.Transformer.from_crs(28356, 7856, always_xy=True)


def tanks_from_points(P, X, Y, low_profile=False):
    """P: array (x, y, z, cls) relative to (X, Y). Returns dict of measurements or None.

    low_profile: partly buried tank whose roof stands less than MIN_H above part of its surroundings. Building-class
    points of any height are used, and the largest structure within NEAR (not the nearest) is the tank."""
    grd = P[P[:, 3] == 2]
    ng = P[~np.isin(P[:, 3], (2, 7, 18))]
    if len(grd) < 50 or len(ng) < 20:
        return None
    g0 = float(np.median(grd[:, 2]))
    high = ng[ng[:, 2] > g0 + MIN_H]
    bld = ng[ng[:, 3] == 6] if low_profile else high[high[:, 3] == 6]
    use = bld if (len(bld) >= 50 or low_profile) else high
    cells = {}
    for x, y, z, _ in use:
        k = (int(math.floor(x)), int(math.floor(y)))
        cells[k] = max(cells.get(k, -1e9), z)
    seen, comps = set(), []
    for k in cells:
        if k in seen:
            continue
        comp, dq = [], deque([k])
        seen.add(k)
        while dq:
            c = dq.popleft()
            comp.append(c)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    n = (c[0] + dx, c[1] + dy)
                    if n in cells and n not in seen:
                        seen.add(n)
                        dq.append(n)
        if len(comp) >= 12:
            cx = sum(c[0] for c in comp) / len(comp) + 0.5
            cy = sum(c[1] for c in comp) / len(comp) + 0.5
            comps.append((math.hypot(cx, cy), cx, cy, len(comp)))
    comps = [c for c in comps if c[0] <= NEAR]
    if not comps:
        return None
    d, cx, cy, area = max(comps, key=lambda c: c[3]) if low_profile else min(comps)
    r = math.sqrt(area / math.pi)
    if r < MIN_R and not low_profile:
        return tanks_from_points(P, X, Y, low_profile=True) or None
    rr = np.hypot(P[:, 0] - cx, P[:, 1] - cy)
    ring = P[(P[:, 3] == 2) & (rr > r + 3) & (rr < r + 15)]
    ann = P[(~np.isin(P[:, 3], (2, 7, 18))) & (rr > 0.75 * r) & (rr < 0.95 * r)]
    core = P[(~np.isin(P[:, 3], (2, 7, 18))) & (rr < 0.3 * r)]
    if len(ring) < 10 or len(ann) < 10:
        return None
    ground = float(np.median(ring[:, 2]))
    eave = float(np.median(ann[:, 2]))
    peak = float(np.percentile(core[:, 2], 95)) if len(core) else eave
    return dict(centre_offset_m=round(d, 1), radius_m=round(r, 1), area_m2=area, ground_m=round(ground, 2),
                eave_m=round(eave, 2), peak_m=round(peak, 2), twl_m=round(eave - FREEBOARD, 2),
                depth_m=round(eave - FREEBOARD - ground, 2), points_annulus=int(len(ann)),
                building_class_used=bool(len(bld) >= 50), **({"low_profile": True} if low_profile else {}))


def main(las_dir, only=()):
    res = [f for f in json.load(open("data/logan/raw/Water_Reservoir.geojson"))["features"]
           if "DIAPHRAGM" not in (f["properties"].get("NOTES") or "").upper()
           and (not only or str(f["properties"]["Asset_ID"]) in only)]
    need = {}
    for f in res:
        p = f["properties"]
        X, Y = to7856.transform(*f["geometry"]["coordinates"][:2])
        need[str(p["Asset_ID"])] = (X, Y, p.get("Assetic_Asset_Name") or p.get("NOTES"), p.get("Assetic_Asset_Subtype"))
    pts = {k: [] for k in need}
    for fn in sorted(glob.glob(f"{las_dir}/*.las") + glob.glob(f"{las_dir}/*.laz")):
        with laspy.open(fn) as lf:
            h = lf.header
            hit = [k for k, (X, Y, *_) in need.items()
                   if h.x_min - SEARCH <= X <= h.x_max + SEARCH and h.y_min - SEARCH <= Y <= h.y_max + SEARCH]
            if not hit:
                continue
            for ch in lf.chunk_iterator(5_000_000):
                x, y, z, cl = np.asarray(ch.x), np.asarray(ch.y), np.asarray(ch.z), np.asarray(ch.classification)
                for k in hit:
                    X, Y = need[k][:2]
                    m = (np.abs(x - X) <= SEARCH) & (np.abs(y - Y) <= SEARCH)
                    if m.any():
                        pts[k].append(np.column_stack([x[m] - X, y[m] - Y, z[m], cl[m]]))
        print("read", fn.split("/")[-1], flush=True)
    out = json.load(open("models/logan/tank_heights_lidar.json"))["reservoirs"] if only else {}
    for k, (X, Y, name, sub) in need.items():
        r = tanks_from_points(np.vstack(pts[k]), X, Y) if pts[k] else None
        out[k] = dict(name=name, subtype=sub, **(r or {"error": "no LiDAR coverage or no structure found"}))
        print(k, name, sub, r and {q: r[q] for q in ("radius_m", "ground_m", "eave_m", "twl_m", "depth_m")}, flush=True)
    with open("models/logan/tank_heights_lidar.json", "w") as f:
        json.dump(dict(_source="Queensland LiDAR (Logan 2023 LGA, Redland 2022 LGA, Ipswich 2023 LGA), via ELVIS; "
                               "Public Domain Mark. Method: cities/logan/tank_heights_lidar.py",
                       freeboard_m=FREEBOARD, reservoirs=out), f, indent=1)


if __name__ == "__main__":  # optional asset ids after the LAS folder: recompute only those tanks
    main(sys.argv[1] if len(sys.argv) > 1 else "data/logan/lidar/las", set(sys.argv[2:]))
