"""Convert Townsville City Council water GIS layers into an approximate EPANET model.

Inputs  (data/raw/townsville/*.geojson, EPSG:7855) - Townsville City Council, CC BY 4.0
        (data/elevation/ga_dem1s_townsville.tif)   - Geoscience Australia DEM 1 Second 2024, CC BY 4.0
Outputs models/townsville.inp, models/townsville_nodes.geojson, models/townsville_links.geojson,
        models/townsville_build_report.json

Every hydraulic quantity that is not in the GIS is an ASSUMPTION and lives in CONFIG below.
Run:  .venv/bin/python scripts/build_inp.py
"""
import collections
import datetime
import json
import math
import os
import re

import numpy as np
import pyproj
import tifffile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "townsville")
DEM = os.path.join(ROOT, "data", "elevation", "ga_dem1s_townsville.tif")
OUT = os.path.join(ROOT, "models")

CONFIG = dict(
    snap_tol=0.01,            # m, pipe endpoints closer than this are one junction
    tjunction_tol=0.5,        # m, dangling endpoint this close to another pipe's interior is split into it
    device_snap=5.0,          # m, max distance from pump/PRV point to a main
    valve_snap=1.0,           # m, max distance from closed valve point to a main
    node_snap=0.5,            # m, a point this close to a pipe end is "at the node"
    structure_link_max=50.0,  # m, max distance from reservoir/WTP point to the network
    structure_cluster=150.0,  # m, reservoir points closer than this are one site (one head per site)
    sources_outflow_only=True,  # connect reservoirs/WTPs through a check valve (no inflow/filling)
    orient_prvs_by_flow=True,
    wtp_pump_radius=500.0,    # m, a treatment plant with a pump station this close is "pumped": its clear-water
                              # storage is not a fixed-head source and its delivery pumps start Closed
    infer_zone_boundaries=True,  # close a pipe between sources whose heads differ by > zone_dz
    zone_dz=60.0,             # m
    zone_boundary_as_prv=False,  # True: inferred boundary = PRV high->low (WNTR fails to converge); False: closed pipe
    zone_prv_offset=2.0,      # m, inferred PRV holds the low zone HGL this far below the low reservoir head
    zone_pmax=80.0,           # m, max static pressure used to place inferred zone boundaries
    zone_pmin=22.0,           # m, min service pressure used to place inferred zone boundaries
    raw_inflow_dz=20.0,      # m, pipe at an active WTP whose far side is this much higher = raw inflow (closed)
    clearwater_dz=15.0,      # m, storage within wtp_pump_radius and this elevation of a pumped WTP = clear water  # pre-solve with PRVs open; orient each PRV along its open-pipe flow
    reservoir_level=5.0,      # m above DEM ground: assumed operating water level of service reservoirs
    wtp_level=3.0,            # m above DEM ground: assumed clear-water level at treatment plants
    meter_snap=150.0,         # m, max distance from customer meter to a main
    # Demand calibrated to Queensland water service provider KPIs, Townsville WSA 2024-25 (CC BY 4.0,
    # data.qld.gov.au "water-and-sewerage-service-provider-qld-key-performance-indicator-data"):
    residential_ML=26236.0,    # QG 1.17a drinking water supplied: residential, ML/yr
    nonresidential_ML=11665.0,  # QG 1.18a drinking water supplied: non-residential, ML/yr
    sourced_ML=49154.6,        # QG 1.12 volume water sourced, ML/yr
    losses_ML=4393.7,          # QG 1.23 real+apparent losses, mean of 2023 (6076.6) and 2024 (2710.7), ML/yr
    nonres_meter_min_mm=32,    # meters >= this size are treated as non-residential (ASSUMPTION)
    prv_setting=40.0,         # m, downstream pressure setting of every PRV (ASSUMPTION)
    pump_wtp=(150.0, 50.0),   # (L/s, m) design point of pumps within 500 m of a treatment plant
    pump_booster=(20.0, 30.0),  # (L/s, m) design point of all other pump stations
    pump_cluster=30.0,        # m, pump points closer than this are one station
    unknown_diameter=100.0,   # mm
    diameter_1000plus=1050.0,  # mm, used for PIPE_SIZE "1000+"
    ref_year=2026,
    placeholder_years=(1920, 1950, 1970),  # CONST_DATE values treated as unknown
    unknown_age=40,
    min_length=0.1,           # m
    keep_only_sourced_components=True,
)

# Hazen-Williams C: (new C, loss per year of age, floor)
HW = {
    "PVC": (145, 0, 145), "POLY": (145, 0, 145), "POLY BURST": (145, 0, 145), "GRP": (140, 0, 140),
    "HOBAS": (140, 0, 140), "CU": (140, 0, 140),
    "AC": (130, 0.3, 100), "AC/FRC": (130, 0.3, 100),
    "DICL": (130, 0.2, 110), "MSCL": (130, 0.2, 110), "CICL": (125, 0.2, 105),
    "CI": (120, 0.6, 70), "DI": (120, 0.5, 80), "GWI": (120, 0.8, 60), "STEEL": (120, 0.6, 70),
    "MS": (120, 0.6, 70), "VI": (110, 0.3, 80),
    "RCP": (120, 0.2, 100), "CONC": (120, 0.2, 100), "GEW/VC": (110, 0, 110),
}
HW_DEFAULT = (120, 0.3, 90)

# Generic residential diurnal pattern (mean 1.0) - ASSUMPTION
PATTERN = [0.55, 0.45, 0.40, 0.40, 0.50, 0.85, 1.45, 1.70, 1.50, 1.25, 1.10, 1.05,
           1.00, 0.95, 0.95, 1.00, 1.15, 1.45, 1.60, 1.40, 1.15, 0.95, 0.80, 0.65]
PATTERN = [round(v * 24 / sum(PATTERN), 4) for v in PATTERN]
# Generic non-residential (business hours) pattern (mean 1.0) - ASSUMPTION
PATTERN_NR = [0.35, 0.3, 0.3, 0.3, 0.35, 0.5, 0.9, 1.4, 1.7, 1.75, 1.75, 1.7,
              1.6, 1.65, 1.65, 1.6, 1.45, 1.2, 0.9, 0.7, 0.55, 0.45, 0.4, 0.35]
PATTERN_NR = [round(v * 24 / sum(PATTERN_NR), 4) for v in PATTERN_NR]

LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
ATTRIBUTION = ("Townsville water network model (water-network-tracing), CC BY 4.0. Contains data (c) Townsville City "
               "Council (CC BY 4.0); (c) Commonwealth of Australia (Geoscience Australia) 2024 (CC BY 4.0); (c) State of "
               "Queensland (Department of Local Government, Water and Volunteers) (CC BY 4.0). Modified from the "
               "originals. Not endorsed by any of these organisations.")
