"""Structural checks that need no solver: can every demand be fed, is every head determined, does every device matter?

They matter most for optimisation use. EPANET shuts devices off and carries on with a warning; an optimisation model
has no such escape. Standard library only; works on a committed .inp (`Net.from_inp`) or on a Builder (`Net.from_builder`).

A zone is a set of nodes joined by pipes that are not closed (check-valve pipes count as joined). Pumps, PRVs and
closed pipes are zone boundaries.
"""
import collections

STUB_MAX_NODES = 2   # a zone of at most this many nodes is a device stub
SHORT_PIPE_M = 1.0


class Net:
    """demand: {junction: base demand, L/s}; head: {reservoir or tank: head, m}; links: dicts with id, kind (PIPE, PUMP or
    another EPANET valve type), n1, n2, closed, and for pipes cv and length, for pumps shutoff (m, or None).
    `from_inp` also reads elev: {junction: m}, the diameter of pipes (diam, mm) and the setting of valves."""

    def __init__(self, demand, head, links, elev=None):
        self.demand, self.head, self.links, self.elev = demand, head, links, elev or {}

    @classmethod
    def from_inp(cls, path):
        """Read a model written by `wntrace.write` (L/s). Tanks added to it count as sources at their initial level."""
        sec = collections.defaultdict(list)
        name = None
        with open(path) as f:
            for line in f:
                line = line.split(";")[0].strip()
                if line.startswith("["):
                    name = line.strip("[]").upper()
                elif line:
                    sec[name].append(line.split())
        demand = {r[0]: float(r[2]) if len(r) > 2 else 0.0 for r in sec["JUNCTIONS"]}
        elev = {r[0]: float(r[1]) for r in sec["JUNCTIONS"]}
        rows = collections.defaultdict(float)
        for r in sec["DEMANDS"]:
            rows[r[0]] += float(r[1])
        demand.update(rows)  # [DEMANDS] replaces the [JUNCTIONS] demand
        head = {r[0]: float(r[1]) for r in sec["RESERVOIRS"]}
        head.update({r[0]: float(r[1]) + (float(r[2]) if len(r) > 2 else 0.0) for r in sec["TANKS"]})
        closed = {r[0] for r in sec["STATUS"] if r[1].upper() == "CLOSED"}
        curves = collections.defaultdict(list)
        for r in sec["CURVES"]:
            curves[r[0]].append((float(r[1]), float(r[2])))
        links = []
        for r in sec["PIPES"]:
            st = r[7].upper() if len(r) > 7 else "OPEN"
            links.append(dict(id=r[0], kind="PIPE", n1=r[1], n2=r[2], length=float(r[3]), diam=float(r[4]), cv=st == "CV",
                              closed=st == "CLOSED" or r[0] in closed))
        for r in sec["PUMPS"]:
            par = {k.upper(): v for k, v in zip(r[3::2], r[4::2])}
            links.append(dict(id=r[0], kind="PUMP", n1=r[1], n2=r[2], closed=r[0] in closed,
                              shutoff=shutoff_head(curves.get(par.get("HEAD"), []))))
        for r in sec["VALVES"]:
            links.append(dict(id=r[0], kind=r[4].upper(), n1=r[1], n2=r[2], closed=r[0] in closed,
                              setting=float(r[5])))
        return cls(demand, head, links, elev)

    @classmethod
    def from_builder(cls, b):
        nid = [nd["id"] for nd in b.nodes]
        demand = {nid[n]: b.nodes[n]["demand"] for n in b.K if b.nodes[n]["kind"] == "junction"}
        head = {nid[n]: b.nodes[n]["elev"] for n in b.K if b.nodes[n]["kind"] == "reservoir"}
        links = [dict(id=l["id"], kind=l["kind"], n1=nid[l["n1"]], n2=nid[l["n2"]], closed=bool(l.get("closed")),
                      cv=bool(l.get("cv")), length=l.get("length"),
                      shutoff=shutoff_head(l.get("points") or [l["curve"]]) if l["kind"] == "PUMP" else None) for l in b.KL]
        return cls(demand, head, links)

    def zones(self):
        """{node: zone representative}"""
        parent = {n: n for n in (*self.demand, *self.head)}

        def find(n):
            while parent[n] != n:
                parent[n] = parent[parent[n]]
                n = parent[n]
            return n
        for l in self.links:
            if l["kind"] == "PIPE" and not l["closed"]:
                parent[find(l["n1"])] = find(l["n2"])
        return {n: find(n) for n in parent}


def shutoff_head(points):
    """Head at zero flow. EPANET extends a one-point curve to 4/3 of its design head."""
    if not points:
        return None
    if len(points) == 1:
        return 4 / 3 * points[0][1]
    return max(h for _, h in points)


def reachable(links, sources):
    """Nodes that water can reach: along open pipes either way, along check valves, pumps and valves forwards only."""
    out = collections.defaultdict(list)
    for l in links:
        if l.get("closed"):
            continue
        out[l["n1"]].append(l["n2"])
        if l["kind"] == "PIPE" and not l.get("cv"):
            out[l["n2"]].append(l["n1"])
    todo = list(sources)
    reach = set(todo)
    while todo:
        for m in out.get(todo.pop(), ()):
            if m not in reach:
                reach.add(m)
                todo.append(m)
    return reach


