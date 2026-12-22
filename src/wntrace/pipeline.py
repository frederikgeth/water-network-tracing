"""Build a city's model end to end: adapter -> Builder -> PRV pre-solve -> .inp, GeoJSON, build report."""
import json
import math
import os
import warnings

from .build import Builder
from .elevation import DEM
from .optimise import build_variant
from .structure import Net, reachable, structural_checks, unfeedable_pockets
from .write import write_geojson, write_inp


def orient_prvs_by_flow(b):
    """Pre-solve with every PRV wide open; orient each PRV along its open-flow direction."""
    import wntr
    tmp = b.city.out_dir / "_prv_presolve.inp"
    write_inp(b, tmp, prv_open=True)
    wn0 = wntr.network.WaterNetworkModel(str(tmp))
    wn0.options.time.duration = 0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        q0 = wntr.sim.WNTRSimulator(wn0).run_sim().link["flowrate"].iloc[0]
    os.remove(tmp)
    flipped = 0
    for l in b.KL:
        if l["kind"] == "PRV" and q0[l["id"]] < -1e-6:
            l["n1"], l["n2"] = l["n2"], l["n1"]
            l["coords"] = l["coords"][::-1]
            flipped += 1
    return flipped


def replace_stub_prvs(b, max_nodes, C=140):
    """Replace PRVs that border a dead pocket by short open pipes.

    A dead pocket is a set of nodes joined by open pipes, with no source and no other PRV or pump, of at most
    `max_nodes` nodes (usually a stub left where the GIS breaks a main at the valve). Such a PRV carries no
    through-flow, and EPANET flips its status every trial and never balances.
    """
    nodes, KL = b.nodes, b.KL
    parent = list(range(len(nodes)))

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n
    for l in KL:
        if l["kind"] == "PIPE" and not l.get("closed"):
            parent[find(l["n1"])] = find(l["n2"])
    size, ndev = {}, {}
    for n in range(len(nodes)):
        size[find(n)] = size.get(find(n), 0) + 1
    src = {find(n) for n in b.sources if not nodes[n].get("inactive")}
    for l in KL:
        if l["kind"] in ("PRV", "PUMP"):
            for r in {find(l["n1"]), find(l["n2"])}:
                ndev[r] = ndev.get(r, 0) + 1
    replaced = []
    for l in KL:
        if l["kind"] == "PRV" and any(r not in src and ndev[r] == 1 and size[r] <= max_nodes
                                      for r in (find(l["n1"]), find(l["n2"]))):
            l.update(kind="PIPE", length=1.0, C=C, closed=False, mat="PRV (stub, replaced)", synthetic=True)
            replaced.append(l["id"])
    return replaced


def require_feedable(b, keep_fragments=False):
    """Fail the build if a junction with demand has no path from a source: no solution of the network exists then.

    keep_fragments (`keep_only_sourced_components = false`): pockets that no device points out of are pipe fragments
    the city chose to keep without a source; they are returned instead of failing the build.
    """
    bad = [p for p in unfeedable_pockets(Net.from_builder(b)) if p["demand_Lps"] > 0]
    kept = [p for p in bad if keep_fragments and not p["outbound_devices"]]
    bad = [p for p in bad if p not in kept]
    if bad:
        hint = ". flip_devices_into_dead_pockets (README.md) reverses outbound devices" \
            if any(p["outbound_devices"] for p in bad) else ""
        raise ValueError("demand that no source can feed: " + "; ".join(
            f"{p['demand_Lps']} L/s at {', '.join(p['nodes'][:5])}{' ...' if len(p['nodes']) > 5 else ''} "
            f"(outbound devices: {', '.join(p['outbound_devices']) or 'none'})" for p in bad[:10])
            + hint + ".")
    return kept


