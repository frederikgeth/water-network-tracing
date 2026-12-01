"""Townsville City Council water GIS (ArcGIS feature services, EPSG:7855) -> wntrace.schema.CityInput."""
import collections
import datetime
import json
import re

from wntrace.schema import CityInput


def _load(city, name):
    with open(city.data_dir / "raw" / f"{name}.geojson") as f:
        return json.load(f)["features"]


def _year(ms, placeholders):
    if ms is None:
        return None
    y = (datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=ms)).year
    return None if (y in placeholders or y < 1880) else y


def _diameter(p, C):
    s = (p.get("PIPE_SIZE") or "").strip()
    if s == "1000+":
        return C["diameter_1000plus"], "1000+"
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s), None
    m = re.search(r"WATER (\d+)", p.get("DESCRIPT") or "")
    if m:
        return float(m.group(1)), "from DESCRIPT"
    return C["unknown_diameter"], "unknown"


def hydrants(city):
    """Active hydrant points (fire-flow check)."""
    return [tuple(f["geometry"]["coordinates"][:2]) for f in _load(city, "Hydrant")
            if f["properties"].get("NOTINUSE") == "N" and f["geometry"]]


def load(city):
    C = city.build
    placeholders = set(C["placeholder_years"])

    pipes, skipped = [], collections.Counter()
    for f in _load(city, "Water_Main"):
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
            d, dflag = _diameter(p, C)
            pipes.append(dict(id=f"P{p['OBJECTID']}" + (f"m{n}" if len(parts) > 1 else ""), coords=c,
                              diam=d, dflag=dflag, mat=p.get("PIPE_MAT"),
                              year=_year(p.get("CONST_DATE"), placeholders),
                              asset=p.get("ASSET_NUMBER"), gid=p.get("GlobalID")))

    structs = _load(city, "Network_Structure")
    regs = _load(city, "Regulator")
    xy = lambda f: tuple(f["geometry"]["coordinates"][:2])  # noqa: E731
    pumps = [(xy(f), ("BOOSTER_PUMP", f["properties"].get("REF_NO")))
             for f in structs if f["properties"]["DESCRIPT"] == "BOOSTER_PUMP"]
    pumps += [(xy(f), (f["properties"]["DESCRIPT"], f["properties"].get("REF_NO")))
              for f in regs if re.search(r"PUMP|PS\b", f["properties"]["DESCRIPT"], re.I)]
    prvs = [(xy(f), (f["properties"]["DESCRIPT"], f["properties"].get("REF_NO")))
            for f in regs if re.search(r"PRESSURE", f["properties"]["DESCRIPT"], re.I)
            and f["properties"].get("NOTINUSE") == "N"]
    sources = []
    for f in structs:
        p = f["properties"]
        if p["DESCRIPT"] in ("RESERVOIR", "WATER_TANK", "TREATMENT_PLANT"):
            kind = "WTP" if p["DESCRIPT"] == "TREATMENT_PLANT" else "RES"
            sources.append((xy(f), kind, (p["DESCRIPT"], p.get("REF_NO"), p.get("OWNERSHIP"))))

    closed_valves = []
    for f in _load(city, "System_Valve"):
        p = f["properties"]
        if p.get("NOTINUSE") != "N" or not f["geometry"]:
            continue
        if p.get("NORMALPOSITION") == 0 or p.get("DESCRIPT") == "CLOSED_VALVE":
            closed_valves.append(xy(f))

    customers = []
    for f in _load(city, "Meter"):
        p = f["properties"]
        if p.get("NOTINUSE") != "N" or p.get("DESCRIPT") != "WATER_METER" or not f["geometry"]:
            customers.append(dict(skip="skipped (flow meter / not in use)"))
            continue
        cls = "NR" if (p.get("METERSIZE") or 0) >= C["nonres_meter_min_mm"] else "RES"
        customers.append(dict(xy=xy(f), cls=cls))

    return CityInput(pipes=pipes, pipes_skipped=dict(skipped), pumps=pumps, prvs=prvs, sources=sources,
                     closed_valves=closed_valves, customers=customers, hydrants=hydrants(city))