def pockets(links, outside):
    """Groups of the nodes `outside` (a set) that are joined by open links of any kind and direction."""
    adj = collections.defaultdict(list)
    for l in links:
        if not l.get("closed") and l["n1"] in outside and l["n2"] in outside:
            adj[l["n1"]].append(l["n2"])
            adj[l["n2"]].append(l["n1"])
    seen, out = set(), []
    for s in sorted(outside):
        if s in seen:
            continue
        seen.add(s)
        todo, group = [s], []
        while todo:
            n = todo.pop()
            group.append(n)
            for m in adj.get(n, ()):
                if m not in seen:
                    seen.add(m)
                    todo.append(m)
        out.append(sorted(group))
    return out


def unfeedable_pockets(net):
    """Junctions no reservoir can feed, by pocket, with the open devices that point out of each pocket."""
    outside = set(net.demand) - reachable(net.links, net.head)
    groups = pockets(net.links, outside)
    of = {n: i for i, g in enumerate(groups) for n in g}
    devices = collections.defaultdict(list)
    for l in net.links:
        if l["kind"] != "PIPE" and not l["closed"] and l["n1"] in of and l["n2"] not in of:
            devices[of[l["n1"]]].append(l["id"])
    return [dict(nodes=g, demand_Lps=round(sum(net.demand[n] for n in g), 6), outbound_devices=devices[i])
            for i, g in enumerate(groups)]


def structural_checks(net, list_max=10):
    """All checks as one JSON-ready dict. Node lists are cut to `list_max`; the counts are complete."""
    zone = net.zones()
    size, demand, heads = collections.Counter(), collections.Counter(), collections.defaultdict(list)
    members = collections.defaultdict(list)
    for n, z in zone.items():
        if n in net.head:
            heads[z].append(net.head[n])
        else:
            size[z] += 1
            demand[z] += net.demand[n]
            members[z].append(n)
    feeding, devices, bypassed = collections.defaultdict(list), collections.Counter(), collections.defaultdict(list)
    lift, lift_assessed = [], 0
    for l in net.links:
        if l["kind"] == "PIPE" or l["closed"]:
            continue
        kind = "pumps" if l["kind"] == "PUMP" else "valves"
        z1, z2 = zone[l["n1"]], zone[l["n2"]]
        devices[kind] += 1
        if z1 == z2:
            bypassed[kind].append(l["id"])
            continue
        feeding[z2].append(l["id"])
        # Static lift is known only between two zones with reservoirs. If even the lowest reservoir downstream is out
        # of reach from the highest one upstream, the pump never runs.
        if kind == "pumps" and l["shutoff"] is not None and heads[z1] and heads[z2]:
            lift_assessed += 1
            dz = min(heads[z2]) - max(heads[z1])
            if dz > l["shutoff"]:
                lift.append(dict(pump=l["id"], static_lift_m=round(dz, 1), shutoff_m=round(l["shutoff"], 1)))
    floating = [dict(junctions=size[z], demand_Lps=round(demand[z], 6), fed_by=sorted(feeding[z]),
                     nodes=sorted(members[z])[:list_max])
                for z in members if not heads[z]]
    floating.sort(key=lambda z: (-z["junctions"], z["nodes"]))
    unfed = unfeedable_pockets(net)
    pipes = [l for l in net.links if l["kind"] == "PIPE"]
    pairs = collections.Counter(frozenset((l["n1"], l["n2"])) for l in pipes)
    return collections.OrderedDict(
        unfeedable_demand_Lps=round(sum(p["demand_Lps"] for p in unfed), 6),
        unfeedable_pockets=[dict(p, junctions=len(p["nodes"]), nodes=p["nodes"][:list_max]) for p in unfed],
        zones=len(set(zone.values())),
        zones_without_reservoir=len(floating),
        zones_without_reservoir_junctions=sum(z["junctions"] for z in floating),
        zones_without_reservoir_demand_Lps=round(sum(z["demand_Lps"] for z in floating), 1),
        zones_without_reservoir_stubs=sum(z["junctions"] <= STUB_MAX_NODES for z in floating),
        zones_without_reservoir_or_demand=sum(z["demand_Lps"] == 0 for z in floating),
        zones_without_reservoir_or_demand_above_stub=sum(
            z["demand_Lps"] == 0 and z["junctions"] > STUB_MAX_NODES for z in floating),
        open_pumps=devices["pumps"], bypassed_pumps=sorted(bypassed["pumps"]),
        open_valves=devices["valves"], bypassed_valves=sorted(bypassed["valves"]),
        pumps_lift_assessed=lift_assessed,
        pumps_below_static_lift=sorted(lift, key=lambda p: -p["static_lift_m"]),
        pipes=len(pipes), pipes_under_1m=sum(l["length"] < SHORT_PIPE_M for l in pipes),
        parallel_pipe_pairs=sum(k > 1 for k in pairs.values()),
        floating_zones=floating)
