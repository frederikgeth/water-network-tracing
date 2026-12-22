"""City of Gold Coast water GIS (ArcGIS feature services, EPSG:28356) -> wntrace.schema.CityInput.

Gold Coast publishes no service-reservoir layer. Reservoirs are taken from
  1. facility codes: assets whose FUNCTIONAL_LOC is a reservoir site ("...-RESVR-<id>"), and
  2. inference: per pressure zone (FUNCTIONAL_LOC level 5), the highest dead-ending trunk main
     (>= res_trunk_min_mm) whose ground is at least res_min_above_p90 above the zone's 90th-percentile
     pipe elevation (so the zone can be served by gravity at about 22 m),
  3. Seqwater bulk supply points (head = their zone's design head),
and the Builder's zone_design_sources step adds a design-head source to every zone fragment still unsupplied.
"""
import collections
import datetime
import json
import math
import re

from wntrace.elevation import DEM
from wntrace.geom import SegIndex, endpoint_degree
from wntrace.schema import CityInput

LINED = {"CL", "CL_SR", "FBE", "FBC", "PVC"}


def _load(city, name):
    with open(city.data_dir / "raw" / f"{name}.geojson") as f:
        return json.load(f)["features"]


def _year(ms):
    if ms is None:
        return None
    y = (datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=ms)).year
    return y if 1880 <= y <= 2030 else None


