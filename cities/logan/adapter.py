"""Logan City Council (Logan Water) water GIS, "Water Information" FeatureServer -> wntrace.schema.CityInput.

Published: supply pipes (diameter, material, construction date, supply zone, DMA), valves by use (zone boundary,
pressure control, non-return, ...), hydrants, 26 reservoirs and 39 pump stations. Not published: reservoir levels,
customer meters. So:
  - reservoirs: fixed-head sources at DEM ground + reservoir_level (ground) or + elevated_level (elevated/tower);
  - customers: Queensland cadastre lots (CC BY 4.0) located in ABS 2021 mesh blocks (CC BY 4.0). Residential lots get
    weight = mesh-block dwellings / residential lots in that mesh block (units share a lot); lots in non-residential
    mesh blocks are non-residential customers (weight 1);
  - Zone Boundary valves are closed; Seqwater bulk mains (OWNER "SEQ") are dropped, so each reservoir feeds its zone.
"""
import collections
import datetime
import json

import openpyxl

from wntrace.elevation import DEM
from wntrace.schema import CityInput

MATERIAL = {"DI": "DICL", "Ductile Iron": "DICL", "MS": "MSCL", "PE-80B": "PE", "PE-100": "PE-100",
            "Polyvinyl Chloride Modified": "PVC-M", "Copper": "PE", "SS": "PE"}


def _load(city, name):
    with open(city.data_dir / "raw" / f"{name}.geojson") as f:
        return json.load(f)["features"]


def _year(ms):
    if ms is None:
        return None
    y = (datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=ms)).year
    return y if 1900 <= y <= 2030 else None