TITLE_LINES = [
    "Townsville water distribution - approximate model traced from public GIS (not the operational network)",
    "Licence: CC BY 4.0 " + LICENSE_URL + " - see ATTRIBUTION.md. Contains data (c) Townsville City Council;",
    "(c) Commonwealth of Australia (Geoscience Australia) 2024; (c) State of Queensland (DLGWV) - all CC BY 4.0.",
    "Modified from the originals; hydraulic parameters are assumptions - see README.md. Not endorsed by the publishers.",
]

report = collections.OrderedDict()


def load(name):
    return json.load(open(os.path.join(RAW, f"{name}.geojson")))["features"]


def ms_to_year(ms):
    if ms is None:
        return None
    return (datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=ms)).year


def plen(c):
    return sum(math.dist(a, b) for a, b in zip(c, c[1:]))


class UF:
    def __init__(s, n):
        s.p = list(range(n))

    def f(s, x):
        while s.p[x] != x:
            s.p[x] = s.p[s.p[x]]
            x = s.p[x]
        return x

    def u(s, a, b):
        s.p[s.f(a)] = s.f(b)


def proj_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    q = (a[0] + t * dx, a[1] + t * dy)
    return math.hypot(p[0] - q[0], p[1] - q[1]), t, q


class SegIndex:
    CELL = 10.0

    def __init__(s, polylines):
        s.pl = polylines
        s.g = collections.defaultdict(list)
        for i, c in enumerate(polylines):
            if c is None:
                continue
            for k, (a, b) in enumerate(zip(c, c[1:])):
                for gx in range(int(min(a[0], b[0]) // s.CELL), int(max(a[0], b[0]) // s.CELL) + 1):
                    for gy in range(int(min(a[1], b[1]) // s.CELL), int(max(a[1], b[1]) // s.CELL) + 1):
                        s.g[(gx, gy)].append((i, k))

    def nearest(s, p, r, exclude=None, accept=None):
        """-> (dist, pipe, seg, t, point, chainage) of nearest pipe within r, else None."""
        best = None
        gx, gy = int(p[0] // s.CELL), int(p[1] // s.CELL)
        R = int(r // s.CELL) + 1
        seen = set()
        for X in range(gx - R, gx + R + 1):
            for Y in range(gy - R, gy + R + 1):
                for i, k in s.g.get((X, Y), ()):
                    if (i, k) in seen or i == exclude or (accept and not accept(i)):
                        continue
                    seen.add((i, k))
                    c = s.pl[i]
                    d, t, q = proj_seg(p, c[k], c[k + 1])
                    if d <= r and (best is None or d < best[0]):
                        best = (d, i, k, t, q)
        if best is None:
            return None
        d, i, k, t, q = best
        c = s.pl[i]
        ch = sum(math.dist(a, b) for a, b in zip(c[:k + 1], c[1:k + 1])) + t * math.dist(c[k], c[k + 1])
        return d, i, k, t, q, ch


def split_polylines(pipes, requests):
    """requests: list of (pipe_index, seg, t, point). Returns new pipe list (props copied, ids suffixed)."""
    by = collections.defaultdict(list)
    for i, k, t, q in requests:
        by[i].append((k, t, q))
    out = []
    for i, p in enumerate(pipes):
        if i not in by:
            out.append(p)
            continue
        c = p["coords"]
        cuts = sorted(set((k, round(t, 6), q) for k, t, q in by[i]), key=lambda x: (x[0], x[1]))
        pieces, cur = [], [c[0]]
        ci = 0
        for k, t, q in cuts:
            while ci < k:
                ci += 1
                cur.append(c[ci])
            if math.dist(cur[-1], q) < 1e-6 and len(cur) == 1:
                continue
            if math.dist(cur[-1], q) > 1e-6:
                cur.append(q)
            if len(cur) >= 2 and plen(cur) > 1e-6:
                pieces.append(cur)
            cur = [q]
        cur += c[ci + 1:]
        if len(cur) >= 2 and plen(cur) > 1e-6:
            pieces.append(cur)
        for n, pc in enumerate(pieces):
            q2 = dict(p)
            q2["coords"] = pc
            q2["id"] = f"{p['id']}_{n + 1}" if len(pieces) > 1 else p["id"]
            out.append(q2)
    return out


# ----------------------------------------------------------------------------------------------
# 1. pipes
# ----------------------------------------------------------------------------------------------
def diameter(p):
    s = (p.get("PIPE_SIZE") or "").strip()
    if s == "1000+":
        return CONFIG["diameter_1000plus"], "1000+"
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s), None
    m = re.search(r"WATER (\d+)", p.get("DESCRIPT") or "")
    if m:
        return float(m.group(1)), "from DESCRIPT"
    return CONFIG["unknown_diameter"], "unknown"


def hw_c(p):
    mat = (p.get("PIPE_MAT") or "").strip().upper()
    c0, loss, floor = HW.get(mat, HW_DEFAULT)
    y = ms_to_year(p.get("CONST_DATE"))
    age = CONFIG["unknown_age"] if (y is None or y in CONFIG["placeholder_years"] or y < 1880) \
        else max(0, CONFIG["ref_year"] - y)
    return round(max(floor, c0 - loss * age), 1)


pipes = []
skipped = collections.Counter()
for f in load("Water_Main"):
    p = f["properties"]
    if p.get("NOTINUSE") != "N":
        skipped["not in use"] += 1
        continue
    if p.get("DESCRIPT") == "WATER SCOUR PIPE":
        skipped["scour pipe"] += 1
        continue
    g = f["geometry"]
    parts = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
    for n, c in enumerate(parts):
        c = [tuple(x[:2]) for x in c]
        c = [x for j, x in enumerate(c) if j == 0 or x != c[j - 1]]
        if len(c) < 2:
            skipped["degenerate geometry"] += 1
            continue
        d, dflag = diameter(p)
        pipes.append(dict(id=f"P{p['OBJECTID']}" + (f"m{n}" if len(parts) > 1 else ""), coords=c,
                          diam=d, dflag=dflag, C=hw_c(p), mat=p.get("PIPE_MAT"), size=p.get("PIPE_SIZE"),
                          linetype=p.get("WATERLINETYPE"), asset=p.get("ASSET_NUMBER"),
                          gid=p.get("GlobalID"), closed=False))
report["pipes_in"] = len(pipes)
report["pipes_skipped"] = dict(skipped)
report["diameter_flags"] = dict(collections.Counter(p["dflag"] for p in pipes if p["dflag"]))

# ----------------------------------------------------------------------------------------------
# 2. T-junction repair: dangling endpoint within tol of another pipe's interior -> split there
# ----------------------------------------------------------------------------------------------
def endpoint_degree(pipes, tol):
    E = []
    for p in pipes:
        E += [p["coords"][0], p["coords"][-1]]
    uf = UF(len(E))
    cell = collections.defaultdict(list)
    for e, pt in enumerate(E):
        cell[(int(pt[0] // tol), int(pt[1] // tol))].append(e)
    for (gx, gy), es in cell.items():
        for X in (gx - 1, gx, gx + 1):
            for Y in (gy - 1, gy, gy + 1):
                for e in es:
                    for e2 in cell.get((X, Y), ()):
                        if e2 > e and math.dist(E[e], E[e2]) <= tol:
                            uf.u(e, e2)
    deg = collections.Counter(uf.f(e) for e in range(len(E)))
    return E, uf, deg


E, uf, deg = endpoint_degree(pipes, CONFIG["snap_tol"])
idx = SegIndex([p["coords"] for p in pipes])
reqs, moves = [], []
for e, pt in enumerate(E):
    if deg[uf.f(e)] != 1:
        continue
    i = e // 2
    hit = idx.nearest(pt, CONFIG["tjunction_tol"], exclude=i)
    if not hit:
        continue
    d, j, k, t, q, ch = hit
    L = plen(pipes[j]["coords"])
    if ch < CONFIG["tjunction_tol"] or L - ch < CONFIG["tjunction_tol"]:
        q = pipes[j]["coords"][0] if ch < L / 2 else pipes[j]["coords"][-1]  # snap to its end instead
    else:
        reqs.append((j, k, t, q))
    moves.append((i, e % 2, q))
for i, end, q in moves:
    c = pipes[i]["coords"]
    if end == 0:
        c[0] = q
    else:
        c[-1] = q
pipes = split_polylines(pipes, reqs)
report["tjunction_repairs"] = len(moves)

# ----------------------------------------------------------------------------------------------
# 3. point devices (pumps, PRVs) and structures located on the pipe network (split where needed)
# ----------------------------------------------------------------------------------------------
def cluster_points(items, r):
    """items: list of (xy, payload) -> list of (xy_of_first, [payloads])."""
    out = []
    for xy, pl in items:
        for c in out:
            if math.dist(c[0], xy) <= r:
                c[1].append(pl)
                break
        else:
            out.append([xy, [pl]])
    return out


structs = load("Network_Structure")
regs = load("Regulator")

pump_pts = [(tuple(f["geometry"]["coordinates"][:2]), ("BOOSTER_PUMP", f["properties"].get("REF_NO")))
            for f in structs if f["properties"]["DESCRIPT"] == "BOOSTER_PUMP"]
pump_pts += [(tuple(f["geometry"]["coordinates"][:2]), (f["properties"]["DESCRIPT"], f["properties"].get("REF_NO")))
             for f in regs if re.search(r"PUMP|PS\b", f["properties"]["DESCRIPT"], re.I)]
prv_pts = [(tuple(f["geometry"]["coordinates"][:2]), (f["properties"]["DESCRIPT"], f["properties"].get("REF_NO")))
           for f in regs if re.search(r"PRESSURE", f["properties"]["DESCRIPT"], re.I)
           and f["properties"].get("NOTINUSE") == "N"]
pump_sites = cluster_points(pump_pts, CONFIG["pump_cluster"])
report["pump_points"] = len(pump_pts)
report["pump_stations_after_clustering"] = len(pump_sites)
report["prv_points"] = len(prv_pts)

idx = SegIndex([p["coords"] for p in pipes])
devices, reqs = [], []
dev_unplaced = collections.Counter()
for kind, sites in (("PUMP", pump_sites), ("PRV", [[xy, [pl]] for xy, pl in prv_pts])):
    for xy, pls in sites:
        hit = idx.nearest(xy, CONFIG["device_snap"])
        if not hit:
            dev_unplaced[kind] += 1
            continue
        d, j, k, t, q, ch = hit
        L = plen(pipes[j]["coords"])
        if ch <= CONFIG["node_snap"]:
            loc = pipes[j]["coords"][0]
        elif L - ch <= CONFIG["node_snap"]:
            loc = pipes[j]["coords"][-1]
        else:
            loc = q
            reqs.append((j, k, t, q))
        devices.append(dict(kind=kind, xy=loc, src=pls))
pipes = split_polylines(pipes, reqs)
report["devices_unplaced"] = dict(dev_unplaced)

# ----------------------------------------------------------------------------------------------
# 4. junctions
# ----------------------------------------------------------------------------------------------
E, uf, deg = endpoint_degree(pipes, CONFIG["snap_tol"])
root2node, nodes = {}, []
for e, pt in enumerate(E):
    r = uf.f(e)
    if r not in root2node:
        root2node[r] = len(nodes)
        nodes.append(dict(id=f"J{len(nodes) + 1}", xy=E[r], demand=0.0, kind="junction"))
for i, p in enumerate(pipes):
    p["n1"], p["n2"] = root2node[uf.f(2 * i)], root2node[uf.f(2 * i + 1)]
    p["coords"][0], p["coords"][-1] = nodes[p["n1"]]["xy"], nodes[p["n2"]]["xy"]
pipes = [p for p in pipes if p["n1"] != p["n2"] or plen(p["coords"]) > 1.0]  # drop zero loops
# EPANET forbids links with the same start and end node (Error 222): split ring pipes at a middle vertex
rings = [p for p in pipes if p["n1"] == p["n2"]]
for p in rings:
    c = p["coords"]
    if len(c) < 3:  # straight ring cannot exist geometrically; drop
        pipes.remove(p)
        continue
    k = len(c) // 2
    nodes.append(dict(id=f"J{len(nodes) + 1}", xy=tuple(c[k]), demand=0.0, kind="junction"))
    mid = len(nodes) - 1
    q2 = dict(p, id=p["id"] + "_r2", coords=c[k:], n1=mid, n2=p["n2"])
    p["coords"], p["n2"] = c[:k + 1], mid
    pipes.append(q2)
report["ring_pipes_split"] = len(rings)

# unknown diameters: inherit the largest known diameter among adjacent pipes (repeat to propagate)
_adj = collections.defaultdict(list)
for i, p in enumerate(pipes):
    _adj[p["n1"]].append(i)
    _adj[p["n2"]].append(i)
unknown = {i for i, p in enumerate(pipes) if p["dflag"] == "unknown"}
inherited = 0
for _ in range(10):
    done = set()
    for i in unknown:
        nb = [pipes[j]["diam"] for n in (pipes[i]["n1"], pipes[i]["n2"]) for j in _adj[n] if j not in unknown]
        if nb:
            pipes[i]["diam"], pipes[i]["dflag"] = max(nb), "inherited"
            done.add(i)
    inherited += len(done)
    unknown -= done
    if not done:
        break
report["unknown_diameter_inherited"] = inherited
report["unknown_diameter_defaulted"] = len(unknown)
node_grid = collections.defaultdict(list)
for n, nd in enumerate(nodes):
    node_grid[(int(nd["xy"][0] // 1), int(nd["xy"][1] // 1))].append(n)


def node_at(xy, r=0.05):
    gx, gy = int(xy[0] // 1), int(xy[1] // 1)
    best = None
    for X in (gx - 1, gx, gx + 1):
        for Y in (gy - 1, gy, gy + 1):
            for n in node_grid.get((X, Y), ()):
                d = math.dist(nodes[n]["xy"], xy)
                if d <= r and (best is None or d < best[0]):
                    best = (d, n)
    return best[1] if best else None


# ----------------------------------------------------------------------------------------------
# 5. elevations from DEM (bilinear)
# ----------------------------------------------------------------------------------------------
with tifffile.TiffFile(DEM) as tf:
    pg = tf.pages[0]
    dem = pg.asarray().astype("float64")
    sx, sy, _ = pg.tags["ModelPixelScaleTag"].value
    _, _, _, X0, Y0, _ = pg.tags["ModelTiepointTag"].value
dem[dem < -1000] = np.nan
to_ll = pyproj.Transformer.from_crs(7855, 7844, always_xy=True)


def elev(xy):
    lon, lat = to_ll.transform(xy[0], xy[1])
    c = (lon - X0) / sx - 0.5
    r = (Y0 - lat) / sy - 0.5
    c0, r0 = int(math.floor(c)), int(math.floor(r))
    fc, fr = c - c0, r - r0
    vals, wts = [], []
    for dr, dc, w in ((0, 0, (1 - fr) * (1 - fc)), (0, 1, (1 - fr) * fc), (1, 0, fr * (1 - fc)), (1, 1, fr * fc)):
        rr, cc = r0 + dr, c0 + dc
        if 0 <= rr < dem.shape[0] and 0 <= cc < dem.shape[1] and not math.isnan(dem[rr, cc]):
            vals.append(dem[rr, cc])
            wts.append(w)
    if not vals or sum(wts) == 0:
        return None
    return sum(v * w for v, w in zip(vals, wts)) / sum(wts)


nodata_nodes = 0
for nd in nodes:
    z = elev(nd["xy"])
    if z is None:
        nodata_nodes += 1
        z = 0.0
    nd["elev"] = round(z, 2)
report["nodes_without_dem_value_set_to_0"] = nodata_nodes

# ----------------------------------------------------------------------------------------------
# 6. adjacency helpers
# ----------------------------------------------------------------------------------------------
links = []  # every link: dict(id, kind, n1, n2, ...)
for p in pipes:
    p["kind"] = "PIPE"
    p["length"] = max(CONFIG["min_length"], plen(p["coords"]))
    links.append(p)


def adjacency():
    adj = collections.defaultdict(list)
    for li, l in enumerate(links):
        adj[l["n1"]].append(li)
        adj[l["n2"]].append(li)
    return adj


def side_elevation(adj, start, blocked_link, hops=12):
    """mean ground elevation of junctions reached from `start` without crossing blocked_link."""
    seen, frontier, zs = {start}, [start], []
    for _ in range(hops):
        nxt = []
        for n in frontier:
            zs.append(nodes[n]["elev"])
            for li in adj[n]:
                if li == blocked_link:
                    continue
                l = links[li]
                m = l["n2"] if l["n1"] == n else l["n1"]
                if m not in seen:
                    seen.add(m)
                    nxt.append(m)
        frontier = nxt
    return sum(zs) / len(zs), seen


def new_node(xy, kind="junction", elev_=None, ident=None):
    nodes.append(dict(id=ident or f"J{len(nodes) + 1}", xy=xy, demand=0.0, kind=kind,
                      elev=elev_ if elev_ is not None else nodes_elev(xy)))
    return len(nodes) - 1


def nodes_elev(xy):
    z = elev(xy)
    return round(z, 2) if z is not None else 0.0


# ----------------------------------------------------------------------------------------------
# 7. sources: service reservoirs/tanks and treatment plants -> fixed-head reservoirs
# ----------------------------------------------------------------------------------------------
src_items = []
for f in structs:
    p = f["properties"]
    if p["DESCRIPT"] in ("RESERVOIR", "WATER_TANK", "TREATMENT_PLANT"):
        xy0 = tuple(f["geometry"]["coordinates"][:2])
        src_items.append((xy0, (p["DESCRIPT"], p.get("REF_NO"), p.get("OWNERSHIP"), xy0)))
# cluster treatment plants separately from storages
wtp_sites = cluster_points([x for x in src_items if x[1][0] == "TREATMENT_PLANT"], CONFIG["structure_cluster"])
res_sites = cluster_points([x for x in src_items if x[1][0] != "TREATMENT_PLANT"], CONFIG["structure_cluster"])
report["reservoir_tank_points"] = sum(1 for x in src_items if x[1][0] != "TREATMENT_PLANT")
report["reservoir_sites_after_clustering"] = len(res_sites)
report["treatment_plants"] = len(wtp_sites)
pumped_wtp = [(xy, max(nodes_elev(pl[3]) for pl in pls)) for xy, pls in wtp_sites
              if any(math.dist(xy, ps[0]) <= CONFIG["wtp_pump_radius"] for ps in pump_sites)]
report["pumped_treatment_plants_inactive"] = len(pumped_wtp)

net_idx = SegIndex([l["coords"] for l in links])
src_unplaced = []
sources = []
adj = adjacency()
for kind, sites in (("WTP", wtp_sites), ("RES", res_sites)):
    for n_site, (xy, pls) in enumerate(sites):
        hit = net_idx.nearest(xy, CONFIG["structure_link_max"])
        if not hit:
            src_unplaced.append([kind, pls[0][1], [round(v) for v in xy]])
            continue
        d, j, k, t, q, ch = hit
        l = links[j]
        attach = l["n1"] if ch <= plen(l["coords"]) / 2 else l["n2"]
        ground = max(nodes_elev(pl[3]) for pl in pls)  # highest cell of the site
        head = ground + (CONFIG["wtp_level"] if kind == "WTP" else CONFIG["reservoir_level"])
        inactive = any(math.dist(xy, wxy) <= CONFIG["wtp_pump_radius"] and
                       (kind == "WTP" or abs(ground - wz) <= CONFIG["clearwater_dz"]) for wxy, wz in pumped_wtp)
        ref = re.sub(r"[^A-Za-z0-9]", "", str(pls[0][1] or "")) or str(n_site + 1)
        rid = f"{'WTP' if kind == 'WTP' else 'RES'}_{ref}"[:31]
        while any(nd["id"] == rid for nd in nodes):
            rid = (rid + "x")[:31]
        rn = new_node(tuple(xy), kind="reservoir", elev_=round(head, 2), ident=rid)
        nodes[rn]["ground"] = ground
        nodes[rn]["src"] = pls
        nodes[rn]["inactive"] = inactive
        dmax = max([links[li]["diam"] for li in adj[attach] if links[li]["kind"] == "PIPE"] or [300])
        links.append(dict(id=f"L_{rid}"[:31], kind="PIPE", n1=rn, n2=attach, diam=dmax, C=130.0,
                          length=max(1.0, math.dist(xy, nodes[attach]["xy"])),
                          coords=[tuple(xy), nodes[attach]["xy"]], closed=inactive, mat="ASSUMED", synthetic=True,
                          cv=CONFIG["sources_outflow_only"]))
        sources.append(rn)
report["sources_unplaced"] = src_unplaced
report["inactive_sources"] = [nodes[n]["id"] for n in sources if nodes[n]["inactive"]]

# ----------------------------------------------------------------------------------------------
# 8. pumps and PRVs: insert link between the device node and one incident pipe
# ----------------------------------------------------------------------------------------------
adj = adjacency()
wtp_nodes = {n for n in sources if nodes[n]["id"].startswith("WTP")}
dev_report = collections.Counter()
for dv in devices:
    n = node_at(dv["xy"])
    if n is None:
        dev_report[dv["kind"] + " node not found"] += 1
        continue
    cand = [li for li in adj[n] if links[li]["kind"] == "PIPE" and not links[li].get("synthetic")]
    if not cand:
        dev_report[dv["kind"] + " no incident pipe"] += 1
        continue
    # evaluate each incident pipe as the "other side"
    best = None
    for li in cand:
        l = links[li]
        m = l["n2"] if l["n1"] == n else l["n1"]
        z_other, seen_other = side_elevation(adj, m, li)
        z_this, seen_this = side_elevation(adj, n, li)
        if dv["kind"] == "PUMP":
            near_wtp = any(math.dist(nodes[w]["xy"], dv["xy"]) < 500 for w in wtp_nodes)
            score = abs(z_other - z_this) + (1000 if near_wtp and (seen_this & wtp_nodes) else 0)
        else:
            score = abs(z_other - z_this)
        if best is None or score > best[0]:
            best = (score, li, m, z_other, z_this, seen_other, seen_this)
    _, li, m, z_other, z_this, seen_other, seen_this = best
    l = links[li]
    # new node n' placed 1 m along pipe l from n
    c = l["coords"] if l["n1"] == n else l["coords"][::-1]
    a, b = c[0], c[1]
    s = min(1.0, math.dist(a, b) / 2) / max(math.dist(a, b), 1e-9)
    xy2 = (a[0] + s * (b[0] - a[0]), a[1] + s * (b[1] - a[1]))
    n2 = new_node(xy2, elev_=nodes[n]["elev"])
    if l["n1"] == n:
        l["n1"] = n2
        l["coords"] = [xy2] + l["coords"][1:]
    else:
        l["n2"] = n2
        l["coords"] = l["coords"][:-1] + [xy2]
    adj = adjacency()
    if dv["kind"] == "PUMP":
        near_wtp = any(math.dist(nodes[w]["xy"], dv["xy"]) < 500 for w in wtp_nodes)
        if near_wtp and (seen_this & wtp_nodes):
            up, dn = n, n2
        elif near_wtp and (seen_other & wtp_nodes):
            up, dn = n2, n
        else:  # booster: from lower to higher terrain
            up, dn = (n, n2) if z_this <= z_other else (n2, n)
        curve = CONFIG["pump_wtp"] if near_wtp else CONFIG["pump_booster"]
        pclosed = any(math.dist(nodes[w]["xy"], dv["xy"]) < CONFIG["wtp_pump_radius"] and nodes[w]["inactive"]
                      for w in wtp_nodes)
        pid = f"PU_{re.sub(r'[^A-Za-z0-9]', '', str(dv['src'][0][1] or '')) or len(links)}"[:31]
        links.append(dict(id=pid, kind="PUMP", n1=up, n2=dn, curve=curve, coords=[nodes[up]["xy"], nodes[dn]["xy"]],
                          src=dv["src"], near_wtp=near_wtp, closed=pclosed))
        dev_report["PUMP placed"] += 1
    else:
        up, dn = (n, n2) if z_this >= z_other else (n2, n)  # PRV: high terrain -> low terrain
        vid = f"PRV_{re.sub(r'[^A-Za-z0-9]', '', str(dv['src'][0][1] or '')) or len(links)}"[:31]
        links.append(dict(id=vid, kind="PRV", n1=up, n2=dn, diam=l["diam"], setting=CONFIG["prv_setting"],
                          coords=[nodes[up]["xy"], nodes[dn]["xy"]], src=dv["src"]))
        dev_report["PRV placed"] += 1
report["devices"] = dict(dev_report)

# pressure break at active (gravity) treatment plants: raw water arrives from a higher source at
# atmospheric pressure. For each plant, close the first pipe on the shortest network path from the
# plant's node towards any higher active source (repeat until no such open path remains).
import heapq
breaks = []
for rn in sources:
    if not nodes[rn]["id"].startswith("WTP") or nodes[rn]["inactive"]:
        continue
    for _ in range(5):
        adj = adjacency()
        li0 = next(li for li in adj[rn])
        a = links[li0]["n2"] if links[li0]["n1"] == rn else links[li0]["n1"]
        dist, first, pq, hit = {a: 0.0}, {a: None}, [(0.0, a)], None
        while pq:
            dd, n = heapq.heappop(pq)
            if dd > dist[n]:
                continue
            if (nodes[n]["kind"] == "reservoir" and n != rn and not nodes[n]["inactive"]
                    and nodes[n]["elev"] > nodes[rn]["elev"] + CONFIG["raw_inflow_dz"]):
                hit = n
                break
            if nodes[n]["kind"] == "reservoir" and n != a:
                continue  # do not route through other sources
            for lj in adj[n]:
                l = links[lj]
                if l.get("closed") or lj == li0:
                    continue
                m = l["n2"] if l["n1"] == n else l["n1"]
                nd_ = dd + l.get("length", 1.0)
                if nd_ < dist.get(m, 1e18):
                    dist[m] = nd_
                    first[m] = lj if n == a else first[n]
                    heapq.heappush(pq, (nd_, m))
        if hit is None:
            break
        lf = links[first[hit]]
        if lf["kind"] != "PIPE":
            break
        lf["closed"] = True
        breaks.append([nodes[rn]["id"], lf["id"], nodes[hit]["id"], round(dist[hit] / 1000, 1)])
report["wtp_pressure_breaks"] = breaks

# ----------------------------------------------------------------------------------------------
# 9. normally-closed system valves -> close the pipe they sit on
# ----------------------------------------------------------------------------------------------
pipe_ids = [li for li, l in enumerate(links) if l["kind"] == "PIPE" and not l.get("synthetic")]
net_idx = SegIndex([links[li]["coords"] for li in pipe_ids])
adj = adjacency()
vstat = collections.Counter()
for f in load("System_Valve"):
    p = f["properties"]
    if p.get("NOTINUSE") != "N" or not f["geometry"]:
        continue
    if not (p.get("NORMALPOSITION") == 0 or p.get("DESCRIPT") == "CLOSED_VALVE"):
        continue
    vstat["closed valves"] += 1
    xy = tuple(f["geometry"]["coordinates"][:2])
    hit = net_idx.nearest(xy, CONFIG["valve_snap"])
    if not hit:
        vstat["not on a main (ignored)"] += 1
        continue
    d, jj, k, t, q, ch = hit
    li = pipe_ids[jj]
    L = plen(links[li]["coords"])
    if CONFIG["node_snap"] < ch < L - CONFIG["node_snap"]:
        links[li]["closed"] = True
        vstat["closed pipe (valve mid-pipe)"] += 1
    else:
        n = links[li]["n1"] if ch <= CONFIG["node_snap"] else links[li]["n2"]
        cand = [x for x in adj[n] if links[x]["kind"] == "PIPE" and not links[x].get("synthetic")]
        x = min(cand, key=lambda x: (links[x]["diam"], links[x]["length"]))
        links[x]["closed"] = True
        vstat["closed smallest pipe at node (valve at junction)"] += 1
report["closed_valves"] = dict(vstat)

# ----------------------------------------------------------------------------------------------
# 9b. pressure-zone separation (inferred): sources whose heads differ by more than zone_dz must not
#     share an open path (the GIS lacks many zone-boundary valves). Close one pipe on the path where
#     the ground crosses the middle of the band in which either zone could serve it.
# ----------------------------------------------------------------------------------------------
def zone_separation():
    import heapq
    act = sorted([n for n in sources if not nodes[n]["inactive"]], key=lambda n: -nodes[n]["elev"])
    closed_here = []
    for _ in range(3000):
        adj_ = adjacency()
        found = False
        for H in act:
            hH = nodes[H]["elev"]
            dist, prev, pq, hit = {H: 0.0}, {H: None}, [(0.0, H)], None
            while pq:
                dd, n = heapq.heappop(pq)
                if dd > dist[n]:
                    continue
                if n != H and nodes[n]["kind"] == "reservoir":
                    if not nodes[n]["inactive"] and hH - nodes[n]["elev"] > CONFIG["zone_dz"]:
                        hit = n
                        break
                    continue
                for lj in adj_[n]:
                    l = links[lj]
                    if l.get("closed") or l["kind"] == "PRV":
                        continue
                    m = l["n2"] if l["n1"] == n else l["n1"]
                    if l["kind"] == "PUMP" and l["n1"] != n:
                        continue
                    if l.get("cv") and l["n1"] != n and nodes[m]["kind"] != "reservoir":
                        continue
                    nd_ = dd + l.get("length", 1.0)
                    if nd_ < dist.get(m, 1e18):
                        dist[m], prev[m] = nd_, (n, lj)
                        heapq.heappush(pq, (nd_, m))
            if hit is None:
                continue
            path = []  # links from H to hit
            n = hit
            while prev[n]:
                n0, lj = prev[n]
                path.append(lj)
                n = n0
            path.reverse()
            hL = nodes[hit]["elev"]
            z_cut = ((hH - CONFIG["zone_pmax"]) + (hL - CONFIG["zone_pmin"])) / 2
            cand = [lj for lj in path if links[lj]["kind"] == "PIPE" and not links[lj].get("synthetic")]
            if not cand:
                continue
            pick, n = cand[-1], H
            for lj in path:
                l = links[lj]
                m = l["n2"] if l["n1"] == n else l["n1"]
                if lj in cand and nodes[m]["elev"] < z_cut:
                    pick = lj
                    break
                n = m
            # orientation along the path: H side (u) -> low side (m)
            u = H
            for lj in path:
                l = links[lj]
                m = l["n2"] if l["n1"] == u else l["n1"]
                if lj == pick:
                    break
                u = m
            l = links[pick]
            if CONFIG["zone_boundary_as_prv"]:
                xm = nodes[m]["xy"]
                xa = (xm[0] + 0.5, xm[1])
                na = new_node(xa, elev_=nodes[m]["elev"])
                nb = new_node((xm[0] + 1.0, xm[1]), elev_=nodes[m]["elev"])
                if l["n1"] == m:
                    l["n1"] = na
                    l["coords"] = [xa] + l["coords"][1:]
                else:
                    l["n2"] = na
                    l["coords"] = l["coords"][:-1] + [xa]
                hset = hL - CONFIG["zone_prv_offset"]
                links.append(dict(id=f"ZPRV_{len(closed_here) + 1}", kind="PRV", n1=na, n2=nb, diam=l["diam"],
                                  setting=round(max(1.0, hset - nodes[m]["elev"]), 2), coords=[xa, nodes[nb]["xy"]],
                                  src=[("INFERRED_ZONE_BOUNDARY", None)], inferred=True))
                links.append(dict(id=f"ZL_{len(closed_here) + 1}", kind="PIPE", n1=nb, n2=m, diam=l["diam"], C=l["C"],
                                  length=1.0, coords=[nodes[nb]["xy"], xm], closed=False, mat="ASSUMED", synthetic=True))
            else:
                l["closed"] = True
            closed_here.append([nodes[H]["id"], nodes[hit]["id"], l["id"], round(z_cut, 1)])
            found = True
            break
        if not found:
            break
    return closed_here


report["zone_separation_closures"] = zone_separation() if CONFIG["infer_zone_boundaries"] else []


# ----------------------------------------------------------------------------------------------
# 9c. no orphaned pockets: junctions cut off from every active source by closed pipes (mostly
#     dead-end stubs where the "smallest pipe at the valve's junction" guess was wrong) get the
#     closed pipe that links them back to the supplied network reopened.
# ----------------------------------------------------------------------------------------------
def reconnect_orphans():
    reopened = []
    for _ in range(1000):
        adj_ = adjacency()
        reach = set()
        stack = [n for n in sources if not nodes[n]["inactive"]]
        reach.update(stack)
        while stack:
            n = stack.pop()
            for lj in adj_[n]:
                l = links[lj]
                if l.get("closed"):
                    continue
                m = l["n2"] if l["n1"] == n else l["n1"]
                if m not in reach:
                    reach.add(m)
                    stack.append(m)
        cand = [lj for lj, l in enumerate(links) if l["kind"] == "PIPE" and l.get("closed") and not l.get("synthetic")
                and ((l["n1"] in reach) != (l["n2"] in reach))]
        if not cand:
            break
        # only reconnect sides that actually belong to the network (both ends are in a sourced component)
        lj = cand[0]
        links[lj]["closed"] = False
        reopened.append(links[lj]["id"])
    return reopened


report["closed_pipes_reopened_to_avoid_orphans"] = reconnect_orphans()

# ----------------------------------------------------------------------------------------------
# 10. keep components that contain a source
# ----------------------------------------------------------------------------------------------
u = UF(len(nodes))
for l in links:
    u.u(l["n1"], l["n2"])
src_roots = {u.f(n) for n in sources}
comp_km = collections.defaultdict(float)
for l in links:
    if l["kind"] == "PIPE":
        comp_km[u.f(l["n1"])] += l["length"] / 1000
if CONFIG["keep_only_sourced_components"]:
    keep_node = [u.f(n) in src_roots for n in range(len(nodes))]
else:
    keep_node = [True] * len(nodes)
dropped = sorted(((round(km, 2), r) for r, km in comp_km.items() if r not in src_roots), reverse=True)
report["components_total"] = len(comp_km)
report["components_kept"] = len([r for r in comp_km if r in src_roots])
report["dropped_components_km_top10"] = [d[0] for d in dropped[:10]]
report["dropped_km_total"] = round(sum(d[0] for d in dropped), 1)

# ----------------------------------------------------------------------------------------------
# 11. demands from customer meters -> end nodes of nearest kept pipe (split by position)
# ----------------------------------------------------------------------------------------------
ML_TO_LPS = 1e6 / (365 * 86400)
kept_pipes = [li for li, l in enumerate(links) if l["kind"] == "PIPE" and not l.get("synthetic") and keep_node[l["n1"]]]
net_idx = SegIndex([links[li]["coords"] for li in kept_pipes])
mstat = collections.Counter()
alloc = []  # (n1, n2, w, class)
for f in load("Meter"):
    p = f["properties"]
    if p.get("NOTINUSE") != "N" or p.get("DESCRIPT") != "WATER_METER" or not f["geometry"]:
        mstat["skipped (flow meter / not in use)"] += 1
        continue
    hit = net_idx.nearest(tuple(f["geometry"]["coordinates"][:2]), CONFIG["meter_snap"])
    if not hit:
        mstat["no kept main within snap distance"] += 1
        continue
    d, jj, k, t, q, ch = hit
    l = links[kept_pipes[jj]]
    cls = "NR" if (p.get("METERSIZE") or 0) >= CONFIG["nonres_meter_min_mm"] else "RES"
    alloc.append((l["n1"], l["n2"], ch / max(plen(l["coords"]), 1e-9), cls))
    mstat[f"allocated {cls}"] += 1
# unbilled authorised use (sourced - billed - losses) is scaled pro rata onto customer demand
billed = CONFIG["residential_ML"] + CONFIG["nonresidential_ML"]
other = max(0.0, CONFIG["sourced_ML"] - billed - CONFIG["losses_ML"])
scale = (billed + other) / billed
q_cls = {"RES": CONFIG["residential_ML"] * scale * ML_TO_LPS / max(1, mstat["allocated RES"]),
         "NR": CONFIG["nonresidential_ML"] * scale * ML_TO_LPS / max(1, mstat["allocated NR"])}
for nd in nodes:
    nd["dem"] = {"RES": 0.0, "NR": 0.0, "LOSS": 0.0}
for n1, n2, w_, cls in alloc:
    nodes[n1]["dem"][cls] += q_cls[cls] * (1 - w_)
    nodes[n2]["dem"][cls] += q_cls[cls] * w_
# losses: uniform per metre of kept main, half to each end node
loss_total = CONFIG["losses_ML"] * ML_TO_LPS
km_kept = sum(links[li]["length"] for li in kept_pipes)
for li in kept_pipes:
    l = links[li]
    qd = loss_total * l["length"] / km_kept
    nodes[l["n1"]]["dem"]["LOSS"] += qd / 2
    nodes[l["n2"]]["dem"]["LOSS"] += qd / 2
for nd in nodes:
    nd["demand"] = sum(nd["dem"].values())
report["meters"] = dict(mstat)
report["demand_Lps"] = dict(residential_per_meter=round(q_cls["RES"], 5), nonres_per_meter=round(q_cls["NR"], 4),
                            unbilled_authorised_scale=round(scale, 3), losses_total=round(loss_total, 1),
                            losses_L_per_km_per_s=round(loss_total / (km_kept / 1000), 4))
report["total_base_demand_Lps"] = round(sum(nd["demand"] for nd in nodes if nd["kind"] == "junction"), 1)

# ----------------------------------------------------------------------------------------------
# 12. write INP + GeoJSON
# ----------------------------------------------------------------------------------------------
os.makedirs(OUT, exist_ok=True)
K = [n for n in range(len(nodes)) if keep_node[n]]
KL = [l for l in links if keep_node[l["n1"]] and keep_node[l["n2"]]]
used = {l["n1"] for l in KL} | {l["n2"] for l in KL}
K = [n for n in K if n in used]
NID = lambda n: nodes[n]["id"]

# make link ids unique
seen_ids = collections.Counter()
for l in KL:
    seen_ids[l["id"]] += 1
    if seen_ids[l["id"]] > 1:
        l["id"] = f"{l['id'][:27]}_{seen_ids[l['id']]}"

def write_inp(path, prv_open=False):
    L = []
    w = L.append
    w("[TITLE]")
    for line in TITLE_LINES:
        w(line)
    w("")
    w("[JUNCTIONS]")
    w(";ID\tElev\tDemand\tPattern")
    for n in K:
        nd = nodes[n]
        if nd["kind"] == "junction":
            w(f"{nd['id']}\t{nd['elev']:.2f}\t0")
    w("")
    w("[RESERVOIRS]")
    w(";ID\tHead\tPattern\t;ground elev, source")
    for n in K:
        nd = nodes[n]
        if nd["kind"] == "reservoir":
            w(f"{nd['id']}\t{nd['elev']:.2f}\t\t;ground {nd['ground']:.1f} {nd['src'][0][0]} x{len(nd['src'])}"
          + (" INACTIVE (link closed)" if nd.get("inactive") else ""))
    w("")
    w("[TANKS]")
    w("")
    w("[PIPES]")
    w(";ID\tNode1\tNode2\tLength\tDiameter\tRoughness\tMinorLoss\tStatus\t;material")
    for l in KL:
        if l["kind"] == "PIPE":
            w(f"{l['id']}\t{NID(l['n1'])}\t{NID(l['n2'])}\t{l['length']:.2f}\t{l['diam']:.0f}\t{l['C']}\t0\t"
              f"{'CV' if l.get('cv') else ('Closed' if l['closed'] else 'Open')}\t;{l.get('mat')}")
    w("")
    w("[PUMPS]")
    w(";ID\tNode1\tNode2\tParameters")
    for l in KL:
        if l["kind"] == "PUMP":
            w(f"{l['id']}\t{NID(l['n1'])}\t{NID(l['n2'])}\tHEAD C_{l['id']}")
    w("")
    w("[VALVES]")
    w(";ID\tNode1\tNode2\tDiameter\tType\tSetting\tMinorLoss")
    for l in KL:
        if l["kind"] == "PRV":
            if prv_open:
                w(f"{l['id']}\t{NID(l['n1'])}\t{NID(l['n2'])}\t{l['diam']:.0f}\tTCV\t0\t0")
            else:
                w(f"{l['id']}\t{NID(l['n1'])}\t{NID(l['n2'])}\t{l['diam']:.0f}\tPRV\t{l['setting']}\t0")
    w("")
    w("[STATUS]")
    w(";pumps of pumped treatment plants (not modelled as sources) start closed")
    for l in KL:
        if l["kind"] == "PUMP" and l.get("closed"):
            w(f"{l['id']}\tClosed")
    w("")
    w("[CURVES]")
    for l in KL:
        if l["kind"] == "PUMP":
            w(f";PUMP: assumed single-point curve")
            w(f"C_{l['id']}\t{l['curve'][0]}\t{l['curve'][1]}")
    w("")
    w("[DEMANDS]")
    w(";Junction\tDemand\tPattern\tCategory")
    for n in K:
        nd = nodes[n]
        if nd["kind"] != "junction":
            continue
        for cat, pat in (("RES", "DIURNAL"), ("NR", "NONRES"), ("LOSS", "FLAT")):
            if nd["dem"][cat] > 0:
                w(f"{nd['id']}\t{nd['dem'][cat]:.6f}\t{pat}\t;{cat}")
    w("")
    w("[PATTERNS]")
    w(";assumed generic residential diurnal pattern")
    for i in range(0, 24, 6):
        w("DIURNAL\t" + "\t".join(str(v) for v in PATTERN[i:i + 6]))
    w(";assumed generic non-residential (business hours) pattern")
    for i in range(0, 24, 6):
        w("NONRES\t" + "\t".join(str(v) for v in PATTERN_NR[i:i + 6]))
    w(";losses: constant")
    w("FLAT\t1.0")
    w("")
    w("[OPTIONS]")
    for k, v in (("Units", "LPS"), ("Headloss", "H-W"), ("Trials", 200), ("Accuracy", 0.001),
                 ("Unbalanced", "Continue 10"), ("Demand Multiplier", 1.0), ("Pattern", "DIURNAL")):
        w(f"{k}\t{v}")
    w("")
    w("[TIMES]")
    for k, v in (("Duration", "24:00"), ("Hydraulic Timestep", "1:00"), ("Pattern Timestep", "1:00"),
                 ("Report Timestep", "1:00"), ("Report Start", "0:00")):
        w(f"{k}\t{v}")
    w("")
    w("[REPORT]")
    w("Status\tNo")
    w("Summary\tNo")
    w("")
    w("[COORDINATES]")
    w(";EPSG:7855 GDA2020 / MGA zone 55")
    for n in K:
        w(f"{nodes[n]['id']}\t{nodes[n]['xy'][0]:.3f}\t{nodes[n]['xy'][1]:.3f}")
    w("")
    w("[VERTICES]")
    for l in KL:
        if l["kind"] == "PIPE":
            for x, y in l["coords"][1:-1]:
                w(f"{l['id']}\t{x:.3f}\t{y:.3f}")
    w("")
    w("[END]")
    open(path, "w").write("\n".join(L) + "\n")


if CONFIG["orient_prvs_by_flow"] and any(l["kind"] == "PRV" for l in KL):
    import wntr  # pre-solve with every PRV wide open; orient each PRV along its open-flow direction
    tmp = os.path.join(OUT, "_prv_presolve.inp")
    write_inp(tmp, prv_open=True)
    wn0 = wntr.network.WaterNetworkModel(tmp)
    wn0.options.time.duration = 0
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        q0 = wntr.sim.WNTRSimulator(wn0).run_sim().link["flowrate"].iloc[0]
    os.remove(tmp)
    flipped = 0
    for l in KL:
        if l["kind"] == "PRV" and q0[l["id"]] < -1e-6:
            l["n1"], l["n2"] = l["n2"], l["n1"]
            l["coords"] = l["coords"][::-1]
            flipped += 1
    report["prvs_flipped_by_presolve"] = flipped
write_inp(os.path.join(OUT, "townsville.inp"))

crs = {"type": "name", "properties": {"name": "EPSG:7855"}}
META = {"name": "Townsville water network model (approximate)", "license": LICENSE_URL, "attribution": ATTRIBUTION,
        "note": "Adapted material; not the operational network. See ATTRIBUTION.md and README.md."}
json.dump({"type": "FeatureCollection", "crs": crs, **META, "features": [
    {"type": "Feature", "geometry": {"type": "Point", "coordinates": list(nodes[n]["xy"])},
     "properties": {"id": nodes[n]["id"], "kind": nodes[n]["kind"], "elev_or_head": nodes[n]["elev"],
                    "base_demand_Lps": round(nodes[n]["demand"], 5)}} for n in K]},
    open(os.path.join(OUT, "townsville_nodes.geojson"), "w"))
json.dump({"type": "FeatureCollection", "crs": crs, **META, "features": [
    {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [list(c) for c in l["coords"]]},
     "properties": {"id": l["id"], "kind": l["kind"], "from": NID(l["n1"]), "to": NID(l["n2"]),
                    "diameter_mm": l.get("diam"), "hw_c": l.get("C"), "material": l.get("mat"),
                    "closed": l.get("closed", False), "synthetic": l.get("synthetic", False),
                    "asset_number": l.get("asset"), "globalid": l.get("gid")}} for l in KL]},
    open(os.path.join(OUT, "townsville_links.geojson"), "w"))

report["model"] = dict(
    junctions=sum(1 for n in K if nodes[n]["kind"] == "junction"),
    reservoirs=sum(1 for n in K if nodes[n]["kind"] == "reservoir"),
    pipes=sum(1 for l in KL if l["kind"] == "PIPE"),
    closed_pipes=sum(1 for l in KL if l["kind"] == "PIPE" and l["closed"]),
    pumps=sum(1 for l in KL if l["kind"] == "PUMP"),
    prvs=sum(1 for l in KL if l["kind"] == "PRV"),
    pipe_km=round(sum(l["length"] for l in KL if l["kind"] == "PIPE" and not l.get("synthetic")) / 1000, 1),
    base_demand_Lps=round(sum(nodes[n]["demand"] for n in K if nodes[n]["kind"] == "junction"), 1),
)
report["config"] = CONFIG
json.dump(report, open(os.path.join(OUT, "townsville_build_report.json"), "w"), indent=1, default=str)
print(json.dumps(report, indent=1, default=str))
