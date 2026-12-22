"""EPANET .inp and GeoJSON writers."""
import json


def pipe_status(l):
    """[PIPES] status of pipe `l`. A closed pipe is Closed even if it carries a check valve (an inactive source's
    outflow-only link): EPANET would otherwise write it as an open CV pipe."""
    if l.get("closed"):
        return "Closed"
    return "CV" if l.get("cv") else "Open"


def write_inp(b, path, prv_open=False, title=None, energy=None, damp_limit=None):
    """Write builder `b` as an EPANET 2.2 input file. prv_open=True writes PRVs as open TCVs (pre-solve). energy: price,
    hourly tariff and pump efficiency (the `[opt.energy]` table) for an [ENERGY] section. damp_limit: EPANET's DAMPLIMIT (accuracy below which it damps
    flow changes and checks PRV and pump status)."""
    nodes, K, KL, out = b.nodes, b.K, b.KL, b.city.output
    pat = b.city.patterns
    NID = lambda n: nodes[n]["id"]  # noqa: E731
    L = []
    w = L.append
    w("[TITLE]")
    for line in out["title_lines"]:
        w(line)
    if title:
        w(title)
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
        if nd["kind"] == "reservoir" and "tank" not in nd:
            w(f"{nd['id']}\t{nd['elev']:.2f}\t\t;ground {nd['ground']:.1f} {nd['src'][0][0]} x{len(nd['src'])}"
              + (" INACTIVE (link closed)" if nd.get("inactive") else ""))
    w("")
    w("[TANKS]")
    tanks = [nodes[n] for n in K if "tank" in nodes[n]]
    if tanks:
        w(";ID\tFloor\tInitLevel\tMinLevel\tMaxLevel\tDiameter\tMinVol\t;source (sizes assumed, see README)")
    for nd in tanks:
        t = nd["tank"]
        w(f"{nd['id']}\t{t['floor']:.2f}\t{t['init']:.2f}\t0\t{t['depth']:.2f}\t{t['diam']:.2f}\t0\t;{nd['src'][0][0]}")
    w("")
    w("[PIPES]")
    w(";ID\tNode1\tNode2\tLength\tDiameter\tRoughness\tMinorLoss\tStatus\t;material")
    for l in KL:
        if l["kind"] == "PIPE":
            w(f"{l['id']}\t{NID(l['n1'])}\t{NID(l['n2'])}\t{l['length']:.2f}\t{l['diam']:.0f}\t{l['C']}\t0\t"
              f"{pipe_status(l)}\t;{l.get('mat')}")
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
        if l["kind"] in ("PUMP", "PRV") and l.get("closed"):
            w(f"{l['id']}\tClosed")
    w("")
    if tanks:
        w("[CONTROLS]")
        for nd in tanks:
            t = nd["tank"]
            w(f"LINK {t['pump']} OPEN IF NODE {nd['id']} BELOW {t['on']:.2f}")
            w(f"LINK {t['pump']} CLOSED IF NODE {nd['id']} ABOVE {t['off']:.2f}")
        w("")
    w("[CURVES]")
    for l in KL:
        if l["kind"] == "PUMP":
            if l.get("points"):
                w(";PUMP: assumed three-point curve")
                for q, h in l["points"]:
                    w(f"C_{l['id']}\t{q}\t{h}")
            else:
                w(";PUMP: assumed single-point curve")
                w(f"C_{l['id']}\t{l['curve'][0]}\t{l['curve'][1]}")
            if energy:
                w(";EFFICIENCY: assumed")
                for part, eff in energy["efficiency"]:  # share of the design flow, %
                    w(f"E_{l['id']}\t{round(part * l['curve'][0], 2)}\t{eff}")
    w("")
    w("[DEMANDS]")
    w(";Junction\tDemand\tPattern\tCategory")
    for n in K:
        nd = nodes[n]
        if nd["kind"] != "junction":
            continue
        for cat, p in (("RES", "DIURNAL"), ("NR", "NONRES"), ("LOSS", "FLAT")):
            if nd["dem"][cat] > 0:
                w(f"{nd['id']}\t{nd['dem'][cat]:.6f}\t{p}\t;{cat}")
    w("")
    w("[PATTERNS]")
    w(";assumed generic residential diurnal pattern")
    for i in range(0, 24, 6):
        w("DIURNAL\t" + "\t".join(str(v) for v in pat["residential"][i:i + 6]))
    w(";assumed generic non-residential (business hours) pattern")
    for i in range(0, 24, 6):
        w("NONRES\t" + "\t".join(str(v) for v in pat["nonresidential"][i:i + 6]))
    w(";losses: constant")
    w("FLAT\t1.0")
    if energy:
        w(";assumed time-of-use electricity tariff, multiplies the price")
        for i in range(0, 24, 6):
            w("TARIFF\t" + "\t".join(str(v) for v in energy["tariff"][i:i + 6]))
        w("")
        w("[ENERGY]")
        w(f"Global Efficiency\t{max(e for _, e in energy['efficiency'])}")
        w(f"Global Price\t{energy['price']}")
        w("Global Pattern\tTARIFF")
        for l in KL:
            if l["kind"] == "PUMP":
                w(f"Pump\t{l['id']}\tEfficiency\tE_{l['id']}")
    w("")
    w("[OPTIONS]")
    accuracy = 0.0001 if tanks else 0.001  # relative to the total flow: 0.001 leaves L/s of error on a small fill pump
    for k, v in (("Units", "LPS"), ("Headloss", "H-W"), ("Trials", 200), ("Accuracy", accuracy),
                 ("Unbalanced", "Continue 10"), ("Demand Multiplier", 1.0), ("Pattern", "DIURNAL")):
        w(f"{k}\t{v}")
    if damp_limit:
        w(f"Damplimit\t{damp_limit}")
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
    w(";" + b.city.crs_label)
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
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")


def write_geojson(b, nodes_path, links_path):
    nodes, K, KL, out = b.nodes, b.K, b.KL, b.city.output
    NID = lambda n: nodes[n]["id"]  # noqa: E731
    crs = {"type": "name", "properties": {"name": f"EPSG:{b.city.epsg}"}}
    meta = {"name": out["name"], "license": out["license"], "attribution": out["attribution"], "note": out["note"]}
    with open(nodes_path, "w") as f:
        json.dump({"type": "FeatureCollection", "crs": crs, **meta, "features": [
            {"type": "Feature", "geometry": {"type": "Point", "coordinates": list(nodes[n]["xy"])},
             "properties": {"id": nodes[n]["id"], "kind": nodes[n]["kind"], "elev_or_head": nodes[n]["elev"],
                            "base_demand_Lps": round(nodes[n]["demand"], 5),
                           **({"zone": nodes[n]["band_zone"]} if "band_zone" in nodes[n] else {})}} for n in K]}, f)
    with open(links_path, "w") as f:
        json.dump({"type": "FeatureCollection", "crs": crs, **meta, "features": [
            {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [list(c) for c in l["coords"]]},
             "properties": {"id": l["id"], "kind": l["kind"], "from": NID(l["n1"]), "to": NID(l["n2"]),
                            "diameter_mm": l.get("diam"), "hw_c": l.get("C"), "material": l.get("mat"),
                            "closed": l.get("closed", False), "synthetic": l.get("synthetic", False),
                            "asset_number": l.get("asset"), "globalid": l.get("gid")}} for l in KL]}, f)
