"""City-agnostic network builder: canonical assets -> EPANET-ready nodes and links.

A city adapter supplies a CityInput (see `wntrace.schema`); every hydraulic quantity not in the GIS
is an assumption taken from the city's `[build]` configuration.
"""
import collections
import heapq
import math
import re

import networkx as nx

from .geom import SegIndex, UF, cluster_points, endpoint_degree, plen, split_polylines
from .roughness import hw_c

ML_TO_LPS = 1e6 / (365 * 86400)


class Builder:
    def __init__(self, city, inp, dem):
        self.city = city
        self.C = city.build
        self.inp = inp
        self.dem = dem
        self.report = collections.OrderedDict()
        self.nodes = []
        self.links = []
        self.sources = []

    # ------------------------------------------------------------------ helpers
    def nodes_elev(self, xy):
        z = self.dem(xy)
        return round(z, 2) if z is not None else 0.0

    def new_node(self, xy, kind="junction", elev_=None, ident=None):
        nodes = self.nodes
        nodes.append(dict(id=ident or f"J{len(nodes) + 1}", xy=xy, demand=0.0, kind=kind,
                          elev=elev_ if elev_ is not None else self.nodes_elev(xy)))
        return len(nodes) - 1

    def adjacency(self):
        adj = collections.defaultdict(list)
        for li, l in enumerate(self.links):
            adj[l["n1"]].append(li)
            adj[l["n2"]].append(li)
        return adj

    def side_elevation(self, adj, start, blocked_link, hops=12):
        """Mean ground elevation of junctions reached from `start` without crossing blocked_link."""
        nodes, links = self.nodes, self.links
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

    def far_terrain(self, adj, start, dist_max, q=0.75):
        """Quantile q of ground elevation of nodes within network distance dist_max of start (open pipes only)."""
        nodes, links = self.nodes, self.links
        dist, pq, zs = {start: 0.0}, [(0.0, start)], []
        while pq:
            d, n = heapq.heappop(pq)
            if d > dist[n]:
                continue
            zs.append(nodes[n]["elev"])
            for li in adj[n]:
                l = links[li]
                if l["kind"] != "PIPE" or l.get("closed"):
                    continue
                m = l["n2"] if l["n1"] == n else l["n1"]
                nd_ = d + l.get("length", plen(l["coords"]))
                if nd_ <= dist_max and nd_ < dist.get(m, 1e18):
                    dist[m] = nd_
                    heapq.heappush(pq, (nd_, m))
        zs.sort()
        return zs[int(q * (len(zs) - 1))]

    def node_at(self, xy, r=0.05):
        gx, gy = int(xy[0] // 1), int(xy[1] // 1)
        best = None
        for X in (gx - 1, gx, gx + 1):
            for Y in (gy - 1, gy, gy + 1):
                for n in self.node_grid.get((X, Y), ()):
                    d = math.dist(self.nodes[n]["xy"], xy)
                    if d <= r and (best is None or d < best[0]):
                        best = (d, n)
        return best[1] if best else None

    # ------------------------------------------------------------------ pipeline
    def run(self):
        self.load_pipes()
        self.repair_tjunctions()
        if self.C.get("gap_bridge_tol", 0) > 0:
            self.bridge_gaps()
        self.locate_devices()
        self.make_junctions()
        self.assign_elevations()
        self.links = []
        for p in self.pipes:
            p["kind"] = "PIPE"
            p["length"] = max(self.C["min_length"], plen(p["coords"]))
            self.links.append(p)
        self.add_sources()
        self.place_devices()
        self.wtp_pressure_breaks()
        self.close_valves()
        self.open_idle_in_zone_valves()
        if self.C.get("zone_levels_from_sources", False):
            self.level_zone_sources()
        if self.C.get("high_system_max_joints", 0) > 0:
            self.separate_high_systems()
        if self.C.get("zone_design_sources", False):
            self.zone_design_sources()
        if self.C.get("infer_band_zones", False):
            self.infer_band_zones()
        self.report["zone_separation_closures"] = self.zone_separation() if self.C["infer_zone_boundaries"] else []
        self.report["closed_pipes_reopened_to_avoid_orphans"] = self.reconnect_orphans()
        self.keep_sourced_components()
        self.allocate_demands()
        if self.C.get("pump_zone_peak_factor") and hasattr(self, "node_band_zone"):
            self.size_pumps_by_zone()
        if self.C.get("band_device_settings") and hasattr(self, "node_band_zone"):
            self.set_band_device_settings()
        self.finalise()
        return self

    # 11b. (option, with infer_band_zones) booster design flow = peak factor x base demand of the zone it supplies
    def size_pumps_by_zone(self):
        C, nodes, links = self.C, self.nodes, self.links
        dem = collections.Counter()
        for nd in nodes:
            if nd["kind"] == "junction" and "band_zone" in nd:
                dem[nd["band_zone"]] += nd["demand"]
        sized = {}
        for l in links:
            if l["kind"] == "PUMP" and l["id"] in dem:
                q = max(l["curve"][0], round(C["pump_zone_peak_factor"] * dem[l["id"]], 1))
                l["curve"] = [q, l["curve"][1]]
                sized[l["id"]] = dict(zone_base_demand_Lps=round(dem[l["id"]], 2), design_point=l["curve"])
        self.report["pumps_sized_by_zone"] = sized

    # 11c. (option, with infer_band_zones) PRV settings and booster heads from the zone each device supplies
    def set_band_device_settings(self):
        """Target HGL of a device zone = its high customer ground (quantile band_setting_q) + band_setting_pmin,
        capped so its lowest customer sees at most band_pmax. PRV setting = target - outlet elevation (within
        prv_setting_bounds, and below the inlet zone head). Booster head = target - inlet zone head +
        pump_headloss_margin (at least pump_min_head); design flow from size_pumps_by_zone."""
        C, nodes, links = self.C, self.nodes, self.links
        zones = {z["supply"]: z for z in self.report["band_zones"]["zones"]}
        head_of = {z["zone"]: z["head"] for z in zones.values()}
        grounds = collections.defaultdict(list)
        for nd in nodes:
            if nd["kind"] == "junction" and nd.get("band_zone") and nd["demand"] > 1e-9:
                grounds[nd["band_zone"]].append(nd["elev"])
        q, pz, pmax = C.get("band_setting_q", 0.98), C.get("band_setting_pmin", 27.0), C["band_pmax"]
        lo_b, hi_b = C.get("prv_setting_bounds", [15.0, 80.0])
        out, ctl = {}, []
        for l in links:
            z = zones.get(l["id"])
            if l["kind"] not in ("PRV", "PUMP") or not z or not grounds.get(l["id"]):
                continue
            g = sorted(grounds[l["id"]])
            g_hi, g_lo = g[min(len(g) - 1, int(q * (len(g) - 1) + 0.5))], g[0]
            target = min(g_hi + pz, g_lo + pmax)
            h_in = head_of[z["inlet_zone"]]
            if l["kind"] == "PRV":
                target = min(target, h_in - 1.0)
                l["setting"] = round(min(hi_b, max(lo_b, target - nodes[l["n2"]]["elev"])), 2)
                out[l["id"]] = dict(target_hgl=round(target, 1), setting_m=l["setting"], zone_ground=[g_lo, g_hi])
            else:
                h = max(C.get("pump_min_head", 10.0), target - h_in + C.get("pump_headloss_margin", 5.0))
                l["curve"] = [l["curve"][0], round(h, 1)]
                out[l["id"]] = dict(target_hgl=round(target, 1), design_point=l["curve"], zone_ground=[g_lo, g_hi])
                if C.get("booster_pressure_control"):  # variable-speed booster ~ pump + outlet PRV at the target HGL
                    n2 = l["n2"]
                    xy = nodes[n2]["xy"]
                    nb = self.new_node((xy[0] + 0.5, xy[1] + 0.5), elev_=nodes[n2]["elev"])
                    nodes[nb].update(dem={"RES": 0.0, "NR": 0.0, "LOSS": 0.0}, band_zone=l["id"])
                    l["n2"] = nb
                    l["coords"] = [nodes[l["n1"]]["xy"], nodes[nb]["xy"]]
                    dmax = max([x["diam"] for x in links if x["kind"] == "PIPE" and n2 in (x["n1"], x["n2"])] or [150])
                    sett = round(min(hi_b, max(lo_b, target - nodes[n2]["elev"])), 2)
                    ctl.append(dict(id=f"PC_{l['id'][3:]}"[:31], kind="PRV", n1=nb, n2=n2, diam=dmax, setting=sett,
                                    coords=[nodes[nb]["xy"], xy], src=[("BOOSTER_PRESSURE_CONTROL", l["id"])],
                                    synthetic=True))
                    out[l["id"]]["outlet_control_setting_m"] = sett
        links.extend(ctl)
        n_new = len(nodes) - len(self.keep_node)
        if n_new > 0:  # nodes added after keep_sourced_components are kept
            self.keep_node.extend([True] * n_new)
        self.report["band_device_settings"] = out

    # 1. pipes
    def load_pipes(self):
        C, R = self.C, self.city.roughness
        self.pipes = []
        for p in self.inp.pipes:
            q = dict(p)
            q["C"] = hw_c(p["mat"], p["year"], R["table"], R["default"], C["ref_year"], C["unknown_age"])
            q["closed"] = False
            self.pipes.append(q)
        self.report["pipes_in"] = len(self.pipes)
        self.report["pipes_skipped"] = dict(self.inp.pipes_skipped)
        self.report["diameter_flags"] = dict(collections.Counter(p["dflag"] for p in self.pipes if p["dflag"]))
        if getattr(self.inp, "notes", None):
            self.report["adapter_notes"] = self.inp.notes

    # 2. T-junction repair: dangling endpoint within tol of another pipe's interior -> split there
    def repair_tjunctions(self):
        C, pipes = self.C, self.pipes
        E, uf, deg = endpoint_degree(pipes, C["snap_tol"])
        idx = SegIndex([p["coords"] for p in pipes])
        reqs, moves = [], []
        for e, pt in enumerate(E):
            if deg[uf.f(e)] != 1:
                continue
            i = e // 2
            hit = idx.nearest(pt, C["tjunction_tol"], exclude=i)
            if not hit:
                continue
            d, j, k, t, q, ch = hit
            L = plen(pipes[j]["coords"])
            if ch < C["tjunction_tol"] or L - ch < C["tjunction_tol"]:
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
        self.pipes = split_polylines(pipes, reqs)
        self.report["tjunction_repairs"] = len(moves)

    # 2b. gap bridging: GIS that breaks pipes at valves/fittings leaves facing dangling ends a short distance
    #     apart. Join mutual-nearest dangling end pairs within gap_bridge_tol with a short pipe (valves in the
    #     gap then sit on the bridge, so a closed valve closes it).
    def bridge_gaps(self):
        C, pipes = self.C, self.pipes
        tol = C["gap_bridge_tol"]
        E, uf, deg = endpoint_degree(pipes, C["snap_tol"])
        dang = [e for e in range(len(E)) if deg[uf.f(e)] == 1]
        cell = collections.defaultdict(list)
        for e in dang:
            cell[(int(E[e][0] // tol), int(E[e][1] // tol))].append(e)

        def nearest(e):
            best = None
            gx, gy = int(E[e][0] // tol), int(E[e][1] // tol)
            for X in (gx - 1, gx, gx + 1):
                for Y in (gy - 1, gy, gy + 1):
                    for e2 in cell.get((X, Y), ()):
                        if e2 // 2 == e // 2:
                            continue
                        d = math.dist(E[e], E[e2])
                        if d <= tol and (best is None or d < best[0]):
                            best = (d, e2)
            return best

        used, n = set(), 0
        for e in dang:
            if e in used:
                continue
            b = nearest(e)
            if not b or b[1] in used:
                continue
            b2 = nearest(b[1])
            if not b2 or b2[1] != e:  # mutual nearest only
                continue
            used |= {e, b[1]}
            p, q = pipes[e // 2], pipes[b[1] // 2]
            n += 1
            pipes.append(dict(id=f"B{n}", coords=[E[e], E[b[1]]], diam=min(p["diam"], q["diam"]),
                              dflag=None, mat="BRIDGE", year=None, asset=None, gid=None,
                              C=min(p["C"], q["C"]), closed=False, zone=p.get("zone"), bridge=True))
        self.report["gap_bridges"] = n
        if C.get("gap_bridge_trunk"):  # wider gaps between dangling ends of trunk mains of the same diameter
            tol_t, dmin = C["gap_bridge_trunk"]
            big = [e for e in dang if e not in used and pipes[e // 2]["diam"] >= dmin]

            def near_t(e):
                c = [(math.dist(E[e], E[e2]), e2) for e2 in big if e2 // 2 != e // 2 and e2 not in used
                     and pipes[e2 // 2]["diam"] == pipes[e // 2]["diam"] and math.dist(E[e], E[e2]) <= tol_t]
                return min(c) if c else None
            nt = []
            for e in big:
                if e in used:
                    continue
                b = near_t(e)
                if not b or near_t(b[1])[1] != e:
                    continue
                used |= {e, b[1]}
                p, q = pipes[e // 2], pipes[b[1] // 2]
                n += 1
                pipes.append(dict(id=f"B{n}", coords=[E[e], E[b[1]]], diam=p["diam"], dflag=None, mat="BRIDGE",
                                  year=None, asset=None, gid=None, C=min(p["C"], q["C"]), closed=False,
                                  zone=p.get("zone"), bridge=True))
                nt.append([p["id"], q["id"], p["diam"], round(b[0], 1)])
            self.report["gap_bridges_trunk"] = nt

    # 3. point devices (pumps, PRVs) located on the pipe network (split where needed)
    def locate_devices(self):
        C = self.C
        pump_pts, prv_pts = self.inp.pumps, self.inp.prvs
        self.pump_sites = cluster_points(pump_pts, C["pump_cluster"])
        self.report["pump_points"] = len(pump_pts)
        self.report["pump_stations_after_clustering"] = len(self.pump_sites)
        self.report["prv_points"] = len(prv_pts)
        pipes = self.pipes
        idx = SegIndex([p["coords"] for p in pipes])
        self.devices, reqs = [], []
        dev_unplaced = collections.Counter()
        for kind, sites in (("PUMP", self.pump_sites), ("PRV", [[xy, [pl]] for xy, pl in prv_pts])):
            for xy, pls in sites:
                hit = idx.nearest(xy, C["device_snap"])
                if not hit:
                    dev_unplaced[kind] += 1
                    continue
                d, j, k, t, q, ch = hit
                L = plen(pipes[j]["coords"])
                if ch <= C["node_snap"]:
                    loc = pipes[j]["coords"][0]
                elif L - ch <= C["node_snap"]:
                    loc = pipes[j]["coords"][-1]
                else:
                    loc = q
                    reqs.append((j, k, t, q))
                self.devices.append(dict(kind=kind, xy=loc, src=pls))
        self.pipes = split_polylines(pipes, reqs)
        self.report["devices_unplaced"] = dict(dev_unplaced)

    # 4. junctions, ring pipes, unknown diameters
    def make_junctions(self):
        C = self.C
        pipes = self.pipes
        E, uf, deg = endpoint_degree(pipes, C["snap_tol"])
        root2node, nodes = {}, self.nodes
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
        self.report["ring_pipes_split"] = len(rings)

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
        self.report["unknown_diameter_inherited"] = inherited
        self.report["unknown_diameter_defaulted"] = len(unknown)
        self.pipes = pipes
        self.node_grid = collections.defaultdict(list)
        for n, nd in enumerate(nodes):
            self.node_grid[(int(nd["xy"][0] // 1), int(nd["xy"][1] // 1))].append(n)

    # 5. elevations
    def assign_elevations(self):
        nodata_nodes = 0
        for nd in self.nodes:
            z = self.dem(nd["xy"])
            if z is None:
                nodata_nodes += 1
                z = 0.0
            nd["elev"] = round(z, 2)
        self.report["nodes_without_dem_value_set_to_0"] = nodata_nodes

    # 7. sources: service reservoirs/tanks and treatment plants -> fixed-head reservoirs
    def add_sources(self):
        C, nodes, links, report = self.C, self.nodes, self.links, self.report
        # sources: (xy, kind, (label, ref, owner)) or (xy, kind, (label, ref, owner), head_override)
        src_items = [(s[0], (s[2][0], s[2][1], s[2][2], s[0]) + ((s[3],) if len(s) > 3 else ()), s[1])
                     for s in self.inp.sources]
        wtp_sites = cluster_points([(xy, pl) for xy, pl, k in src_items if k == "WTP"], C["structure_cluster"])
        sep = {str(r) for r in C.get("structure_cluster_separate", [])}  # refs that stay sources of their own
        res_sites = cluster_points([(xy, pl) for xy, pl, k in src_items if k != "WTP" and str(pl[1]) not in sep],
                                   C["structure_cluster"])
        res_sites += [(xy, [pl]) for xy, pl, k in src_items if k != "WTP" and str(pl[1]) in sep]
        report["reservoir_tank_points"] = sum(1 for x in src_items if x[2] != "WTP")
        report["reservoir_sites_after_clustering"] = len(res_sites)
        report["treatment_plants"] = len(wtp_sites)
        pumped_wtp = [(xy, max(self.nodes_elev(pl[3]) for pl in pls)) for xy, pls in wtp_sites
                      if any(math.dist(xy, ps[0]) <= C["wtp_pump_radius"] for ps in self.pump_sites)]
        report["pumped_treatment_plants_inactive"] = len(pumped_wtp)

        net_idx = SegIndex([l["coords"] for l in links])
        src_unplaced = []
        sources = self.sources
        adj = self.adjacency()
        for kind, sites in (("WTP", wtp_sites), ("RES", res_sites)):
            for n_site, (xy, pls) in enumerate(sites):
                hit = net_idx.nearest(xy, C["structure_link_max"])
                if not hit:
                    src_unplaced.append([kind, pls[0][1], [round(v) for v in xy]])
                    continue
                d, j, k, t, q, ch = hit
                l = links[j]
                attach = l["n1"] if ch <= plen(l["coords"]) / 2 else l["n2"]
                ground = max(self.nodes_elev(pl[3]) for pl in pls)  # highest cell of the site
                head = ground + (C["wtp_level"] if kind == "WTP" else C["reservoir_level"])
                overrides = [pl[4] for pl in pls if len(pl) > 4 and pl[4] is not None]
                if "zone" in overrides:  # head of the zone this source feeds (zone design head)
                    zh = self.zone_head(self.node_zone(adj, attach))
                    overrides = [o for o in overrides if o != "zone"] + ([zh] if zh is not None else [])
                if overrides and len(overrides) == len(pls):  # adapter heads replace ground + level, unless the
                    head = max(overrides)                     # site also holds a point without one (a real site)
                inactive = any(math.dist(xy, wxy) <= C["wtp_pump_radius"] and
                               (kind == "WTP" or abs(ground - wz) <= C["clearwater_dz"]) for wxy, wz in pumped_wtp)
                ref = re.sub(r"[^A-Za-z0-9]", "", str(pls[0][1] or "")) or str(n_site + 1)
                rid = f"{'WTP' if kind == 'WTP' else 'RES'}_{ref}"[:31]
                while any(nd["id"] == rid for nd in nodes):
                    rid = (rid + "x")[:31]
                rn = self.new_node(tuple(xy), kind="reservoir", elev_=round(head, 2), ident=rid)
                nodes[rn]["ground"] = ground
                nodes[rn]["src"] = pls
                nodes[rn]["inactive"] = inactive
                dmax = max([links[li]["diam"] for li in adj[attach] if links[li]["kind"] == "PIPE"] or [300])
                links.append(dict(id=f"L_{rid}"[:31], kind="PIPE", n1=rn, n2=attach, diam=dmax, C=130.0,
                                  length=max(1.0, math.dist(xy, nodes[attach]["xy"])),
                                  coords=[tuple(xy), nodes[attach]["xy"]], closed=inactive, mat="ASSUMED",
                                  synthetic=True, cv=C["sources_outflow_only"]))
                sources.append(rn)
        report["sources_unplaced"] = src_unplaced
        report["reservoirs"] = {nodes[n]["id"]: dict(head=round(nodes[n]["elev"], 2), ground=round(nodes[n]["ground"], 2))
                                for n in sources}
        report["inactive_sources"] = [nodes[n]["id"] for n in sources if nodes[n]["inactive"]]

    # 8. pumps and PRVs: insert a link between the device node and one incident pipe
    def place_devices(self):
        C, nodes, links = self.C, self.nodes, self.links
        adj = self.adjacency()
        wtp_nodes = {n for n in self.sources if nodes[n]["id"].startswith("WTP")}
        dev_report = collections.Counter()
        for dv in self.devices:
            if dv["kind"] == "PUMP" and C.get("pump_station_radius") and self.place_station_pump(dv, wtp_nodes):
                dev_report["PUMP placed (station pipework replaced)"] += 1
                adj = self.adjacency()
                continue
            n = self.node_at(dv["xy"])
            if n is None:
                dev_report[dv["kind"] + " node not found"] += 1
                continue
            cand = [li for li in adj[n] if links[li]["kind"] == "PIPE" and not links[li].get("synthetic")]
            if not cand:
                dev_report[dv["kind"] + " no incident pipe"] += 1
                continue
            best = None  # evaluate each incident pipe as the "other side"
            for li in cand:
                l = links[li]
                m = l["n2"] if l["n1"] == n else l["n1"]
                z_other, seen_other = self.side_elevation(adj, m, li)
                z_this, seen_this = self.side_elevation(adj, n, li)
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
            n2 = self.new_node(xy2, elev_=nodes[n]["elev"])
            if l["n1"] == n:
                l["n1"] = n2
                l["coords"] = [xy2] + l["coords"][1:]
            else:
                l["n2"] = n2
                l["coords"] = l["coords"][:-1] + [xy2]
            adj = self.adjacency()
            if dv["kind"] == "PUMP":
                near_wtp = any(math.dist(nodes[w]["xy"], dv["xy"]) < 500 for w in wtp_nodes)
                if near_wtp and (seen_this & wtp_nodes):
                    up, dn = n, n2
                elif near_wtp and (seen_other & wtp_nodes):
                    up, dn = n2, n
                elif C.get("pump_orient_dist"):  # booster: towards the higher terrain within this distance
                    zt, zo = self.far_terrain(adj, n, C["pump_orient_dist"]), self.far_terrain(adj, n2, C["pump_orient_dist"])
                    up, dn = (n, n2) if zt <= zo else (n2, n)
                else:  # booster: from lower to higher terrain
                    up, dn = (n, n2) if z_this <= z_other else (n2, n)
                curve = C["pump_wtp"] if near_wtp else C["pump_booster"]
                pclosed = any(math.dist(nodes[w]["xy"], dv["xy"]) < C["wtp_pump_radius"] and nodes[w]["inactive"]
                              for w in wtp_nodes)
                pid = f"PU_{re.sub(r'[^A-Za-z0-9]', '', str(dv['src'][0][1] or '')) or len(links)}"[:31]
                links.append(dict(id=pid, kind="PUMP", n1=up, n2=dn, curve=curve,
                                  coords=[nodes[up]["xy"], nodes[dn]["xy"]], src=dv["src"], near_wtp=near_wtp,
                                  closed=pclosed))
                dev_report["PUMP placed"] += 1
            else:
                up, dn = (n, n2) if z_this >= z_other else (n2, n)  # PRV: high terrain -> low terrain
                vid = f"PRV_{re.sub(r'[^A-Za-z0-9]', '', str(dv['src'][0][1] or '')) or len(links)}"[:31]
                links.append(dict(id=vid, kind="PRV", n1=up, n2=dn, diam=l["diam"], setting=C["prv_setting"],
                                  coords=[nodes[up]["xy"], nodes[dn]["xy"]], src=dv["src"], trunk=l.get("trunk", False)))
                dev_report["PRV placed"] += 1
        self.report["devices"] = dict(dev_report)

    def place_station_pump(self, dv, wtp_nodes):
        """Pump station drawn with its internal pipework (manifolds, pump branches): close the pipes lying wholly
        within pump_station_radius of the station point and join the station's outside connections through one
        pump, from the connection with the lowest surrounding terrain (suction) to the others (delivery)."""
        C, nodes, links = self.C, self.nodes, self.links
        xy, R = dv["xy"], C["pump_station_radius"]
        internal = [li for li, l in enumerate(links) if l["kind"] == "PIPE" and not l.get("synthetic")
                    and not l.get("closed") and all(math.dist(c, xy) <= R for c in l["coords"])]
        if not internal:
            return False
        iset = set(internal)
        for li in internal:
            links[li]["closed"] = True
            links[li]["station_internal"] = True
        adj = self.adjacency()
        bnd = sorted({n for li in internal for n in (links[li]["n1"], links[li]["n2"])
                      if any(lj not in iset and links[lj]["kind"] == "PIPE" and not links[lj].get("closed")
                             for lj in adj[n])})
        if len(bnd) < 2 or any(math.dist(nodes[w]["xy"], xy) < C["wtp_pump_radius"] for w in wtp_nodes):
            for li in internal:
                links[li]["closed"] = False
                links[li].pop("station_internal", None)
            return False
        D, q = C.get("station_orient_dist", 800.0), C.get("station_orient_q", 0.9)
        zt = {n: self.far_terrain(adj, n, D, q) for n in bnd}
        z0 = min(zt.values())
        sucs = [n for n in bnd if zt[n] <= z0 + C.get("station_suction_dz", 3.0)]  # lowest-terrain group = suction
        dels = [n for n in bnd if n not in sucs]
        if not dels:  # no terrain contrast: the single highest connection is the delivery
            dels = [max(bnd, key=lambda n: zt[n])]
            sucs = [n for n in bnd if n not in dels]

        def join(group, tag):
            if len(group) == 1:
                return group[0]
            hub = self.new_node(tuple(xy), elev_=min(nodes[n]["elev"] for n in group))
            for k, n in enumerate(group):
                dmax = max([links[lj]["diam"] for lj in adj[n] if links[lj]["kind"] == "PIPE"] or [150])
                links.append(dict(id=f"PS{tag}_{dv['src'][0][1]}_{k}"[:31], kind="PIPE", n1=hub, n2=n, diam=dmax,
                                  C=130.0, length=1.0, coords=[nodes[hub]["xy"], nodes[n]["xy"]], closed=False,
                                  mat="ASSUMED", synthetic=True, station_hub=True))
            return hub
        suc, hub = join(sucs, "S"), join(dels, "D")
        pid = f"PU_{re.sub(r'[^A-Za-z0-9]', '', str(dv['src'][0][1] or '')) or len(links)}"[:31]
        links.append(dict(id=pid, kind="PUMP", n1=suc, n2=hub, curve=C["pump_booster"], near_wtp=False,
                          coords=[nodes[suc]["xy"], nodes[hub]["xy"]], src=dv["src"], closed=False,
                          station=dict(internal_pipes=len(internal), suction=len(sucs), delivery=len(dels),
                                       far_terrain={str(n): round(zt[n], 1) for n in bnd})))
        return True

    # pressure break at active (gravity) treatment plants: raw water arrives from a higher source at
    # atmospheric pressure. Close the first pipe on the shortest network path from the plant's node
    # towards any higher active source (repeat until no such open path remains).
    def wtp_pressure_breaks(self):
        C, nodes, links = self.C, self.nodes, self.links
        breaks = []
        for rn in self.sources:
            if not nodes[rn]["id"].startswith("WTP") or nodes[rn]["inactive"]:
                continue
            for _ in range(5):
                adj = self.adjacency()
                li0 = next(li for li in adj[rn])
                a = links[li0]["n2"] if links[li0]["n1"] == rn else links[li0]["n1"]
                dist, first, pq, hit = {a: 0.0}, {a: None}, [(0.0, a)], None
                while pq:
                    dd, n = heapq.heappop(pq)
                    if dd > dist[n]:
                        continue
                    if (nodes[n]["kind"] == "reservoir" and n != rn and not nodes[n]["inactive"]
                            and nodes[n]["elev"] > nodes[rn]["elev"] + C["raw_inflow_dz"]):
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
        self.report["wtp_pressure_breaks"] = breaks

    # 9. normally-closed valves -> close the pipe they sit on
    def close_valves(self):
        C, links = self.C, self.links
        pipe_ids = [li for li, l in enumerate(links) if l["kind"] == "PIPE" and not l.get("synthetic")]
        net_idx = SegIndex([links[li]["coords"] for li in pipe_ids])
        adj = self.adjacency()
        vstat = collections.Counter()
        self.in_zone_closed = {}  # link index -> valve point, for valves with in_zone=True (see open_idle_in_zone_valves)
        for v in self.inp.closed_valves:
            # entries: xy, or dict(xy=..., zone_boundary_only=True) = close only where incident pipes' zones differ
            xy, zb_only = (v["xy"], v.get("zone_boundary_only", False)) if isinstance(v, dict) else (v, False)
            vstat["closed valves"] += 1
            hit = net_idx.nearest(xy, C["valve_snap"])
            if not hit:
                vstat["not on a main (ignored)"] += 1
                continue
            d, jj, k, t, q, ch = hit
            li = pipe_ids[jj]
            L = plen(links[li]["coords"])
            if C["node_snap"] < ch < L - C["node_snap"]:
                if zb_only:
                    vstat["skipped (zone-boundary-only valve inside one zone)"] += 1
                    continue
                if isinstance(v, dict) and v.get("in_zone") and not links[li].get("closed"):
                    self.in_zone_closed[li] = xy
                links[li]["closed"] = True
                vstat["closed pipe (valve mid-pipe)"] += 1
            else:
                n = links[li]["n1"] if ch <= C["node_snap"] else links[li]["n2"]
                cand = [x for x in adj[n] if links[x]["kind"] == "PIPE" and not links[x].get("synthetic")]
                groups = collections.defaultdict(list)
                for x in cand:
                    groups[links[x].get("zone")].append(x)
                if C.get("valve_junction_rule", "smallest") == "zone_minority" and len(groups) > 1:
                    # boundary valve between zones: close every pipe of the smaller zone group at this node
                    side = min(groups.values(), key=lambda g: (len(g), min(links[x]["diam"] for x in g)))
                    for x in side:
                        links[x]["closed"] = True
                    vstat["closed minority-zone pipes at node (valve at zone boundary)"] += 1
                elif zb_only:
                    vstat["skipped (zone-boundary-only valve inside one zone)"] += 1
                else:
                    x = min(cand, key=lambda x: (links[x]["diam"], links[x]["length"]))
                    if not (isinstance(v, dict) and v.get("in_zone")):
                        self.in_zone_closed.pop(x, None)  # another valve closes this pipe for good
                    elif not links[x].get("closed"):
                        self.in_zone_closed[x] = xy
                    links[x]["closed"] = True
                    vstat["closed smallest pipe at node (valve at junction)"] += 1
        self.report["closed_valves"] = dict(vstat)

    # 9a''. valves given with in_zone=True: a boundary valve by name, but the published zones show the same zone on both
    #   sides. Whether it is normally open is not in the data. It stays closed where it separates two supplied areas. It
    #   is opened where it cannot be a boundary:
    #     strands a source: a source's area, cut off by such valves, has less than stranded_source_km of main;
    #     separates nothing: open pipe already joins its two sides;
    #     starves an area (option starved_area_min_mm): the valve is on a trunk main (design_node_min_mm) into an area
    #       of at least stranded_source_km that has no source, pump or PRV and is supplied only through pipes smaller
    #       than starved_area_min_mm. (An area cut off completely gets its own source in zone_design_sources.)
    def open_idle_in_zone_valves(self):
        if not self.in_zone_closed:
            return
        nodes, links = self.nodes, self.links
        parent = list(range(len(nodes)))

        def find(n):
            while parent[n] != n:
                parent[n] = parent[parent[n]]
                n = parent[n]
            return n
        for l in links:
            if l["kind"] == "PIPE" and not l.get("closed"):
                parent[find(l["n1"])] = find(l["n2"])
        km = collections.Counter()
        for l in links:
            if l["kind"] == "PIPE" and not l.get("closed") and not l.get("synthetic"):
                km[find(l["n1"])] += l["length"] / 1000
        supplied = {find(n) for n in self.sources if not nodes[n]["inactive"]}
        limit = self.C["stranded_source_km"]
        order = sorted(self.in_zone_closed, key=lambda li: (-links[li]["diam"], links[li]["id"]))
        opened = []

        def reopen(li, why):
            links[li]["closed"] = False
            order.remove(li)
            opened.append(dict(pipe=links[li]["id"], diameter_mm=links[li]["diam"], why=why,
                               valve_xy=[round(v, 1) for v in self.in_zone_closed[li]]))
        while True:
            for li in order:
                a, b = find(links[li]["n1"]), find(links[li]["n2"])
                if a != b and any(s in supplied and km[s] < limit for s in (a, b)):
                    break
            else:
                break
            total = km[a] + km[b] + links[li]["length"] / 1000
            parent[a] = b
            km[b] = total
            if a in supplied:
                supplied.add(b)
            reopen(li, "strands a source")
        for li in list(order):
            if find(links[li]["n1"]) == find(links[li]["n2"]):
                reopen(li, "separates nothing")
        while self.C.get("starved_area_min_mm"):
            li = self._starving_valve(order, {n for n in range(len(nodes)) if find(n) in supplied})
            if li is None:
                break
            reopen(li, "starves an area")
        self.report["in_zone_valves"] = dict(closed=len(self.in_zone_closed), opened=opened)

    def _starving_valve(self, closed, supplied):
        """The largest trunk main of `closed` (link indices, largest first) into a starved area, or None. `supplied`:
        nodes that a source reaches through open pipe of any size."""
        C, nodes, links = self.C, self.nodes, self.links
        parent = list(range(len(nodes)))

        def find(n):
            while parent[n] != n:
                parent[n] = parent[parent[n]]
                n = parent[n]
            return n
        mains = [l for l in links if l["kind"] == "PIPE" and not l.get("closed")
                 and (l.get("synthetic") or l["diam"] >= C["starved_area_min_mm"])]
        for l in mains:
            parent[find(l["n1"])] = find(l["n2"])
        km = collections.Counter()
        for l in mains:
            if not l.get("synthetic"):
                km[find(l["n1"])] += l["length"] / 1000
        fed = {find(n) for n in self.sources if not nodes[n]["inactive"]}
        fed |= {find(l["n2"]) for l in links if l["kind"] != "PIPE" and not l.get("closed")}
        for li in closed:
            a, b = find(links[li]["n1"]), find(links[li]["n2"])
            if links[li]["diam"] >= C["design_node_min_mm"] and any(
                    x not in fed and y in fed and n in supplied and km[x] >= C["stranded_source_km"]
                    for x, y, n in ((a, b, links[li]["n1"]), (b, a, links[li]["n2"]))):
                return li
        return None

    # 9a-'. (option high_system_max_joints) high zones left joined to a low one. A connected system of trunk mains
    #   (>= design_node_min_mm, at least zone_source_min_km) whose highest point is above the level of every source that
    #   reaches it through open pipe cannot be filled by them, so it belongs to a higher zone. If at most
    #   high_system_max_joints pipes, all smaller than a trunk main, join it to those sources (smallest cut, weighted by
    #   diameter), they are closed. zone_design_sources then gives the system its own source, like any cut-off fragment.
    def separate_high_systems(self):
        C, nodes, links = self.C, self.nodes, self.links
        adj, sources = self.adjacency(), set(self.sources)
        done, rejected = [], []

        def components(ok):
            g = nx.Graph()
            for li, l in enumerate(links):
                if l["kind"] == "PIPE" and not l.get("closed") and ok(l):
                    g.add_edge(l["n1"], l["n2"])
            return [sorted(c) for c in nx.connected_components(g)]
        km = collections.Counter()
        systems = components(lambda l: not l.get("synthetic") and l["diam"] >= C["design_node_min_mm"])
        of = {n: i for i, c in enumerate(systems) for n in c}
        for l in links:
            if l["kind"] == "PIPE" and not l.get("closed") and not l.get("synthetic")                     and l["diam"] >= C["design_node_min_mm"]:
                km[of[l["n1"]]] += l["length"] / 1000
        for i in sorted(range(len(systems)), key=lambda i: (-km[i], i)):
            if km[i] < C["zone_source_min_km"]:
                break
            top = max(systems[i], key=lambda n: (nodes[n]["elev"], -n))
            area = set(next(c for c in components(lambda l: True) if top in c))
            reach = [s for s in self.sources if s in area and not nodes[s]["inactive"]]
            if not reach or nodes[top]["elev"] <= max(nodes[s]["elev"] for s in reach):
                continue
            g = nx.Graph()
            for li, l in enumerate(links):
                if l["kind"] == "PIPE" and not l.get("closed") and l["n1"] in area and l["n1"] != l["n2"]:
                    a, b = l["n1"], l["n2"]
                    e = g[a][b] if g.has_edge(a, b) else None
                    cap = math.inf if a in sources or b in sources else l["diam"]
                    if e is None:
                        g.add_edge(a, b, capacity=cap)
                    else:
                        e["capacity"] += cap
            for s in reach:
                g.add_edge("sources", s)  # no capacity = unlimited
            for n in systems[i]:
                g.add_edge("system", n)
            row = dict(top=[round(v, 1) for v in nodes[top]["xy"]], ground=round(float(nodes[top]["elev"]), 1),
                       trunk_km=round(km[i], 1), best_source=round(float(max(nodes[s]["elev"] for s in reach)), 1))
            if any(of.get(links[li]["n2"]) == i for s in reach for li in adj[s]):
                rejected.append(dict(row, why="a source feeds the system itself"))
                continue
            side = nx.minimum_cut(g, "system", "sources")[1][0]
            joints = [l for l in links if l["kind"] == "PIPE" and not l.get("closed")
                      and (l["n1"] in side) != (l["n2"] in side) and l["n1"] in area]
            if len(joints) > C["high_system_max_joints"] or any(l["diam"] >= C["design_node_min_mm"] for l in joints):
                rejected.append(dict(row, why=f"{len(joints)} joints"))
                continue
            for l in joints:
                l["closed"] = True
            done.append(dict(row, closed=[l["id"] for l in joints]))
        self.report["high_systems"] = dict(separated=done, left=rejected)

    # 9a'. (option) pressure zones inferred from sources, boosters, PRVs and terrain, for GIS without valve status.
    #   Each node is claimed by the nearest (network distance) supply whose head keeps it within the pressure band
    #   [band_pmin, band_pmax]. Zones grow contiguously from their supply:
    #     round 1: active reservoirs (head = water level); pumps and PRVs are walls;
    #     later rounds: a pump or PRV whose inlet node is claimed seeds a zone at its outlet with head
    #       pump: inlet zone head + pump design head; PRV: min(inlet zone head, outlet ground + prv_setting).
    #       It claims only nodes no earlier zone could serve, plus the path linking them to the device outlet.
    #   Nodes nobody can serve join the nearest claimed zone. Pipes between different zones are closed.
    #   (option band_supply_hints) pipes may carry `supply_hint`, the source refs (adapter reservoir ids) allowed to
    #   supply them, e.g. from a published reservoir-zone map: a zone takes or holds a hinted node only if its root
    #   reservoir (a device zone's: through its inlet zones) is one of them; leftover nodes prefer a compatible zone.
    def infer_band_zones(self):
        C, nodes, links = self.C, self.nodes, self.links
        pmin, pmax = C["band_pmin"], C["band_pmax"]
        adj = self.adjacency()
        firm, prov, zhead, zinfo, locked = {}, {}, {}, [], set()
        hint = {}
        if C.get("band_supply_hints"):
            for l in links:
                if l["kind"] == "PIPE" and l.get("supply_hint"):
                    for n in (l["n1"], l["n2"]):
                        hint.setdefault(n, set()).update(str(r) for r in l["supply_hint"])

        def allowed(n, z):
            return n not in hint or bool(zinfo[z]["_refs"] & hint[n])

        def passable(lj):
            return links[lj]["kind"] == "PIPE" and not links[lj].get("closed")

        def ok(n, H):
            return nodes[n]["kind"] == "reservoir" or pmin <= H - nodes[n]["elev"] <= pmax

        pcomf = C.get("band_pmin_comfort", pmin)

        def miss(n, H):  # distance of the static pressure from [band_pmin_comfort, band_pmax] (0 = inside)
            pr = H - nodes[n]["elev"]
            return max(0.0, pcomf - pr, pr - pmax)

        # a PRV zone never takes a node on a trunk main (a pipe >= band_prv_trunk_dn, or flagged `trunk` by the adapter
        # with band_prv_trunk_flag): the trunk carries its inlet zone's supply past the PRV, which sits on a branch.
        # A PRV placed on a trunk main itself regulates along it, so its zone may take trunk nodes.
        tdn, tflag = C.get("band_prv_trunk_dn"), C.get("band_prv_trunk_flag", False)
        trunk = {n for n in range(len(nodes)) if (tdn or tflag) and any(
            links[lj]["kind"] == "PIPE" and ((tdn and links[lj]["diam"] >= tdn) or (tflag and links[lj].get("trunk")))
            for lj in adj[n])}

        def grow(seeds, devices=False, relaxed=False):
            """Multi-source Dijkstra over open pipes; seeds = [(zone, node)].

            A zone firmly claims nodes in its pressure band that no zone holds firmly yet (device zones: also not
            held provisionally by an earlier round's zone). Other nodes are passed through: they may be held
            provisionally by the first zone to reach them (round 1) or are a device zone's own inlet zone
            (rising mains). Returns the newly firm nodes and each zone's search tree."""
            pq, seen, pv, got = [], set(), {}, {}
            reach = C.get("band_device_reach", 0.0)
            for z, n in seeds:
                heapq.heappush(pq, (0.0, z, n, None, 0.0))
            while pq:
                d, z, n, p, gap = heapq.heappop(pq)
                inlet = zinfo[z].get("inlet_zone")
                if (z, n) in seen or n in got or n in zinfo[z].get("forbid", ()) or (n in locked and firm.get(n) != z):
                    continue
                if p is not None and n in trunk and zinfo[z]["kind"] == "PRV" and not zinfo[z].get("_trunk"):
                    continue
                if n in firm and firm[n] != z and not (relaxed and (firm[n] == inlet or zinfo[z]["kind"] == "RES")):
                    continue
                if devices and not relaxed and p is not None and n in prov and prov[n] != inlet and prov[n] != z:
                    continue  # another zone's (provisional) territory
                seen.add((z, n))
                pv[(z, n)] = p
                if relaxed and zinfo[z]["kind"] == "RES":  # reservoir zone: out-of-band (provisional) nodes of any
                    cur = firm.get(n, prov.get(n))       # zone that it serves better; grows through its own nodes
                    take = (p is not None and n in prov and n not in firm and cur not in (None, z)
                            and miss(n, zhead[z]) < miss(n, zhead[cur]) - 1e-6)
                    crossable = n in prov or (n in firm and cur is not None and zinfo[cur]["kind"] == "RES"
                                              and ok(n, zhead[z]))
                    if p is not None and not take and cur != z and (not crossable or gap > C.get("band_relax_reach", reach)):
                        continue
                elif relaxed:  # inlet-zone nodes this device zone brings closer to the comfort band (and, with
                    cur = firm.get(n, prov.get(n))  # band_relax_reservoirs, out-of-band nodes of any reservoir zone);
                    stranded = (C.get("band_relax_reservoirs") and n in prov and n not in firm and cur is not None
                                and zinfo[cur]["kind"] == "RES")  # the zone grows only through nodes it takes
                    take = (p is not None and (cur in (inlet, z) or stranded)
                            and miss(n, zhead[z]) < miss(n, zhead[cur]) - 1e-6)
                    if p is not None and not take and cur != z and (cur != inlet or gap > reach):
                        continue  # beyond `reach` m of untaken inlet-zone main since the last taken node
                else:
                    take = p is None or ok(n, zhead[z])
                take = take and (p is None or allowed(n, z))
                if take:
                    got[n] = (z, d)
                elif not devices and allowed(n, z):
                    prov.setdefault(n, z)
                g2 = 0.0 if (p is None or n in got or firm.get(n, prov.get(n)) == z) else gap  # untaken run length
                for lj in adj[n]:
                    if passable(lj):
                        l = links[lj]
                        m = l["n2"] if l["n1"] == n else l["n1"]
                        heapq.heappush(pq, (d + l.get("length", 1.0), z, m, n, g2 + l.get("length", 1.0)))
            return got, pv

        def settle(got, pv, paths_firm=True):
            for n, (z, _) in sorted(got.items(), key=lambda kv: kv[1][1]):
                firm[n] = z
                m = pv.get((z, n))  # its path back to the supply joins the zone (unless held firmly by another);
                while m is not None and firm.get(m) in (None, z):  # round 1: provisionally, so devices may take
                    if paths_firm or ok(m, zhead[z]):                 # out-of-band path nodes
                        firm[m] = z
                    else:
                        prov[m] = z
                    m = pv.get((z, m))

        act = [n for n in self.sources if not nodes[n]["inactive"]]
        for n in act:
            zinfo.append(dict(zone=len(zinfo), supply=nodes[n]["id"], kind="RES", head=round(nodes[n]["elev"], 2),
                              _refs={str(pl[1]) for pl in nodes[n].get("src", [])}))
            zhead[len(zinfo) - 1] = nodes[n]["elev"]
        for z, r in enumerate(act):  # each reservoir owns its outlet main up to its first in-band node
            dist, prev, pq = {r: 0.0}, {r: None}, [(0.0, r)]
            while pq:
                d, n = heapq.heappop(pq)
                if d > dist[n]:
                    continue
                if n != r and ok(n, zhead[z]):
                    while n is not None and n not in locked:
                        firm[n] = z
                        locked.add(n)
                        n = prev[n]
                    break
                for lj in adj[n]:
                    if passable(lj):
                        l = links[lj]
                        m = l["n2"] if l["n1"] == n else l["n1"]
                        if d + l.get("length", 1.0) < dist.get(m, 1e18):
                            dist[m], prev[m] = d + l.get("length", 1.0), n
                            heapq.heappush(pq, (dist[m], m))
        got, allpv = grow([(i, n) for i, n in enumerate(act)])
        settle(got, allpv, paths_firm=False)
        seeded = set()
        lock_paths = C.get("band_lock_supply_paths", False)  # device supply paths also through other zones' nodes
        for _ in range(20):
            new = []
            for lj, l in enumerate(links):
                if l["kind"] not in ("PUMP", "PRV") or lj in seeded or l.get("closed"):
                    continue
                zi = firm.get(l["n1"], prov.get(l["n1"]))
                pin = C.get("band_device_inlet", {}).get(l["id"])  # configured inlet zone (by supply id)
                if pin:
                    zi = next((k["zone"] for k in zinfo if k["supply"] == pin), zi)
                if zi is None:
                    continue
                m, path = l["n1"], set()  # the device's supply path (inlet back to its zone's supply) stays in
                while m is not None and (firm.get(m) in (None, zi) or (lock_paths and m not in locked)):  # the inlet zone
                    firm[m] = zi
                    locked.add(m)
                    path.add(m)
                    m = allpv.get((zi, m))
                H = zhead[zi] + l["curve"][1] if l["kind"] == "PUMP" else \
                    min(zhead[zi], nodes[l["n2"]]["elev"] + C["prv_setting"])
                z = len(zinfo)
                zinfo.append(dict(zone=z, supply=l["id"], kind=l["kind"], head=round(H, 2), inlet_zone=zi,
                                  forbid={l["n1"]}, _refs=zinfo[zi]["_refs"], _path=path if lock_paths else set(),
                                  _inlet=l["n1"], _trunk=bool(l.get("trunk") or (tdn and l.get("diam", 0) >= tdn))))
                zhead[z] = H
                zinfo[-1]["seed"] = l["n2"]
                new.append((z, l["n2"]))
                seeded.add(lj)
            if not new:
                break
            got, pv = grow(new, devices=True)
            allpv.update(pv)
            settle(got, pv)
        # out-of-band nodes still held provisionally go to a device zone that brings them closer to the band
        dev = [(zi["zone"], zi["seed"]) for zi in zinfo if zi["kind"] != "RES"]
        if dev:
            got, pv = grow(dev, devices=True, relaxed=True)
            allpv.update(pv)
            for n, (z, _) in sorted(got.items(), key=lambda kv: kv[1][1]):
                m, inlet = n, zinfo[z]["inlet_zone"]
                while m is not None and m not in locked and (firm.get(m, prov.get(m)) in (inlet, z) or m in got):
                    firm[m] = z
                    prov.pop(m, None)
                    m = pv.get((z, m))
        relaxed_res = 0
        if C.get("band_relax_reservoirs"):  # out-of-band nodes stranded in a reservoir zone go to one that serves them
            got, pv = grow([(i, n) for i, n in enumerate(act)], devices=True, relaxed=True)
            allpv.update(pv)
            relaxed_res = sum(1 for n, (z, _) in got.items() if firm.get(n, prov.get(n)) != z)
            for n, (z, _) in sorted(got.items(), key=lambda kv: kv[1][1]):
                m = n
                while m is not None and m not in locked:
                    o = firm.get(m)
                    if o == z:
                        pass
                    elif m in prov and o is None:
                        prov[m] = z
                    elif o is not None and zinfo[o]["kind"] == "RES" and ok(m, zhead[z]) and allowed(m, z):
                        firm[m] = z  # an in-band reservoir-zone node on the way stays in band in the new zone
                    else:
                        break
                    m = pv.get((z, m))
        owner = dict(prov)
        owner.update(firm)
        self._band_state = dict(firm=dict(firm), prov=dict(prov), locked=set(locked), zinfo=zinfo)
        hinted_wrong = sum(1 for n, z in owner.items() if n in hint and not allowed(n, z))
        unserved = sum(1 for n in prov if n not in firm)
        # connectivity: (1) a reservoir-zone node cut off from its reservoir by a device zone gets its search path
        # back; (2) any node still cut off from its own zone's supply is released and joins the zone that reaches it
        seed_of = {i: n for i, n in enumerate(act)}
        seed_of.update({zi["zone"]: zi["seed"] for zi in zinfo if zi["kind"] != "RES"})

        def zone_reach(z, s0):
            r, st = {s0}, [s0]
            while st:
                n = st.pop()
                for lj in adj[n]:
                    if passable(lj):
                        l = links[lj]
                        m = l["n2"] if l["n1"] == n else l["n1"]
                        if m not in r and owner.get(m) == z:
                            r.add(m)
                            st.append(m)
            return r

        restored = 0
        for z in range(len(act) if C.get("band_restore_reservoir_paths", False) else 0):
            for _ in range(50):
                reach_z = zone_reach(z, seed_of[z])
                fixed = 0
                for n in [n for n, o in owner.items() if o == z and n not in reach_z]:
                    m = allpv.get((z, n))
                    while m is not None and m not in reach_z and owner.get(m, -1) >= len(act):
                        owner[m] = z
                        fixed += 1
                        m = allpv.get((z, m))
                restored += fixed
                if not fixed:
                    break
        ok_nodes = set()
        for z, s0 in seed_of.items():
            if owner.get(s0) == z or z < len(act):
                ok_nodes |= zone_reach(z, s0)
        released = [n for n in owner if n not in ok_nodes]
        for n in released:
            del owner[n]
        for strict in ((True, False) if hint else (False,)):  # nodes never reached join the nearest (compatible) zone
            frontier = collections.deque(owner)
            while frontier:
                n = frontier.popleft()
                for lj in adj[n]:
                    if passable(lj):
                        l = links[lj]
                        m = l["n2"] if l["n1"] == n else l["n1"]
                        if m not in owner and (not strict or allowed(m, owner[n])) and m not in zinfo[owner[n]].get("_path", ()):
                            owner[m] = owner[n]  # (a device zone never takes back its own supply path)
                            unserved += 1
                            frontier.append(m)
        rezoned = []
        for zi in zinfo:  # a device whose inlet now lies in another zone is fed from that zone
            if zi["kind"] != "RES" and lock_paths:
                o = owner.get(zi["_inlet"])
                if o is not None and o != zi["zone"] and o != zi["inlet_zone"]:
                    zi["inlet_zone"] = o
                    rezoned.append(zi["supply"])
        closed = 0
        hubs = C.get("band_close_station_hubs", False)  # station manifold pipes may separate zones too
        for l in links:
            if l["kind"] == "PIPE" and (not l.get("synthetic") or (hubs and l.get("station_hub"))) and not l.get("closed"):
                a_, b_ = owner.get(l["n1"]), owner.get(l["n2"])
                if a_ is not None and b_ is not None and a_ != b_:
                    l["closed"] = True
                    l["band_zone_boundary"] = True
                    closed += 1
        anchor = self.anchor_band_boundaries(owner, zhead, set(seed_of.values()) | locked, adj) \
            if C.get("band_anchor_valves") else None
        closed = sum(1 for l in links if l.get("band_zone_boundary") and l.get("closed"))
        cnt = collections.Counter(owner[n] for n in owner if nodes[n]["kind"] == "junction")
        idle = []
        for zi in zinfo:
            zi["nodes"] = cnt.get(zi["zone"], 0)
            zi.pop("forbid", None)
            zi.pop("seed", None)
            zi.pop("_refs", None)
            zi.pop("_path", None)
            zi.pop("_inlet", None)
            zi.pop("_trunk", None)
            if zi["kind"] == "PUMP" and zi["nodes"] == 0:  # a booster without a zone of its own would only circulate
                for l in links:
                    if l["id"] == zi["supply"]:
                        l["closed"] = True
                        idle.append(l["id"])
            if zi["kind"] == "PRV" and zi["nodes"] == 0 and C.get("band_close_idle"):  # a PRV without a zone of its
                for l in links:  # own between zoned nodes: it would link two zones or hunt inside one (no setting)
                    if l["id"] == zi["supply"] and owner.get(l["n1"]) is not None and owner.get(l["n2"]) is not None:
                        l["closed"] = True
                        idle.append(l["id"])
            if zi["kind"] == "RES" and zi["nodes"] == 0 and C.get("band_close_idle"):  # a reservoir without
                for l in links:  # a zone of its own would only raise the head of the zone its outlet joins
                    if l["kind"] == "PIPE" and l.get("synthetic") and zi["supply"] in (nodes[l["n1"]]["id"], nodes[l["n2"]]["id"]):
                        l["closed"] = True
                        idle.append(zi["supply"])
        if C.get("band_close_idle"):  # PRVs never seeded (no inlet zone when zones grew) between zoned nodes (one
            have = {zi["supply"] for zi in zinfo}  # next to an unzoned pocket may yet feed it: flip_devices_into_...)
            for l in links:
                if l["kind"] == "PRV" and l["id"] not in have and not l.get("closed") \
                        and owner.get(l["n1"]) is not None and owner.get(l["n2"]) is not None:
                    l["closed"] = True
                    idle.append(l["id"])
        self.node_band_zone = owner
        for n, z in owner.items():
            nodes[n]["band_zone"] = zinfo[z]["supply"]
        self.report["band_zones"] = dict(zones=zinfo, boundary_pipes_closed=closed, nodes_outside_band=unserved,
                                         nodes_restored_for_connectivity=restored,
                                         nodes_released_to_neighbour_zone=len(released),
                                         nodes_taken_by_reservoir_relaxed_pass=relaxed_res,
                                         pumps_closed_without_zone=[i for i in idle if i.startswith("PU")],
                                         **({"device_inlet_zone_changed": rezoned} if lock_paths else {}),
                                         **({"sources_and_prvs_closed_without_zone": [i for i in idle if not
                                             i.startswith("PU")]} if C.get("band_close_idle") else {}),
                                         **({"hinted_nodes": len(hint), "hinted_nodes_in_other_zone_after_growth":
                                             hinted_wrong} if hint else {}),
                                         **({"valve_anchoring": anchor} if anchor else {}))

    def anchor_band_boundaries(self, owner, zhead, fixed, adj):
        """Move inferred zone boundaries onto pipes that carry a real valve (CityInput.valves), and off pipes that
        carry a flow meter (CityInput.meters), by shifting single nodes to the neighbouring zone.

        A node moves only if (i) that reduces the number of boundary pipes at it without a valve (a pipe with a
        meter counts double), (ii) its static pressure under the new zone's head stays within the band widened by
        band_anchor_slack, (iii) it is not a supply/device node, and (iv) its old zone stays connected around it."""
        C, nodes, links = self.C, self.nodes, self.links
        pmin, pmax, slack = C["band_pmin"], C["band_pmax"], C.get("band_anchor_slack", 5.0)
        pipes = [li for li, l in enumerate(links) if l["kind"] == "PIPE" and not l.get("synthetic")]
        idx = SegIndex([links[li]["coords"] for li in pipes])

        def on_pipes(points):
            out = set()
            for xy in points:
                hit = idx.nearest(xy, C["valve_snap"])
                if hit:
                    out.add(pipes[hit[1]])
            return out

        vp, mp = on_pipes(self.inp.valves), on_pipes(self.inp.meters)

        def other(lj, n):
            return links[lj]["n2"] if links[lj]["n1"] == n else links[lj]["n1"]

        def bad(lj):
            return (lj not in vp) + (lj in mp)

        def inc(n):
            return [lj for lj in adj[n] if links[lj]["kind"] == "PIPE" and not links[lj].get("synthetic")
                    and (not links[lj].get("closed") or links[lj].get("band_zone_boundary"))]

        def bnd_score(n, z):
            return sum(bad(lj) for lj in inc(n) if owner.get(other(lj, n)) != z)

        def zone_ok_without(n, z):
            nb = [other(lj, n) for lj in inc(n) if owner.get(other(lj, n)) == z]
            if len(nb) <= 1:
                return True
            seen, st, want = {nb[0]}, [nb[0]], set(nb[1:])
            while st and want and len(seen) < 5000:
                m = st.pop()
                for lj in inc(m):
                    k = other(lj, m)
                    if k != n and k not in seen and owner.get(k) == z:
                        seen.add(k)
                        want.discard(k)
                        st.append(k)
            return not want

        def before():
            b = [li for li in pipes if links[li].get("band_zone_boundary") and links[li].get("closed")]
            return dict(boundary_pipes=len(b), on_valve=sum(1 for li in b if li in vp),
                        on_meter=sum(1 for li in b if li in mp))

        stats = dict(valves_on_pipes=len(vp), meters_on_pipes=len(mp), before=before())
        moved = 0
        for _ in range(C.get("band_anchor_passes", 10)):
            changed = False
            for li in pipes:
                l = links[li]
                if not (l.get("band_zone_boundary") and l.get("closed")) or not bad(li):
                    continue
                for n, keep in ((l["n2"], l["n1"]), (l["n1"], l["n2"])):
                    if n in fixed or nodes[n]["kind"] != "junction" or n not in owner or keep not in owner:
                        continue
                    if any(links[lj]["kind"] != "PIPE" or links[lj].get("synthetic") for lj in adj[n]):
                        continue
                    zf, zt = owner[n], owner[keep]
                    pr = zhead[zt] - nodes[n]["elev"]
                    if not (pmin - slack <= pr <= pmax + slack):
                        continue
                    if bnd_score(n, zt) >= bnd_score(n, zf) or not zone_ok_without(n, zf):
                        continue
                    owner[n] = zt
                    for lj in inc(n):
                        diff = owner.get(other(lj, n)) != zt
                        links[lj]["closed"] = diff
                        links[lj]["band_zone_boundary"] = diff
                    moved += 1
                    changed = True
                    break
            if not changed:
                break
        stats.update(nodes_moved=moved, after=before())
        return stats

    # ------------------------------------------------------------------ zones (optional; pipes carry "zone")
    def _zone_nodes(self):
        if not hasattr(self, "_zn"):
            zn = collections.defaultdict(set)
            for l in self.links:
                if l["kind"] == "PIPE" and not l.get("synthetic") and l.get("zone"):
                    zn[l["zone"]].update((l["n1"], l["n2"]))
            self._zn = zn
        return self._zn

    def node_zone(self, adj, n):
        """Zone label of a node: length-weighted majority of its incident real pipes."""
        w = collections.Counter()
        for li in adj[n]:
            l = self.links[li]
            if l["kind"] == "PIPE" and not l.get("synthetic") and l.get("zone"):
                w[l["zone"]] += l["length"]
        return w.most_common(1)[0][0] if w else None

    def zone_design_head(self, z, g):
        """Head for a source of zone z at ground g: ground + reservoir_level, raised (by at most design_max_raise)
        to give the zone's p90 ground design_min_pressure, lowered so its p10 ground sees <= design_max_static."""
        C = self.C
        zs = sorted(self.nodes[n]["elev"] for n in self._zone_nodes().get(z, ()))
        base = g + C["reservoir_level"]
        if not zs:
            return base
        p10, p90 = zs[int(0.1 * (len(zs) - 1))], zs[int(0.9 * (len(zs) - 1))]
        lo, hi = p90 + C["design_min_pressure"], p10 + C["design_max_static"]
        head = base
        if head > hi:
            head = max(hi, lo)
        if head < lo:
            head = min(lo, base + C["design_max_raise"])
        return head

    def zone_hgl(self, z):
        """Design HGL of zone z from the service standard: p90 ground + design_min_pressure, unless that puts the
        p10 ground above design_max_static; then the midpoint of the two limits. None if the zone is unknown."""
        C = self.C
        zs = sorted(self.nodes[n]["elev"] for n in self._zone_nodes().get(z, ()))
        if not zs:
            return None
        p10, p90 = zs[int(0.1 * (len(zs) - 1))], zs[int(0.9 * (len(zs) - 1))]
        lo, hi = p90 + C["design_min_pressure"], p10 + C["design_max_static"]
        return lo if lo <= hi else (lo + hi) / 2

    def _source_location(self, cand, hgl=None):
        """Node of `cand` on a main >= design_node_min_mm (fallback 150 mm, then any) for a source: the highest such
        node no higher than hgl - reservoir_level (where a reservoir at that level would sit), else the lowest."""
        adj = self._adj_cache
        for dmin in (self.C["design_node_min_mm"], 150, 0):
            pts = [n for n in cand if any(self.links[li]["kind"] == "PIPE" and not self.links[li].get("synthetic")
                                          and self.links[li]["diam"] >= dmin for li in adj[n])]
            if pts:
                if hgl is None:
                    return max(pts, key=lambda n: (self.nodes[n]["elev"], -n))
                below = [n for n in pts if self.nodes[n]["elev"] <= hgl - self.C["reservoir_level"]]
                if below:
                    return max(below, key=lambda n: (self.nodes[n]["elev"], -n))
                return min(pts, key=lambda n: (self.nodes[n]["elev"], n))
        return None

    def is_zone(self, z):
        """Whether label z names a pressure zone, not e.g. the site code of a valve or pump station."""
        return bool(z) and re.fullmatch(self.C.get("zone_label_pattern", ".*"), str(z)) is not None

    # 9a-. (option zone_levels_from_sources) one level per zone:
    #   a zone with a located reservoir (not a bulk point, whose own level is unknown) that feeds at least
    #     stranded_source_km of main has that reservoir's level, also in its cut-off fragments;
    #   a bulk point, or merged site of bulk points, that could not be given a zone's level (its pipes carry only a site
    #     code, or the site merges several points) gets that of the zone with most main in the area it feeds, at least
    #     its ground + reservoir_level.
    def level_zone_sources(self):
        C, nodes, links = self.C, self.nodes, self.links
        adj = self.adjacency()

        def fed(at):
            """{zone: m of main} of the area around node `at`, over open pipes; None for pipes without a zone."""
            length, seen, stack = collections.Counter(), {at}, [at]
            while stack:
                n = stack.pop()
                for li in adj[n]:
                    l = links[li]
                    if l.get("closed") or l["kind"] != "PIPE" or l.get("synthetic"):
                        continue
                    length[l["zone"] if self.is_zone(l.get("zone")) else None] += l["length"] / 2  # seen from both ends
                    m = l["n2"] if l["n1"] == n else l["n1"]
                    if m not in seen:
                        seen.add(m)
                        stack.append(m)
            return length
        known, bulk = collections.defaultdict(list), []
        for s in self.sources:
            at = next(links[li]["n2"] for li in adj[s])
            z, points = self.node_zone(adj, at), nodes[s]["src"]
            if any(len(p) < 5 or p[4] != "zone" for p in points):
                if self.is_zone(z) and sum(fed(at).values()) >= 1000 * C.get("stranded_source_km", 0):
                    known[z].append(nodes[s]["elev"])
            elif not self.is_zone(z) or len(points) > 1:
                bulk.append((s, at))
        self._known_levels = {z: max(v) for z, v in known.items()}
        moved = []
        for s, at in bulk:
            km = {k: v for k, v in fed(at).items() if k}
            z = min(km, key=lambda k: (-km[k], k)) if km else None
            h = self.zone_head(z)
            if h is None:
                continue
            head = round(float(max(h, nodes[s]["ground"] + C["reservoir_level"])), 2)
            if head != nodes[s]["elev"]:
                moved.append(dict(source=nodes[s]["id"], zone=z, head_before=float(nodes[s]["elev"]), head=head))
                nodes[s]["elev"] = head
                self.report["reservoirs"][nodes[s]["id"]]["head"] = head
        self.report["zone_levels"] = dict(from_reservoirs={z: float(h) for z, h in sorted(self._known_levels.items())},
                                          bulk_points=moved)

    def zone_head(self, z):
        """Level of zone z: that of its located reservoir if known (level_zone_sources), else the design head, raised
        with zone_head_floor to give the zone's p90 ground design_min_pressure. The floor is only used where one level
        can serve the zone, i.e. does not put its p10 ground above design_max_static."""
        known = getattr(self, "_known_levels", None)
        if known and z in known:
            return known[z]
        h = self.zone_design_level(z)
        if h is None or known is None or not self.C.get("zone_head_floor", False) or not self.is_zone(z):
            return h
        C, zs = self.C, sorted(self.nodes[n]["elev"] for n in self._zone_nodes().get(z, ()))
        lo = zs[int(0.9 * (len(zs) - 1))] + C["design_min_pressure"]
        if h < lo <= zs[int(0.1 * (len(zs) - 1))] + C["design_max_static"]:
            self.report.setdefault("zone_levels_raised", {})[z] = [round(float(h), 2), round(float(lo), 2)]
            return round(lo, 2)
        return h

    def zone_design_level(self, z):
        """Design head of zone z, evaluated at the zone's highest trunk node (used for bulk points and PRVs)."""
        if z is None:
            return None
        if not hasattr(self, "_zh"):
            self._zh = {}
        if z not in self._zh:
            rule = self.C.get("zone_head_rule", "highest_trunk")
            if rule == "design_hgl":
                h = self.zone_hgl(z)
                self._zh[z] = None if h is None else round(h, 2)
            elif rule == "highest_trunk_raw":
                self._adj_cache = self.adjacency()
                n = self._source_location(self._zone_nodes().get(z, set()))
                self._zh[z] = None if n is None else round(self.nodes[n]["elev"] + self.C["reservoir_level"], 2)
            else:
                self._adj_cache = self.adjacency()
                n = self._source_location(self._zone_nodes().get(z, set()))
                self._zh[z] = None if n is None else round(self.zone_design_head(z, self.nodes[n]["elev"]), 2)
        return self._zh[z]

    # 9a. zone design sources: every connected fragment of a zone (open pipes; PRVs and pumps separate) with at
    #     least zone_source_min_km of main and no source gets a fixed-head source at its highest trunk node.
    def zone_design_sources(self):
        C, nodes, links = self.C, self.nodes, self.links
        adj = self.adjacency()
        self._adj_cache = adj
        src = set(self.sources)
        seen, added = set(), []
        for start in range(len(nodes)):
            if start in seen or nodes[start]["kind"] != "junction" or not adj[start]:
                continue
            comp, stack, km, has_src = {start}, [start], 0.0, False
            seen.add(start)
            while stack:
                n = stack.pop()
                for li in adj[n]:
                    l = links[li]
                    if l.get("closed") or l["kind"] in ("PRV", "PUMP"):
                        continue
                    m = l["n2"] if l["n1"] == n else l["n1"]
                    if m in src:
                        if not nodes[m].get("inactive"):
                            has_src = True
                        continue
                    if l["kind"] == "PIPE" and not l.get("synthetic"):
                        km += l["length"] / 2000  # each pipe is seen from both ends
                    if m not in comp:
                        comp.add(m)
                        seen.add(m)
                        stack.append(m)
            if has_src or km < C["zone_source_min_km"]:
                continue
            z = collections.Counter(self.node_zone(adj, x) for x in comp).most_common(1)[0][0]
            rule = C.get("zone_head_rule", "highest_trunk")
            if rule in ("design_hgl", "highest_trunk_raw"):
                hgl = self.zone_hgl(z) if rule == "design_hgl" else self.zone_head(z)
                n = self._source_location(comp, hgl)
                if n is None or hgl is None:
                    continue
                head = round(max(hgl, nodes[n]["elev"] + C["reservoir_level"]), 2)
            else:
                n = self._source_location(comp)
                if n is None:
                    continue
                head = round(self.zone_design_head(z, nodes[n]["elev"]), 2)
            ref = re.sub(r"[^A-Za-z0-9]", "", str(z or "Z"))[:20]
            rid = f"ZS_{ref}"
            k = 1
            while any(nd["id"] == rid for nd in nodes):
                k += 1
                rid = f"ZS_{ref}_{k}"
            xy = nodes[n]["xy"]
            rn = self.new_node((xy[0] + 1.0, xy[1]), kind="reservoir", elev_=head, ident=rid[:31])
            nodes[rn].update(ground=nodes[n]["elev"], src=[("DESIGN-HEAD ZONE SOURCE", z)], inactive=False)
            dmax = max([links[li]["diam"] for li in adj[n] if links[li]["kind"] == "PIPE"] or [300])
            links.append(dict(id=f"L_{rid}"[:31], kind="PIPE", n1=rn, n2=n, diam=dmax, C=130.0, length=1.0,
                              coords=[nodes[rn]["xy"], xy], closed=False, mat="ASSUMED", synthetic=True,
                              cv=C["sources_outflow_only"]))
            self.sources.append(rn)
            added.append([rid, z, round(km, 1), nodes[n]["elev"], head])
        self.report["zone_design_sources"] = added

    def set_prv_settings_from_zones(self):  # noqa: D401
        """PRV setting = downstream zone head - downstream node elevation, within prv_setting_bounds."""
        lo, hi = self.C["prv_setting_bounds"]
        adj = self.adjacency()
        n_set = 0
        for l in self.KL:
            if l["kind"] != "PRV":
                continue
            zh = self.zone_head(self.node_zone(adj, l["n2"]) or self.node_zone(adj, l["n1"]))
            if zh is None:
                continue
            l["setting"] = round(min(hi, max(lo, zh - self.nodes[l["n2"]]["elev"])), 1)
            n_set += 1
        self.report["prv_settings_from_zones"] = n_set

    # 9b. inferred pressure-zone separation: sources whose heads differ by more than zone_dz must not share
    #     an open path. Close one pipe on the path where the ground crosses the middle of the band in which
    #     either zone could serve it.
    def zone_separation(self):
        C, nodes, links = self.C, self.nodes, self.links
        act = sorted([n for n in self.sources if not nodes[n]["inactive"]], key=lambda n: -nodes[n]["elev"])
        closed_here = []
        for _ in range(3000):
            adj_ = self.adjacency()
            found = False
            for H in act:
                hH = nodes[H]["elev"]
                dist, prev, pq, hit = {H: 0.0}, {H: None}, [(0.0, H)], None
                while pq:
                    dd, n = heapq.heappop(pq)
                    if dd > dist[n]:
                        continue
                    if n != H and nodes[n]["kind"] == "reservoir":
                        if not nodes[n]["inactive"] and hH - nodes[n]["elev"] > C["zone_dz"]:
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
                z_cut = ((hH - C["zone_pmax"]) + (hL - C["zone_pmin"])) / 2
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
                u = H  # orientation along the path: H side (u) -> low side (m)
                for lj in path:
                    l = links[lj]
                    m = l["n2"] if l["n1"] == u else l["n1"]
                    if lj == pick:
                        break
                    u = m
                l = links[pick]
                if C["zone_boundary_as_prv"]:
                    xm = nodes[m]["xy"]
                    xa = (xm[0] + 0.5, xm[1])
                    na = self.new_node(xa, elev_=nodes[m]["elev"])
                    nb = self.new_node((xm[0] + 1.0, xm[1]), elev_=nodes[m]["elev"])
                    if l["n1"] == m:
                        l["n1"] = na
                        l["coords"] = [xa] + l["coords"][1:]
                    else:
                        l["n2"] = na
                        l["coords"] = l["coords"][:-1] + [xa]
                    hset = hL - C["zone_prv_offset"]
                    links.append(dict(id=f"ZPRV_{len(closed_here) + 1}", kind="PRV", n1=na, n2=nb, diam=l["diam"],
                                      setting=round(max(1.0, hset - nodes[m]["elev"]), 2),
                                      coords=[xa, nodes[nb]["xy"]], src=[("INFERRED_ZONE_BOUNDARY", None)],
                                      inferred=True))
                    links.append(dict(id=f"ZL_{len(closed_here) + 1}", kind="PIPE", n1=nb, n2=m, diam=l["diam"],
                                      C=l["C"], length=1.0, coords=[nodes[nb]["xy"], xm], closed=False,
                                      mat="ASSUMED", synthetic=True))
                else:
                    l["closed"] = True
                closed_here.append([nodes[H]["id"], nodes[hit]["id"], l["id"], round(z_cut, 1)])
                found = True
                break
            if not found:
                break
        return closed_here

    # 9c. no orphaned pockets: junctions cut off from every active source by closed pipes get the closed
    #     pipe linking them back to the supplied network reopened.
    def reconnect_orphans(self):
        nodes, links = self.nodes, self.links
        reopened = []
        for _ in range(1000):
            adj_ = self.adjacency()
            reach = set()
            stack = [n for n in self.sources if not nodes[n]["inactive"]]
            reach.update(stack)
            directed = self.C.get("reconnect_directional", False)  # devices and check valves pass one way only, and
                                                                    # the largest closed pipe is reopened first
            while stack:
                n = stack.pop()
                for lj in adj_[n]:
                    l = links[lj]
                    if l.get("closed") or (directed and (l["kind"] != "PIPE" or l.get("cv")) and l["n1"] != n):
                        continue
                    m = l["n2"] if l["n1"] == n else l["n1"]
                    if m not in reach:
                        reach.add(m)
                        stack.append(m)
            cand = [lj for lj, l in enumerate(links) if l["kind"] == "PIPE" and l.get("closed")
                    and not l.get("synthetic") and not l.get("station_internal")
                    and ((l["n1"] in reach) != (l["n2"] in reach))]
            if not cand:
                break
            lj = max(cand, key=lambda x: links[x]["diam"]) if directed else cand[0]
            links[lj]["closed"] = False
            reopened.append(links[lj]["id"])
        return reopened

    # 10. keep components that contain a source
    def keep_sourced_components(self):
        nodes, links, report = self.nodes, self.links, self.report
        u = UF(len(nodes))
        for l in links:
            if not l.get("station_internal"):  # replaced station pipework is dropped with any nodes only it joins
                u.u(l["n1"], l["n2"])
        src_roots = {u.f(n) for n in self.sources}
        comp_km = collections.defaultdict(float)
        for l in links:
            if l["kind"] == "PIPE":
                comp_km[u.f(l["n1"])] += l["length"] / 1000
        if self.C["keep_only_sourced_components"]:
            self.keep_node = [u.f(n) in src_roots for n in range(len(nodes))]
        else:
            self.keep_node = [True] * len(nodes)
        dropped = sorted(((round(km, 2), r) for r, km in comp_km.items() if r not in src_roots), reverse=True)
        report["components_total"] = len(comp_km)
        report["components_kept"] = len([r for r in comp_km if r in src_roots])
        report["dropped_components_km_top10"] = [d[0] for d in dropped[:10]]
        report["dropped_km_total"] = round(sum(d[0] for d in dropped), 1)

    # 11. demands: customers -> end nodes of nearest kept pipe (split by position), KPI-calibrated volumes
    def allocate_demands(self):
        C, nodes, links, keep_node = self.C, self.nodes, self.links, self.keep_node
        kept_pipes = [li for li, l in enumerate(links)
                      if l["kind"] == "PIPE" and not l.get("synthetic") and keep_node[l["n1"]]]
        net_idx = SegIndex([links[li]["coords"] for li in kept_pipes])
        mstat = collections.Counter()
        alloc = []  # (n1, n2, position, class, weight)
        wsum = collections.Counter()
        for cu in self.inp.customers:
            if "skip" in cu:
                mstat[cu["skip"]] += 1
                continue
            hit = net_idx.nearest(cu["xy"], C["meter_snap"])
            if not hit:
                mstat["no kept main within snap distance"] += 1
                continue
            d, jj, k, t, q, ch = hit
            l = links[kept_pipes[jj]]
            cls = cu["cls"]
            alloc.append((l["n1"], l["n2"], ch / max(plen(l["coords"]), 1e-9), cls, cu.get("w", 1.0)))
            mstat[f"allocated {cls}"] += 1
            wsum[cls] += cu.get("w", 1.0)
        # unbilled authorised use (sourced - billed - losses) is scaled pro rata onto customer demand
        billed = C["residential_ML"] + C["nonresidential_ML"]
        other = max(0.0, C["sourced_ML"] - billed - C["losses_ML"])
        scale = (billed + other) / billed
        q_cls = {"RES": C["residential_ML"] * scale * ML_TO_LPS / max(1e-9, wsum["RES"] or 1),
                 "NR": C["nonresidential_ML"] * scale * ML_TO_LPS / max(1e-9, wsum["NR"] or 1)}  # per unit weight
        for nd in nodes:
            nd["dem"] = {"RES": 0.0, "NR": 0.0, "LOSS": 0.0}
        for n1, n2, w_, cls, wt in alloc:
            nodes[n1]["dem"][cls] += q_cls[cls] * wt * (1 - w_)
            nodes[n2]["dem"][cls] += q_cls[cls] * wt * w_
        # losses: uniform per metre of kept main, half to each end node. (option losses_iwa = [per km of main, per
        # connection]) in proportion to these weights, e.g. [18, 0.8], the L/day per m of pressure of the IWA formula for
        # unavoidable real losses (its third term, private pipe between boundary and meter, is not in the data)
        loss_total = C["losses_ML"] * ML_TO_LPS
        at_connections = 0.0
        if C.get("losses_iwa") and alloc:
            w_main, w_conn = C["losses_iwa"]
            main = w_main * sum(links[li]["length"] for li in kept_pipes) / 1000
            at_connections = loss_total * w_conn * len(alloc) / (main + w_conn * len(alloc))
            for n1, n2, w_, _cls, _wt in alloc:
                nodes[n1]["dem"]["LOSS"] += at_connections / len(alloc) * (1 - w_)
                nodes[n2]["dem"]["LOSS"] += at_connections / len(alloc) * w_
        km_kept = sum(links[li]["length"] for li in kept_pipes)
        for li in kept_pipes:
            l = links[li]
            qd = (loss_total - at_connections) * l["length"] / km_kept
            nodes[l["n1"]]["dem"]["LOSS"] += qd / 2
            nodes[l["n2"]]["dem"]["LOSS"] += qd / 2
        for nd in nodes:
            nd["demand"] = sum(nd["dem"].values())
        self.report["meters"] = dict(mstat)
        self.report["demand_Lps"] = dict(
            residential_per_meter=round(q_cls["RES"], 5), nonres_per_meter=round(q_cls["NR"], 4),
            unbilled_authorised_scale=round(scale, 3), losses_total=round(loss_total, 1),
            losses_L_per_km_per_s=round(loss_total / (km_kept / 1000), 4))
        self.report["total_base_demand_Lps"] = round(sum(nd["demand"] for nd in nodes if nd["kind"] == "junction"), 1)

    # 12. kept elements and unique link ids
    def finalise(self):
        nodes, links, keep_node = self.nodes, self.links, self.keep_node
        K = [n for n in range(len(nodes)) if keep_node[n]]
        KL = [l for l in links if keep_node[l["n1"]] and keep_node[l["n2"]]]
        used = {l["n1"] for l in KL} | {l["n2"] for l in KL}
        self.K = [n for n in K if n in used]
        self.KL = KL
        seen_ids = collections.Counter()
        for l in KL:
            seen_ids[l["id"]] += 1
            if seen_ids[l["id"]] > 1:
                l["id"] = f"{l['id'][:27]}_{seen_ids[l['id']]}"

    def model_summary(self):
        nodes, K, KL = self.nodes, self.K, self.KL
        return dict(
            junctions=sum(1 for n in K if nodes[n]["kind"] == "junction"),
            reservoirs=sum(1 for n in K if nodes[n]["kind"] == "reservoir" and "tank" not in nodes[n]),
            **({"tanks": sum(1 for n in K if "tank" in nodes[n])} if any("tank" in nodes[n] for n in K) else {}),
            pipes=sum(1 for l in KL if l["kind"] == "PIPE"),
            closed_pipes=sum(1 for l in KL if l["kind"] == "PIPE" and l["closed"]),
            pumps=sum(1 for l in KL if l["kind"] == "PUMP"),
            prvs=sum(1 for l in KL if l["kind"] == "PRV"),
            pipe_km=round(sum(l["length"] for l in KL if l["kind"] == "PIPE" and not l.get("synthetic")) / 1000, 1),
            base_demand_Lps=round(sum(nodes[n]["demand"] for n in K if nodes[n]["kind"] == "junction"), 1),
        )