def flip_devices_into_dead_pockets(b, rounds=5):
    """Reverse PRVs and pumps that point out of a pocket no source can reach.

    Water can reach a node from a source along open pipes (check-valve pipes one way) and along PRVs and pumps in
    their direction only. A pocket that no source reaches, whose links to the rest of the network are only outbound
    devices, has those devices the wrong way round (it can be supplied only through them). Returns flipped ids.
    """
    nodes, KL = b.nodes, b.KL
    flipped = []
    for _ in range(rounds):
        reach = reachable(KL, [n for n in b.sources if not nodes[n].get("inactive")])
        now = [l for l in KL if l["kind"] in ("PRV", "PUMP") and not l.get("closed")
               and l["n1"] not in reach and l["n2"] in reach]
        if not now:
            break
        for l in now:
            l["n1"], l["n2"] = l["n2"], l["n1"]
            l["coords"] = l["coords"][::-1]
            flipped.append(l["id"])
    return flipped


def align_opposing_prvs(b):
    """Turn PRVs that join two areas of the same level in opposite directions the same way. Returns the flipped ids.

    An area is a set of nodes joined by open pipes; its level is that of its highest source. Between areas of the same
    level the pre-solve flow through a PRV is close to zero and its sign says nothing, and solvers keep switching an
    opposing pair. Both are pointed at the smaller area, since a PRV supplies a part of a zone. Pairs between areas of
    different levels keep their directions.
    """
    nodes, KL = b.nodes, b.KL
    parent = list(range(len(nodes)))

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n
    for l in KL:
        if l["kind"] == "PIPE" and not l.get("closed"):
            parent[find(l["n1"])] = find(l["n2"])
    level, size = {}, {}
    for n in b.sources:
        if not nodes[n].get("inactive"):
            level[find(n)] = max(level.get(find(n), -math.inf), nodes[n]["elev"])
    for n in range(len(nodes)):
        size[find(n)] = size.get(find(n), 0) + 1
    ways = {(find(l["n1"]), find(l["n2"])) for l in KL if l["kind"] == "PRV"}
    flipped = []
    for l in KL:
        up, down = find(l["n1"]), find(l["n2"])
        if l["kind"] != "PRV" or up == down or (down, up) not in ways:
            continue
        if up in level and level[up] == level.get(down) and (size[down], down) > (size[up], up):
            l["n1"], l["n2"] = l["n2"], l["n1"]
            l["coords"] = l["coords"][::-1]
            flipped.append(l["id"])
    return flipped


def build_city(city, verbose=True):
    inp = city.adapter().load(city)
    dem = DEM(city.dem_path, city.epsg, city.dem_epsg)
    b = Builder(city, inp, dem).run()
    city.out_dir.mkdir(parents=True, exist_ok=True)
    if city.build["orient_prvs_by_flow"] and any(l["kind"] == "PRV" for l in b.KL):
        b.report["prvs_flipped_by_presolve"] = orient_prvs_by_flow(b)
    if city.build.get("flip_devices_into_dead_pockets"):
        b.report["devices_flipped_into_dead_pockets"] = flip_devices_into_dead_pockets(b)
    if city.build.get("align_opposing_prvs"):
        b.report["opposing_prvs_flipped"] = align_opposing_prvs(b)
    if city.build.get("prv_stub_max_nodes", 0):
        b.report["prvs_replaced_as_stub"] = replace_stub_prvs(b, city.build["prv_stub_max_nodes"])
    if city.build.get("prv_setting_from_zone", False):
        b.set_prv_settings_from_zones()
    kept = require_feedable(b, keep_fragments=not city.build["keep_only_sourced_components"])
    if kept:
        b.report["unsourced_fragments_with_demand"] = kept
    write_inp(b, city.out(".inp"))
    write_geojson(b, city.out("_nodes.geojson"), city.out("_links.geojson"))
    b.report["model"] = b.model_summary()
    b.report["zones_without_reservoir"] = [dict(z) for z in structural_checks(Net.from_builder(b))["floating_zones"]]
    b.report["config"] = city.build
    with open(city.out("_build_report.json"), "w") as f:
        json.dump(b.report, f, indent=1, default=str)
    if verbose:
        print(json.dumps(b.report, indent=1, default=str))
    if city.opt is not None:
        build_variant(b)
    return b
