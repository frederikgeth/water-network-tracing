"""City-agnostic network builder: canonical assets -> EPANET-ready nodes and links.

A city adapter supplies a CityInput (see `wntrace.schema`); every hydraulic quantity not in the GIS
is an assumption taken from the city's `[build]` configuration.
"""
import collections
import heapq
import math
import re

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
        if self.C.get("zone_design_sources", False):
            self.zone_design_sources()
        self.report["zone_separation_closures"] = self.zone_separation() if self.C["infer_zone_boundaries"] else []
        self.report["closed_pipes_reopened_to_avoid_orphans"] = self.reconnect_orphans()
        self.keep_sourced_components()
        self.allocate_demands()
        self.finalise()
        return self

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
        res_sites = cluster_points([(xy, pl) for xy, pl, k in src_items if k != "WTP"], C["structure_cluster"])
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
        report["inactive_sources"] = [nodes[n]["id"] for n in sources if nodes[n]["inactive"]]

    # 8. pumps and PRVs: insert a link between the device node and one incident pipe
    def place_devices(self):
        C, nodes, links = self.C, self.nodes, self.links
        adj = self.adjacency()
        wtp_nodes = {n for n in self.sources if nodes[n]["id"].startswith("WTP")}
        dev_report = collections.Counter()
        for dv in self.devices:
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
                                  coords=[nodes[up]["xy"], nodes[dn]["xy"]], src=dv["src"]))
                dev_report["PRV placed"] += 1
        self.report["devices"] = dict(dev_report)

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
                    links[x]["closed"] = True
                    vstat["closed smallest pipe at node (valve at junction)"] += 1
        self.report["closed_valves"] = dict(vstat)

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

    def zone_head(self, z):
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
            cand = [lj for lj, l in enumerate(links) if l["kind"] == "PIPE" and l.get("closed")
                    and not l.get("synthetic") and ((l["n1"] in reach) != (l["n2"] in reach))]
            if not cand:
                break
            lj = cand[0]
            links[lj]["closed"] = False
            reopened.append(links[lj]["id"])
        return reopened

    # 10. keep components that contain a source
    def keep_sourced_components(self):
        nodes, links, report = self.nodes, self.links, self.report
        u = UF(len(nodes))
        for l in links:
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
        alloc = []  # (n1, n2, w, class)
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
            alloc.append((l["n1"], l["n2"], ch / max(plen(l["coords"]), 1e-9), cls))
            mstat[f"allocated {cls}"] += 1
        # unbilled authorised use (sourced - billed - losses) is scaled pro rata onto customer demand
        billed = C["residential_ML"] + C["nonresidential_ML"]
        other = max(0.0, C["sourced_ML"] - billed - C["losses_ML"])
        scale = (billed + other) / billed
        q_cls = {"RES": C["residential_ML"] * scale * ML_TO_LPS / max(1, mstat["allocated RES"]),
                 "NR": C["nonresidential_ML"] * scale * ML_TO_LPS / max(1, mstat["allocated NR"])}
        for nd in nodes:
            nd["dem"] = {"RES": 0.0, "NR": 0.0, "LOSS": 0.0}
        for n1, n2, w_, cls in alloc:
            nodes[n1]["dem"][cls] += q_cls[cls] * (1 - w_)
            nodes[n2]["dem"][cls] += q_cls[cls] * w_
        # losses: uniform per metre of kept main, half to each end node
        loss_total = C["losses_ML"] * ML_TO_LPS
        km_kept = sum(links[li]["length"] for li in kept_pipes)
        for li in kept_pipes:
            l = links[li]
            qd = loss_total * l["length"] / km_kept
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
            reservoirs=sum(1 for n in K if nodes[n]["kind"] == "reservoir"),
            pipes=sum(1 for l in KL if l["kind"] == "PIPE"),
            closed_pipes=sum(1 for l in KL if l["kind"] == "PIPE" and l["closed"]),
            pumps=sum(1 for l in KL if l["kind"] == "PUMP"),
            prvs=sum(1 for l in KL if l["kind"] == "PRV"),
            pipe_km=round(sum(l["length"] for l in KL if l["kind"] == "PIPE" and not l.get("synthetic")) / 1000, 1),
            base_demand_Lps=round(sum(nodes[n]["demand"] for n in K if nodes[n]["kind"] == "junction"), 1),
        )