def _xy(f):
    g = f["geometry"]
    c = g["coordinates"]
    if g["type"] == "Point":
        return tuple(c[:2])
    if g["type"] == "LineString":
        return tuple(c[len(c) // 2][:2])
    return tuple(c[0][len(c[0]) // 2][:2])


def _vertices(f):
    c = f["geometry"]["coordinates"]
    return c if f["geometry"]["type"] == "LineString" else [x for part in c for x in part]


def _zone(fl):
    parts = (fl or "").split("-")
    return parts[4] if len(parts) > 4 and parts[2] == "DISTR" else (fl or None)


def _in_service(p):
    s = p.get("GIS_USER_STATUS") or ""
    return ("INSV" in s or "SPLT" in s) and "OTSV" not in s


def _zone_edges(city):
    """The outlines of the council's mapped reservoir zones, as an index of polylines."""
    rings = []
    for f in _load(city, "Functional_Location_Water_Supply"):
        g = f["geometry"]
        if g and f["properties"].get("CLASS") == "ZONE":
            for poly in [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]:
                rings += [[tuple(x[:2]) for x in ring] for ring in poly]
    return SegIndex(rings)


def _bulk_owned(p):
    """Seqwater's mains. The council marks them out of service ("OTSV;ASBS;NONM") because they are not its own; they are
    not abandoned ("ABND")."""
    return p.get("GIS_OWNER") == "SEQW" and "ABND" not in (p.get("GIS_USER_STATUS") or "")


def _bulk_station_pipe(f, bulk_points, radius):
    """A Seqwater main with a vertex within `radius` m of a bulk supply point: the pipework that joins the council's
    mains there. Longer bulk mains stay out, as each supply point is already a source."""
    return radius > 0 and _bulk_owned(f["properties"]) and bool(f["geometry"]) and any(
        math.dist(x[:2], b) <= radius for x in _vertices(f) for b in bulk_points)


def _bulk_points(city):
    return [_xy(f) for f in _load(city, "Water_Valve") if f["geometry"] and _in_service(f["properties"])
            and f["properties"].get("WATER_VALVE_USE") == "SEQ WATER SUPPLY"]


def _potable(p):
    return p.get("WATER_CATEGORY") == "POTABLE"


def _material(p):
    m = (p.get("WATER_PIPE_MATERIAL") or "").upper()
    lin = (p.get("WATER_PIPE_LINING") or "").upper()
    if m in ("DI", "MS", "CI") and lin in LINED:
        return m + "CL"
    return m


def hydrants(city):
    return [_xy(f) for f in _load(city, "Water_Hydrant")
            if f["geometry"] and _in_service(f["properties"]) and _potable(f["properties"])]


def infer_reservoirs(city, pipe_feats, dem):
    """Reservoir sources: facility-coded sites + highest qualifying trunk dead end per zone."""
    C = city.build
    sources = []
    # 1. facility codes on pipes, valves and fittings
    sites = collections.defaultdict(list)
    for lay in ("Potable_Water_Pipe", "Water_Valve", "Water_Fitting"):
        for f in _load(city, lay):
            p = f["properties"]
            fl = p.get("FUNCTIONAL_LOC") or ""
            if re.search(r"-RESVR-", fl) and f["geometry"] and p.get("WATER_CATEGORY") in (None, "POTABLE"):
                sites[fl].append(_xy(f))
    for fl, pts in sorted(sites.items()):
        xy = (sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts))
        sources.append((xy, "RES", ("RESERVOIR (facility code)", fl.split("-")[-1], "GCCC")))
    # 2. dead-ending trunk mains on high ground, per zone
    pipes = [dict(coords=c, p=p) for c, p in pipe_feats]
    E, uf, deg = endpoint_degree(pipes, C["snap_tol"])
    idx = SegIndex([q["coords"] for q in pipes])
    zone_z = collections.defaultdict(list)
    for q in pipes:
        z = _zone(q["p"].get("FUNCTIONAL_LOC"))
        zone_z[z].append(dem(q["coords"][0]) or 0.0)
    p90 = {z: sorted(v)[int(0.9 * (len(v) - 1))] for z, v in zone_z.items()}
    p10 = {z: sorted(v)[int(0.1 * (len(v) - 1))] for z, v in zone_z.items()}
    best, near = {}, {}
    for e, pt in enumerate(E):
        if deg[uf.f(e)] != 1:
            continue
        p = pipes[e // 2]["p"]
        if p.get("WATER_PIPE_USE") != "TRUNK" or (p.get("DIAMETER_MM") or 0) < C["res_trunk_min_mm"]:
            continue
        if idx.nearest(pt, C["res_deadend_clearance"], exclude=e // 2):
            continue  # a gap to another pipe, not a real dead end
        z = _zone(p.get("FUNCTIONAL_LOC"))
        g = dem(pt) or 0.0
        if z not in near or g > near[z][0]:
            near[z] = (g, pt)
        if g < p90.get(z, 0.0) + C["res_min_above_p90"]:
            continue
        if z not in best or g > best[z][0]:
            best[z] = (g, pt)
    for z, (g, pt) in sorted(best.items()):
        sources.append((pt, "RES", ("INFERRED RESERVOIR (trunk dead end)", z, "GCCC")))
    # 3. Seqwater bulk supply points feed their zone directly, at that zone's design head (computed by the Builder)
    bulk = []
    for f in _load(city, "Water_Valve"):
        p = f["properties"]
        if p.get("WATER_VALVE_USE") != "SEQ WATER SUPPLY" or not f["geometry"] or not _in_service(p):
            continue
        bulk.append(p.get("SAPOBJECTID", "")[-8:])
        sources.append((_xy(f), "RES", ("SEQWATER BULK SUPPLY POINT", "B" + p.get("SAPOBJECTID", "")[-6:], "SEQWATER"),
                        "zone"))
    notes = {
        "reservoirs_from_facility_codes": sorted(fl.split("-")[-1] for fl in sites),
        "reservoirs_inferred": {z: [round(g, 1), round(p90.get(z, 0.0), 1)] for z, (g, _) in sorted(best.items())},
        "zones_rejected_highest_trunk_dead_end": {z: [round(g, 1), round(p90.get(z, 0.0), 1)]
                                                  for z, (g, _) in sorted(near.items()) if z not in best},
        "zones_without_trunk_dead_end": sorted(str(z) for z in zone_z if z not in near),
        "bulk_supply_points": bulk,
        "_format": "zone: [ground at dead end, zone p90 pipe ground] in m",
    }
    return sources, notes


def load(city):
    pipes, skipped, feats = [], collections.Counter(), []
    radius, bulk_points, bulk_used = city.build.get("bulk_pipe_radius", 0), _bulk_points(city), []
    for f in _load(city, "Potable_Water_Pipe"):
        p = f["properties"]
        if not _potable(p):
            skipped["not potable"] += 1
            continue
        bulk = False
        if not _in_service(p):
            bulk = _bulk_station_pipe(f, bulk_points, radius)
            if not bulk:
                skipped["not in service"] += 1
                continue
            bulk_used.append(f"P{p['OBJECTID']}")
        if p.get("WATER_PIPE_USE") in ("SCOUR", "DISUSED"):
            skipped["scour/disused"] += 1
            continue
        g = f["geometry"]
        parts = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
        for n, c in enumerate(parts):
            c = [tuple(x[:2]) for x in c]
            c = [x for j, x in enumerate(c) if j == 0 or x != c[j - 1]]
            if len(c) < 2:
                skipped["degenerate geometry"] += 1
                continue
            d = p.get("DIAMETER_MM")
            pipes.append(dict(id=f"P{p['OBJECTID']}" + (f"m{n}" if len(parts) > 1 else ""), coords=c,
                              diam=float(d) if d else city.build["unknown_diameter"], dflag=None if d else "unknown",
                              mat=_material(p), year=_year(p.get("GIS_STARTUP_DATE")),
                              asset=p.get("SAPOBJECTID"), gid=None, zone=None if bulk else _zone(p.get("FUNCTIONAL_LOC"))))
            if not bulk:  # the bulk supplier's mains say nothing about the council's pressure zones
                feats.append((c, p))

    dem = DEM(city.dem_path, city.epsg, city.dem_epsg)
    sources, notes = infer_reservoirs(city, feats, dem)
    if bulk_used:
        notes["bulk_station_pipes"] = bulk_used

    valves = [f for f in _load(city, "Water_Valve")
              if f["geometry"] and _potable(f["properties"]) and _in_service(f["properties"])]
    prvs = [(_xy(f), ("PRESSURE_REDUCING", f["properties"].get("SAPOBJECTID", "")[-8:]))
            for f in valves if f["properties"].get("WATER_VALVE_USE") == "PRESSURE REDUCING"]
    closed_valves, in_zone_uses = [], city.build.get("in_zone_valve_uses", [])
    zone_edges = _zone_edges(city) if in_zone_uses else None
    for f in valves:
        use = f["properties"].get("WATER_VALVE_USE")
        if use in city.build["closed_valve_uses"]:
            in_zone = use in in_zone_uses and not zone_edges.nearest(_xy(f), city.build["zone_edge_tol"])
            closed_valves.append(dict(xy=_xy(f), in_zone=True) if in_zone else _xy(f))
        elif use in city.build["zone_boundary_valve_uses"]:
            closed_valves.append(dict(xy=_xy(f), zone_boundary_only=True))
    pumps = [(_xy(f), ("PUMP_STATION", f["properties"].get("WATERPUMP"))) for f in _load(city, "Works_Water_Pump")
             if f["geometry"]]

    customers = []
    nr_min = city.build["nonres_meter_min_mm"]
    for f in _load(city, "Water_Service_Connection"):
        p = f["properties"]
        if not f["geometry"] or not _potable(p) or not _in_service(p):
            customers.append(dict(skip="skipped (not potable / not in service)"))
            continue
        if p.get("WATER_SRV_CONNECTN_USE") != "SERVICE - DOMESTIC":
            customers.append(dict(skip="skipped (fire service)"))
            continue
        cls = "NR" if (p.get("DIAMETER_MM") or 0) >= nr_min else "RES"
        customers.append(dict(xy=_xy(f), cls=cls))

    return CityInput(pipes=pipes, pipes_skipped=dict(skipped), pumps=pumps, prvs=prvs, sources=sources,
                     closed_valves=closed_valves, customers=customers, hydrants=hydrants(city),
                     notes=notes)