def _xy(f):
    g = f["geometry"]
    c = g["coordinates"]
    if g["type"] == "Point":
        return tuple(c[:2])
    if g["type"] == "LineString":
        return tuple(c[len(c) // 2][:2])
    return tuple(c[0][len(c[0]) // 2][:2])


def _rings(g):
    if g["type"] == "Polygon":
        return [g["coordinates"]]
    if g["type"] == "MultiPolygon":
        return g["coordinates"]
    return []


def _centroid(g):
    """Area centroid of the largest polygon part (falls back to the first vertex)."""
    best, best_a = None, -1.0
    for poly in _rings(g):
        ring = poly[0]
        a = cx = cy = 0.0
        for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
            cr = x0 * y1 - x1 * y0
            a += cr
            cx += (x0 + x1) * cr
            cy += (y0 + y1) * cr
        if abs(a) > best_a and a != 0:
            best, best_a = (cx / (3 * a), cy / (3 * a)), abs(a)
    if best is None and _rings(g):
        best = tuple(_rings(g)[0][0][0][:2])
    return best


def _inside(pt, poly):
    """Ray casting; poly = [outer ring, hole rings...]."""
    x, y = pt
    ins = False
    for ring in poly:
        for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
            if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                ins = not ins
    return ins


def mesh_block_of(points, mbs, cell=500.0):
    """Index of the mesh block containing each point (None outside)."""
    grid = collections.defaultdict(list)
    for i, (x, y) in enumerate(points):
        grid[(int(x // cell), int(y // cell))].append(i)
    out = [None] * len(points)
    for m, f in enumerate(mbs):
        for poly in _rings(f["geometry"]):
            xs = [p[0] for p in poly[0]]
            ys = [p[1] for p in poly[0]]
            for gx in range(int(min(xs) // cell), int(max(xs) // cell) + 1):
                for gy in range(int(min(ys) // cell), int(max(ys) // cell) + 1):
                    for i in grid.get((gx, gy), ()):
                        if out[i] is None and _inside(points[i], poly):
                            out[i] = m
    return out


def mesh_block_counts(city):
    cnt = {}
    wb = openpyxl.load_workbook(city.data_dir / "reference" / "mesh_block_counts_2021.xlsx", read_only=True)
    for t in ("Table 3", "Table 3.1"):
        for r in wb[t].iter_rows(values_only=True):
            if r and str(r[0]).isdigit() and len(str(r[0])) == 11:
                cnt[str(r[0])] = (r[1], r[3] or 0, r[4] or 0)  # category, dwellings, persons
    return cnt


def customers(city):
    """Cadastre lots -> customers weighted by ABS 2021 mesh-block dwellings."""
    C = city.build
    lots = []
    skipped = collections.Counter()
    for f in _load(city, "Parcels"):
        p = f["properties"]
        if p.get("parcel_typ") != "Lot Type Parcel" or p.get("cover_typ") != "Base" or not f["geometry"]:
            skipped["not a base lot"] += 1
            continue
        xy = _centroid(f["geometry"])
        if xy is None:
            skipped["no geometry"] += 1
            continue
        lots.append(xy)
    mbs = _load(city, "MB")
    cnt = mesh_block_counts(city)
    mb_of = mesh_block_of(lots, mbs)
    res_cats, nr_cats = set(C["res_mb_categories"]), set(C["nr_mb_categories"])
    per_mb = collections.Counter(m for m in mb_of if m is not None)
    out, stats = [], collections.Counter()
    dwell_used = 0
    for xy, m in zip(lots, mb_of):
        if m is None:
            out.append(dict(skip="outside mesh blocks"))
            continue
        code = str(mbs[m]["properties"]["mb_code_2021"])
        cat, dw, _ = cnt.get(code, (mbs[m]["properties"]["mb_category_2021"], 0, 0))
        if cat in res_cats:
            w = dw / per_mb[m] if dw > 0 else 1.0  # no dwellings in 2021: mostly estates built since (one per lot)
            dwell_used += w
            out.append(dict(xy=xy, cls="RES", w=w))
            stats["RES lots" if dw > 0 else "RES lots (mesh block without 2021 dwellings)"] += 1
        elif cat in nr_cats:
            out.append(dict(xy=xy, cls="NR"))
            stats["NR lots"] += 1
        else:
            out.append(dict(skip=f"mesh block category {cat}"))
            stats[f"skipped: {cat}"] += 1
    notes = dict(lots=len(lots), lots_skipped=dict(skipped), customer_classes=dict(stats),
                 dwellings_on_res_lots=round(dwell_used))
    return out, notes


def lidar_levels(city):
    """Reservoir heads from models/<city>/tank_heights_lidar.json (cities/logan/tank_heights_lidar.py), if present.

    Ground tanks: TWL = measured wall top - freeboard, accepted when the footprint radius >= lidar_min_radius and the
    depth >= lidar_min_depth (or the tank is low-profile, i.e. partly buried). Elevated tanks: TWL = 95th-percentile roof height - lidar_elevated_roof, accepted when
    that stands >= lidar_elevated_min_height above ground. Otherwise LiDAR ground + the median accepted ground-tank
    depth (ground) or + elevated_level (elevated). Returns {asset id: (head, how)}."""
    C = city.build
    path = city.out_dir / "tank_heights_lidar.json"
    if not C.get("use_lidar_levels") or not path.exists():
        return {}
    R = json.load(open(path))["reservoirs"]
    ok = {k: v for k, v in R.items() if "twl_m" in v and v["subtype"] != "Elevated"
          and v["radius_m"] >= C["lidar_min_radius"] and (v["depth_m"] >= C["lidar_min_depth"] or v.get("low_profile"))}
    depths = sorted(v["depth_m"] for v in ok.values() if not v.get("low_profile"))  # (partly buried: not a depth)
    med = depths[len(depths) // 2] if depths else C["reservoir_level"]
    out = {}
    for k, v in R.items():
        if "ground_m" not in v:
            continue
        if k in ok:
            out[k] = (v["twl_m"], "LiDAR wall top - freeboard")
        elif v["subtype"] == "Elevated" and v["peak_m"] - v["ground_m"] >= C["lidar_elevated_min_height"]:
            out[k] = (round(v["peak_m"] - C["lidar_elevated_roof"], 2), "LiDAR elevated roof top - allowance")
        elif v["subtype"] == "Elevated":
            out[k] = (round(v["ground_m"] + C["elevated_level"], 2), "LiDAR ground + assumed elevated level")
        else:
            out[k] = (round(v["ground_m"] + med, 2), f"LiDAR ground + median measured depth {med} m")
    return out


def hydrants(city):
    return [_xy(f) for f in _load(city, "Water_Hydrant") if f["geometry"]]


WS_TO_RES_ZONE = {"Springwood Low Level": "Springwood LL", "Springwood High Level": "Springwood HL",
                  "Travis Road": "Travis Rd", "South Round Mountain": "Round Mountain",
                  "North Round Mountain": "Round Mountain"}


def reservoir_zone_labeller(city):
    """Pipe -> reservoir zone: its DMA's zone (Water_LW_ReservoirZone), else the zone polygon containing its midpoint,
    else its supply zone (WS_Zone, renamed to the matching reservoir zone). Mixed zones ("A and B") count as A."""
    polys = _load(city, "Water_LW_ReservoirZone")
    by_dma = {}
    for f in polys:
        by_dma.setdefault(f["properties"]["DMA_ID"], f["properties"]["Reservoir_Zone"])
    first = lambda z: z.split(" and ")[0] if z else z  # noqa: E731
    counts = collections.Counter()

    def label(p, mid):
        z = by_dma.get(p.get("DMA_Zone"))
        if z:
            counts["DMA"] += 1
            return first(z)
        for f in polys:
            if any(_inside(mid, poly) for poly in _rings(f["geometry"])):
                counts["polygon"] += 1
                return first(f["properties"]["Reservoir_Zone"])
        counts["supply zone"] += 1
        ws = p.get("WS_Zone")
        return WS_TO_RES_ZONE.get(ws, ws)

    def aliased(p, mid):
        z = label(p, mid)
        return city.build.get("zone_aliases", {}).get(z, z)
    return aliased, counts


def supply_hinter(city):
    """Pipe -> reservoir asset ids allowed to supply it (band_supply_hints), from its DMA's published reservoir zone
    (Water_LW_ReservoirZone), else the zone polygon containing its midpoint; None where neither applies. Mixed zones
    ("A and B") allow both. Zone names map to reservoirs by `reservoir_zone_supplies` in city.toml."""
    zmap = city.build.get("reservoir_zone_supplies", {})
    polys = _load(city, "Water_LW_ReservoirZone")
    by_dma = {}
    for f in polys:
        by_dma.setdefault(f["properties"]["DMA_ID"], f["properties"]["Reservoir_Zone"])
    unmapped = collections.Counter()

    def refs(zname):
        out = []
        for part in zname.split(" and "):
            if part in zmap:
                out += zmap[part]
            else:
                unmapped[part] += 1
        return sorted(set(out)) or None

    def hint(p, mid):
        if p.get("OWNER") == "SEQ":
            return None
        z = by_dma.get(p.get("DMA_Zone"))
        if not z:
            z = next((f["properties"]["Reservoir_Zone"] for f in polys
                      if any(_inside(mid, poly) for poly in _rings(f["geometry"]))), None)
        return refs(z) if z else None
    return hint, unmapped


def load(city):
    C = city.build
    pipes, skipped = [], collections.Counter()
    zone_label, zone_src = reservoir_zone_labeller(city) if C.get("zone_label") == "reservoir_zone" else (None, {})
    hinter, unmapped = supply_hinter(city) if C.get("band_supply_hints") else (None, {})
    for f in _load(city, "Water_Supply_Pipes"):
        p = f["properties"]
        if p.get("USE_") not in C["pipe_uses"]:
            skipped[f"use {p.get('USE_')}"] += 1
            continue
        if p.get("OWNER") in C["drop_owners"]:
            skipped[f"owner {p.get('OWNER')}"] += 1
            continue
        if not f["geometry"]:
            skipped["no geometry"] += 1
            continue
        g = f["geometry"]
        parts = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
        for n, c in enumerate(parts):
            c = [tuple(x[:2]) for x in c]
            c = [x for j, x in enumerate(c) if j == 0 or x != c[j - 1]]
            if len(c) < 2:
                skipped["degenerate geometry"] += 1
                continue
            d = p.get("DIAMETER_mm")
            m = (p.get("MATERIAL") or "").strip()
            pipes.append(dict(id=f"P{p['OBJECTID']}" + (f"m{n}" if len(parts) > 1 else ""), coords=c,
                              diam=float(d) if d and d > 0 else C["unknown_diameter"],
                              dflag=None if d and d > 0 else "unknown", mat=MATERIAL.get(m, m),
                              year=_year(p.get("CONSTRUCTIONDATE")), asset=p.get("Asset_ID"), gid=None,
                              zone=zone_label(p, c[len(c) // 2]) if zone_label else p.get("WS_Zone"),
                              trunk=p.get("USE_") == "Trunk",
                              supply_hint=hinter(p, c[len(c) // 2]) if hinter else None))

    dem = DEM(city.dem_path, city.epsg, city.dem_epsg)
    lidar = lidar_levels(city)
    sources, res_notes = [], {}
    for f in _load(city, "Water_Reservoir"):
        p = f["properties"]
        if not f["geometry"] or (p.get("NOTES") or "").upper().find("DIAPHRAGM") >= 0:
            continue
        xy = _xy(f)
        name = p.get("Assetic_Asset_Name") or p.get("NOTES") or p.get("Asset_ID")
        elevated = p.get("Assetic_Asset_Subtype") == "Elevated"
        g = dem(xy) or 0.0
        head = round(g + (C["elevated_level"] if elevated else C["reservoir_level"]), 2)
        how = "DEM ground + assumed level"
        lv = lidar.get(str(p.get("Asset_ID")))
        if lv:
            head, how = lv
        owner = "SEQWATER" if str(name).startswith("Seqwater") else "LCC"
        sources.append((xy, "RES", ("RESERVOIR (elevated)" if elevated else "RESERVOIR", p.get("Asset_ID"), owner),
                        head))
        res_notes[str(p.get("Asset_ID"))] = [name, "elevated" if elevated else "ground", round(g, 1), head, how]

    valves = [f for f in _load(city, "Water_Valves") if f["geometry"]]
    between = C.get("closed_valves_between_zones_only", False)  # skip boundary valves inside one supply zone (DMAs)
    closed_valves = [dict(xy=_xy(f), zone_boundary_only=True) if between else _xy(f) for f in valves
                     if f["properties"].get("USE_") in C["closed_valve_uses"]]
    prvs = [(_xy(f), ("PRESSURE_CONTROL", f["properties"].get("Asset_ID"))) for f in valves
            if f["properties"].get("USE_") == "Pressure Control" and f["properties"].get("TYPE") in C["prv_types"]]
    pumps = [(_xy(f), ("PUMP_STATION", f["properties"].get("Asset_ID"))) for f in _load(city, "Water_Facility")
             if f["geometry"] and f["properties"].get("USE_") == "Pump Station"]
    transitions = []
    if C.get("close_zone_transitions"):  # pipe ends where the zone label changes, away from PRVs and pumps
        ends = collections.defaultdict(set)
        for q in pipes:
            for xy in (q["coords"][0], q["coords"][-1]):
                ends[(round(xy[0], 2), round(xy[1], 2))].add(q["zone"])
        devs = [xy for xy, _ in prvs + pumps]
        r = C["zone_transition_device_clearance"]
        for xy, zs in ends.items():
            if len(zs) > 1 and not any(abs(xy[0] - d[0]) < r and abs(xy[1] - d[1]) < r for d in devs):
                transitions.append(xy)
        closed_valves += [dict(xy=xy, zone_boundary_only=True) for xy in transitions]
    anchor = [_xy(f) for f in valves if f["properties"].get("USE_") in C.get("anchor_valve_uses", [])]
    cust, cust_notes = customers(city)
    return CityInput(pipes=pipes, pipes_skipped=dict(skipped), pumps=pumps, prvs=prvs, sources=sources,
                     closed_valves=closed_valves, customers=cust, hydrants=hydrants(city), valves=anchor,
                     notes=dict(reservoirs=res_notes, customers=cust_notes, pipe_zone_label_source=dict(zone_src),
                                supply_hints=dict(pipes_hinted=sum(1 for q in pipes if q.get("supply_hint")),
                                                  unmapped_zone_names=dict(unmapped)) if hinter else None,
                                zone_transitions_closed=len(transitions),
                                _reservoirs_format="asset id: [name, type, DEM ground m, head m, how the head was set]"))
