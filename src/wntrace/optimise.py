"""Optimisation variant of a city model: `<city>_opt.inp`, written when city.toml has an `[opt]` table.

The base model answers "is this network plausible?". Used as an optimisation test case it has parts that carry no
decision or leave a head undetermined (issue #4). The variant starts from the finished base Builder and changes it
step by step; every change is listed in `<city>_opt_report.json`. The base model is never touched.
"""
import collections
import heapq
import json
import math
import os
import re
import tempfile
import warnings

from .structure import Net, structural_checks
from .write import write_inp

DEVICES = ("PUMP", "PRV")


def _customers(nd):
    return nd["dem"]["RES"] + nd["dem"]["NR"]


def _drop_links(b, gone):
    """Remove the links in `gone` (by identity) and every node left without a link."""
    ids = {id(l) for l in gone}
    b.KL = [l for l in b.KL if id(l) not in ids]
    used = {n for l in b.KL for n in (l["n1"], l["n2"])}
    b.K = [n for n in b.K if n in used]


def _move_demand(b, src, dst):
    for k, v in b.nodes[src]["dem"].items():
        b.nodes[dst]["dem"][k] += v
        b.nodes[src]["dem"][k] = 0.0
    b.nodes[dst]["demand"] += b.nodes[src]["demand"]
    b.nodes[src]["demand"] = 0.0


def _open_adjacency(b):
    adj = collections.defaultdict(list)
    for l in b.KL:
        if l["kind"] == "PIPE" and not l.get("closed"):
            adj[l["n1"]].append((l["n2"], l["length"]))
            adj[l["n2"]].append((l["n1"], l["length"]))
    return adj


def _path_length(adj, a, z):
    """Length of the shortest path of open pipes from a to z, or None."""
    dist, todo = {a: 0.0}, [(0.0, a)]
    while todo:
        d, n = heapq.heappop(todo)
        if n == z:
            return d
        if d > dist[n]:
            continue
        for m, w in adj[n]:
            if d + w < dist.get(m, float("inf")):
                dist[m] = d + w
                heapq.heappush(todo, (d + w, m))
    return None


def drop_closed_devices(b):
    """Pumps, PRVs and source links that are always closed are absent from the hydraulics: remove them."""
    gone = [l for l in b.KL if l.get("closed") and (l["kind"] in DEVICES or any(
        b.nodes[n]["kind"] == "reservoir" for n in (l["n1"], l["n2"])))]
    _drop_links(b, gone)
    return [l["id"] for l in gone]


def drop_bypassed_devices(b, max_bypass, keep=()):
    """Remove pumps and PRVs whose end nodes are also joined by at most `max_bypass` m of open pipes.

    Such a pump only drives water round the bypass, and such a PRV cannot hold its setting. The ends stay joined by
    the bypass, so nothing is cut off. `keep`: ids to leave in, e.g. where the bypass will be closed by hand.
    With a longer loop, a pump stays, as it does raise the pressure around it. A PRV becomes a short open pipe: it does
    carry flow, but cannot separate two pressures, and solvers flip its status without settling.
    Returns three dicts {id: length of the shortest bypass, m}: removed, PRVs made pipes, and left in.
    """
    removed, piped, left, gone = {}, {}, {}, []
    for kind in ("PRV", "PUMP"):  # PRVs first: one that becomes a pipe may bypass a pump beside it
        adj = _open_adjacency(b)
        for l in [l for l in b.KL if l["kind"] == kind]:
            d = _path_length(adj, l["n1"], l["n2"])
            if d is None:
                continue
            if l["id"] in keep:
                left[l["id"]] = round(d, 1)
            elif d <= max_bypass:
                removed[l["id"]] = round(d, 1)
                gone.append(l)
            elif kind == "PRV":
                piped[l["id"]] = round(d, 1)
                l.update(kind="PIPE", length=1.0, C=140, closed=False, mat="PRV (bypassed, replaced)",
                         synthetic=True)
            else:
                left[l["id"]] = round(d, 1)
    _drop_links(b, gone)
    return removed, piped, left


def drop_duplicate_pipes(b, tol=0.05):
    """Of open pipes drawn along the same line between the same two nodes, keep the widest.

    Every vertex must agree within `tol` m. Parallel pipes on different lines are real and stay.
    """
    seen, gone, out = collections.defaultdict(list), [], []
    pipes = [l for l in b.KL if l["kind"] == "PIPE" and not l.get("closed")]
    for l in sorted(pipes, key=lambda l: -l["diam"]):  # stable: first in the model wins among equals
        line = l["coords"] if l["n1"] < l["n2"] else l["coords"][::-1]
        same = seen[frozenset((l["n1"], l["n2"]))]
        twin = next((k for k, other in same if len(other) == len(line)
                     and all(math.dist(p, q) <= tol for p, q in zip(line, other))), None)
        if twin is None:
            same.append((l, line))
        else:
            gone.append(l)
            out.append(dict(removed=l["id"], diam=l["diam"], kept=twin["id"], kept_diam=twin["diam"]))
    _drop_links(b, gone)
    return out


def contract_short_pipes(b, max_length, max_span):
    """Merge the end nodes of open pipes shorter than `max_length` m.

    Their head loss is negligible, but they stretch the range of resistances over many orders of magnitude. The merged
    nodes lie within a box of `max_span` m a side, so a chain of short pipes cannot swallow a street. Reservoir links and
    check valves are not contracted, and a merged node touches at most one device end (EPANET rejects PRVs that share a
    downstream node or follow each other directly). The node with the most customer demand stays and takes
    the demand of the others; pipes that then start and end at it carry no flow and go.
    """
    nodes = b.nodes
    parent = {n: n for n in b.K}
    box = {n: (*nodes[n]["xy"], *nodes[n]["xy"]) for n in b.K}
    at_device = {n for l in b.KL if l["kind"] in DEVICES for n in (l["n1"], l["n2"])}

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n
    before = sum(l["kind"] == "PIPE" for l in b.KL)
    short = [l for l in b.KL if l["kind"] == "PIPE" and not l.get("closed") and not l.get("cv")
             and l["length"] < max_length and all(nodes[n]["kind"] == "junction" for n in (l["n1"], l["n2"]))]
    for l in sorted(short, key=lambda l: l["length"]):
        a, z = find(l["n1"]), find(l["n2"])
        if a == z or (a in at_device and z in at_device):
            continue
        p, q = box[a], box[z]
        u = (min(p[0], q[0]), min(p[1], q[1]), max(p[2], q[2]), max(p[3], q[3]))
        if max(u[2] - u[0], u[3] - u[1]) > max_span:
            continue
        if (_customers(nodes[z]), nodes[z]["demand"]) > (_customers(nodes[a]), nodes[a]["demand"]):
            a, z = z, a
        parent[z], box[a] = a, u
        if z in at_device:
            at_device.add(a)
        _move_demand(b, z, a)
    merged = sum(find(n) != n for n in b.K)
    for l in b.KL:
        for end, i in (("n1", 0), ("n2", -1)):
            n = find(l[end])
            if n != l[end]:
                l[end] = n
                l["coords"] = list(l["coords"])
                l["coords"][i] = nodes[n]["xy"]
    _drop_links(b, [l for l in b.KL if l["n1"] == l["n2"]])
    return dict(nodes_merged=merged, pipes_removed=before - sum(l["kind"] == "PIPE" for l in b.KL),
                pipes_under_max_length_left=sum(l["kind"] == "PIPE" and l["length"] < max_length for l in b.KL))


def fold_small_dead_ends(b, max_diam):
    """Fold dead-end pipes of at most max_diam (mm) into the node they hang from, with their demand, end by end.

    Pipes that carry through-flow stay: only a node with no other link of any kind goes. A closed pipe counts as a link.
    Returns {pipes, km, moves}.
    """
    at = collections.defaultdict(dict)
    for l in b.KL:
        at[l["n1"]][id(l)] = at[l["n2"]][id(l)] = l
    gone, km, moved, todo = [], 0.0, {}, sorted(n for n in b.K if len(at[n]) == 1)
    while todo:
        n = todo.pop()
        if len(at[n]) != 1 or b.nodes[n]["kind"] != "junction":
            continue
        l = next(iter(at[n].values()))
        up = l["n2"] if l["n1"] == n else l["n1"]
        if l["kind"] != "PIPE" or l.get("closed") or l.get("cv") or l.get("synthetic") or l["diam"] > max_diam \
                or b.nodes[up]["kind"] != "junction":
            continue
        _move_demand(b, n, up)
        moved[n] = up
        gone.append(l)
        km += l["length"] / 1000
        del at[n][id(l)], at[up][id(l)]
        if len(at[up]) == 1:
            todo.append(up)
    _drop_links(b, gone)
    for n in moved:
        while moved[n] in moved:
            moved[n] = moved[moved[n]]
    return dict(pipes=len(gone), km=round(km, 2), moves={b.nodes[n]["id"]: b.nodes[u]["id"] for n, u in moved.items()})


def move_leakage(b):
    """Move the leakage of junctions without customers to the nearest customer junction along open pipe.

    Leakage is spread per metre of main, so nearly every junction carries a little. This leaves demand only where there
    are customers. Pumps, PRVs and closed pipes are not crossed, so it stays in its zone; leakage in an area without any
    customer stays where it is. Total demand is unchanged. Returns {junctions, Lps, left, distance_m}.
    """
    nodes, adj = b.nodes, _open_adjacency(b)
    customers = sorted(n for n in b.K if nodes[n]["kind"] == "junction" and _customers(nodes[n]) > 0)
    dist, to, todo = {n: 0.0 for n in customers}, {n: n for n in customers}, [(0.0, n, n) for n in customers]
    heapq.heapify(todo)
    while todo:
        d, n, root = heapq.heappop(todo)
        if d > dist[n] or to[n] != root:
            continue
        for m, w in adj[n]:
            if nodes[m]["kind"] == "junction" and d + w < dist.get(m, math.inf):
                dist[m], to[m] = d + w, root
                heapq.heappush(todo, (d + w, m, root))
    q, far, left, most = 0.0, [], 0, collections.Counter()
    for n in b.K:
        nd = nodes[n]
        if nd["kind"] != "junction" or nd["demand"] <= 0 or _customers(nd) > 0:
            continue
        if n not in to:
            left += 1
            continue
        q += nd["demand"]
        most[to[n]] += nd["demand"]
        far.append(dist[n])
        _move_demand(b, n, to[n])
    far.sort()
    return dict(junctions=len(far), Lps=round(q, 2), left=left,
                largest_added_Lps=round(max(most.values(), default=0.0), 3),
                distance_m=dict(median=round(far[len(far) // 2]), p95=round(far[int(0.95 * (len(far) - 1))]),
                                max=round(far[-1])) if far else {})


def drop_device_stubs(b, max_nodes, keep=()):
    """Remove dead ends behind a single device, and join two devices in series that have only a stub between them.

    A stub is a zone (nodes joined by open pipes) of at most `max_nodes` nodes, without reservoir or customers. Its
    head is fixed only while water passes the device, and it holds at most the leakage of a few metres of main.
    - One device: the stub goes, with the device and any closed pipe that ends in it. Its leakage goes with it.
    - One device in, one out: a booster with its outlet PRV becomes the booster alone (in an optimisation its speed or
      schedule replaces the valve); of two PRVs the downstream one stays. Leakage moves to the outlet node. If the
      second returns to the node the first starts from, the pair only circulates: both go with the stub.
    Stubs next to a device in `keep` stay.
    """
    nodes, dropped, joined = b.nodes, [], []
    while True:
        zone = Net.from_builder(b).zones()
        members = collections.defaultdict(list)
        for n in b.K:
            members[zone[nodes[n]["id"]]].append(n)
        stub = {z for z, ns in members.items() if len(ns) <= max_nodes and all(
            nodes[n]["kind"] == "junction" and _customers(nodes[n]) == 0 for n in ns)}
        ins, outs = collections.defaultdict(list), collections.defaultdict(list)
        for l in b.KL:
            if l["kind"] in DEVICES:
                outs[zone[nodes[l["n1"]]["id"]]].append(l)
                ins[zone[nodes[l["n2"]]["id"]]].append(l)
        stub -= {z for z in stub if any(l["id"] in keep for l in ins[z] + outs[z])}
        z = next((z for z in sorted(stub) if len(ins[z]) + len(outs[z]) == 1
                  or (len(ins[z]) == len(outs[z]) == 1 and outs[z][0]["kind"] == "PRV")), None)
        if z is None:
            return dropped, joined
        s = set(members[z])
        inside = [l for l in b.KL if l["n1"] in s or l["n2"] in s]
        leak = round(sum(nodes[n]["demand"] for n in s), 6)
        rec = dict(nodes=[nodes[n]["id"] for n in members[z]], leakage_Lps=leak)
        if len(ins[z]) + len(outs[z]) == 1:
            dropped.append(dict(device=(ins[z] + outs[z])[0]["id"], **rec))
            _drop_links(b, inside)
            continue
        first, second = ins[z][0], outs[z][0]
        up, down = first["n1"], second["n2"]
        if up == down:
            dropped.append(dict(device=first["id"], returned_by=second["id"], **rec))
            _drop_links(b, inside)
            continue
        for n in s:
            _move_demand(b, n, down)
        stay, go = (first, second) if first["kind"] == "PUMP" else (second, first)
        stay.update(n1=up, n2=down, coords=[nodes[up]["xy"], nodes[down]["xy"]])
        joined.append(dict(kept=stay["id"], removed=go["id"], **rec))
        _drop_links(b, [l for l in inside if l is not stay])


def simulate_day(b):
    """The network as it stands over a day: {node index: (lowest, mean, highest head, m)}, {link id: mean flow, L/s},
    [hours EPANET could not balance]. Those hours are left out: their heads and flows are not a solution.

    EPANET takes seconds; WNTR's own solver, used where the EPANET library does not load, takes minutes and solves the
    hour of highest demand only.
    """
    import wntr
    with tempfile.TemporaryDirectory(prefix="wntrace_") as tmp, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        path, unbalanced = os.path.join(tmp, "net.inp"), []
        write_inp(b, path)
        wn = wntr.network.WaterNetworkModel(path)
        try:
            res = wntr.sim.EpanetSimulator(wn).run_sim(file_prefix=os.path.join(tmp, "ep"))
            with open(os.path.join(tmp, "ep.rpt")) as f:
                times = re.findall(r"System unbalanced at (\d+):(\d+):(\d+)", f.read())
            unbalanced = sorted({int(h) * 3600 + int(m) * 60 + int(s) for h, m, s in times})
        except OSError:  # no EPANET library for this platform (a file that EPANET rejects must raise)
            pat = b.city.patterns["residential"]
            wn.options.time.duration = 0
            wn.options.time.pattern_start = 3600 * pat.index(max(pat))
            res = wntr.sim.WNTRSimulator(wn).run_sim()
        ok = ~res.node["head"].index.isin(unbalanced)
        if not ok.any():
            raise ValueError("EPANET balanced the network in no hour of the day")
        head, flow = res.node["head"][ok], res.link["flowrate"][ok].mean() * 1000
        lo, mean, hi = head.min(), head.mean(), head.max()
    return ({n: tuple(float(s[b.nodes[n]["id"]]) for s in (lo, mean, hi)) for n in b.K},
            {i: float(q) for i, q in flow.items()}, [round(t / 3600, 2) for t in unbalanced])


def pump_points(q, h):
    """Three points of a pump curve with design point (q, h): shutoff at 1.25 h, 0.65 h at 1.5 q."""
    return [[0.0, round(1.25 * h, 1)], [q, h], [round(1.5 * q, 2), round(0.65 * h, 1)]]


def size_devices(b, heads, flows, o, keep=()):
    """Give every pump a curve and every PRV a setting that follow from the zones it joins. All are ASSUMPTIONS.

    Flow of a pump: `peak_factor` x the demand it has to carry, i.e. of the zone it feeds and of the zones without a
    reservoir fed from there, shared equally between parallel devices; into a zone with reservoirs at most
    `pump_velocity` in the adjoining main. Never below `pump_min_flow`.

    Head: a zone without a reservoir gets a target level, its high customer ground (quantile 0.98) + `service_head`,
    capped at its low customer ground + `max_head`. The pump lifts from the lowest suction head of the day to that
    level; into a zone with reservoirs, to the highest level there. `pump_margin` is added for losses. A pump inside
    one zone (bypassed by a long loop) keeps its design point.

    PRV setting: the target level minus the elevation. Between two zones with reservoirs, one that reduces keeps its
    setting. One that is shut all day, or open without reducing, makes no decision, and solvers flip its status: it
    becomes a closed or an open pipe, unless it is in `keep`.
    """
    nodes, KL = b.nodes, b.KL
    zone = Net.from_builder(b).zones()
    zn = {n: zone[nodes[n]["id"]] for n in b.K}
    top = {}  # highest reservoir of each zone that has one
    for n in b.K:
        if nodes[n]["kind"] == "reservoir":
            top[zn[n]] = max(nodes[n]["elev"], top.get(zn[n], -math.inf))
    held = set(top)
    demand, ground = collections.Counter(), collections.defaultdict(list)
    for n in b.K:
        if nodes[n]["kind"] == "junction":
            demand[zn[n]] += nodes[n]["demand"]
            if _customers(nodes[n]) > 0:
                ground[zn[n]].append(nodes[n]["elev"])
    devices = [l for l in KL if l["kind"] in DEVICES and zn[l["n1"]] != zn[l["n2"]]]
    feeds, onward = collections.Counter(zn[l["n2"]] for l in devices), collections.defaultdict(list)
    for l in devices:
        onward[zn[l["n1"]]].append(zn[l["n2"]])

    def carried(z, seen=()):  # demand of zone z and, for its share, of the reservoir-less zones fed from it
        return demand[z] + sum(carried(m, (*seen, z)) / feeds[m] for m in onward[z] if m not in held and m not in (*seen, z))

    def target(z):
        g = sorted(ground[z])
        if not g:
            return None
        return min(g[int(0.98 * (len(g) - 1) + 0.5)] + o["service_head"], g[0] + o["max_head"])
    main = collections.defaultdict(list)
    for l in KL:
        if l["kind"] == "PIPE" and not l.get("closed"):
            main[l["n1"]].append(l["diam"])
            main[l["n2"]].append(l["diam"])
    out = {}
    for l in KL:
        if l["kind"] not in DEVICES:
            continue
        n1, n2 = l["n1"], l["n2"]
        z, inside = zn[n2], zn[n1] == zn[n2]
        level = None if z in held else target(z)
        if l["kind"] == "PRV":
            lo, hi = o["prv_bounds"]
            if level is not None:
                l["setting"] = round(min(hi, max(lo, min(level, heads[n1][1] - 1.0) - nodes[n2]["elev"])), 1)
            elif z in held and l["id"] not in keep and (flows[l["id"]] < 0.01 or heads[n1][1] - heads[n2][1] < 0.5):
                shut = flows[l["id"]] < 0.01
                l.update(kind="PIPE", length=1.0, C=140, closed=shut, mat="PRV (never reduces, replaced)", synthetic=True)
                out[l["id"]] = dict(replaced_by="closed pipe" if shut else "open pipe")
                continue
            out[l["id"]] = dict(setting_m=l["setting"])
            continue
        q = o["peak_factor"] * carried(z) / max(1, feeds[z])
        if z in held:
            d = min(max(main[n] or [100.0]) for n in (n1, n2)) / 1000
            q = min(q, o["pump_velocity"] * math.pi * d * d / 4 * 1000)
        q = max(o["pump_min_flow"], round(q, 1))
        if inside:
            q, h = map(float, l["curve"])
        else:  # a suction zone that fails in the base model must not size the pump
            suction = max(heads[n1][0], min(nodes[n1]["elev"] + o["min_suction"], top.get(zn[n1], math.inf)))
            h = (heads[n2][2] if level is None else level) - suction + o["pump_margin"]
        h = float(round(max(o["pump_min_head"], h), 1))
        l["curve"], l["points"] = [q, h], pump_points(q, h)
        out[l["id"]] = dict(design_flow_Lps=q, design_head_m=h)
    return out


def move_low_demand(b, o, simulate=simulate_day):
    """Move the demand of junctions with too little pressure to the nearest junctions that have enough.

    A junction is low if its pressure falls below `min_pressure` + `margin` at some hour, and can receive demand if it
    never falls below `min_pressure` + 2 x `margin`; the margin covers the drawdown of tanks and the moved load. Each
    receiver takes at most `max_added` L/s (or one junction's demand, if that is larger). Repeated up to `rounds`
    times, as moved demand lowers pressures too. Total demand is unchanged. Nearest means in a straight line, so demand
    can move into a neighbouring zone: that is often where the zone boundary should have been.
    """
    from scipy.spatial import cKDTree  # a dependency of WNTR
    nodes, moved, rounds, added = b.nodes, {}, [], collections.Counter()
    for _ in range(o["rounds"]):
        heads, _flows, unbalanced = simulate(b)
        p = {n: heads[n][0] - nodes[n]["elev"] for n in b.K if nodes[n]["kind"] == "junction"}
        low = sorted((n for n in p if nodes[n]["demand"] > 0 and p[n] < o["min_pressure"] + o["margin"]),
                     key=lambda n: -nodes[n]["demand"])
        good = [n for n in p if p[n] >= o["min_pressure"] + 2 * o["margin"] and _customers(nodes[n]) > 0]
        rounds.append(dict(low_junctions=len(low), low_demand_Lps=round(sum(nodes[n]["demand"] for n in low), 2),
                           unbalanced_hours_left_out=unbalanced))
        if not low or not good:
            break
        tree = cKDTree([nodes[n]["xy"] for n in good])
        for n in low:
            q, k = nodes[n]["demand"], 8
            while True:
                near = tree.query(nodes[n]["xy"], k=min(k, len(good)))
                cand = zip(*(x if len(good) > 1 else [x] for x in near))
                to = next((good[i] for d, i in cand if not added[good[i]] or added[good[i]] + q <= o["max_added"]), None)
                if to is not None or k >= len(good):
                    break
                k *= 4
            if to is None:
                continue
            added[to] += q
            added[n] = 0.0
            _move_demand(b, n, to)
            moved[n] = to
    for n in moved:  # follow demand that moved on in a later round
        while moved[n] in moved and nodes[moved[n]]["demand"] == 0:
            moved[n] = moved[moved[n]]
    dist = sorted(math.dist(nodes[n]["xy"], nodes[to]["xy"]) for n, to in moved.items())
    return dict(junctions=len(moved), rounds=rounds, distance_m=dict(
        median=round(dist[len(dist) // 2]), p95=round(dist[int(0.95 * (len(dist) - 1))]), max=round(dist[-1])) if dist else {},
        moves={nodes[n]["id"]: nodes[to]["id"] for n, to in moved.items()})


def drop_idle_zones(b):
    """Remove zones with neither demand nor a reservoir, e.g. those `move_low_demand` emptied: nothing flows there, so
    their heads are undetermined. A zone that feeds a zone that stays, stays too. Returns [{nodes, devices}]."""
    nodes, zone = b.nodes, Net.from_builder(b).zones()
    zn = {n: zone[nodes[n]["id"]] for n in b.K}
    idle = set(zn.values()) - {zn[n] for n in b.K if nodes[n]["kind"] == "reservoir" or nodes[n]["demand"] > 0}
    devices = [l for l in b.KL if l["kind"] in DEVICES]
    while True:
        feeding = {zn[l["n1"]] for l in devices if zn[l["n2"]] not in idle} & idle
        if not feeding:
            break
        idle -= feeding
    out = [dict(nodes=[nodes[n]["id"] for n in b.K if zn[n] == z],
                devices=[l["id"] for l in devices if z in (zn[l["n1"]], zn[l["n2"]])]) for z in sorted(idle)]
    _drop_links(b, [l for l in b.KL if zn[l["n1"]] in idle or zn[l["n2"]] in idle])
    return out


def drop_idle_sources(b):
    """Remove areas without demand that have a source of their own and feed no other area, with that source.

    Nothing flows out of such a source, and as its link is a check valve, the heads behind it are undetermined.
    Returns [(nodes, [source ids])].
    """
    nodes, parent = b.nodes, {n: n for n in b.K}

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n
    fixed = {n for n in b.K if nodes[n]["kind"] != "junction"}
    for l in b.KL:
        if l["kind"] == "PIPE" and not l.get("closed") and not l.get("cv") and not {l["n1"], l["n2"]} & fixed:
            parent[find(l["n1"])] = find(l["n2"])
    busy = {find(n) for n in b.K if nodes[n]["demand"] > 0}
    busy |= {find(l["n1"]) for l in b.KL if l["n1"] not in fixed and not l.get("closed")
             and (l["kind"] in DEVICES or l.get("cv"))}
    supply = collections.defaultdict(set)
    for l in b.KL:
        for n, m in ((l["n1"], l["n2"]), (l["n2"], l["n1"])):
            if n in fixed and m not in fixed:
                supply[find(m)].add(n)
    idle = {z for z in supply if z not in busy}
    others = {n for z, s in supply.items() if z not in idle for n in s}  # a source that also feeds an area in use
    size = collections.Counter(find(n) for n in b.K if n not in fixed)
    _drop_links(b, [l for l in b.KL if any(n not in fixed and find(n) in idle for n in (l["n1"], l["n2"]))])
    kept = set(b.K)
    b.sources = [n for n in b.sources if n in kept]
    return [(size[z], sorted(nodes[n]["id"] for n in supply[z] - others)) for z in sorted(idle)]


def _resistance(l):
    """Hazen-Williams head loss (m) at 1 m3/s."""
    return 10.667 * l["length"] / (l["C"] ** 1.852 * (l["diam"] / 1000) ** 4.871)


def simplify_demandless(b, c_range=(40.0, 200.0)):
    """Remove junctions without demand where that leaves every other head and flow as it was.

    - A dead end without demand carries nothing: its junction and pipe go.
    - A junction without demand between two open pipes: the pipes become one, with their total length, the diameter of
      the longer and the roughness that gives the same head loss at every flow. Left alone if that roughness would fall
      outside c_range (pipes of very different diameter).
    - A pipe from a node to itself, which this can leave behind, carries nothing and goes.
    Pipes with exactly zero flow are hard for solvers with tight tolerances: head loss has no slope there. Junctions at
    a closed pipe, a check valve, a pump or a PRV stay. Returns {dead_ends, merged, km_removed}.
    """
    nodes, at = b.nodes, collections.defaultdict(dict)
    for l in b.KL:
        at[l["n1"]][id(l)] = at[l["n2"]][id(l)] = l
    gone, dead, merged, km = [], 0, 0, 0.0

    def plain(l):
        return l["kind"] == "PIPE" and not l.get("closed") and not l.get("cv")

    def drop(l):
        gone.append(l)
        for n in {l["n1"], l["n2"]}:
            del at[n][id(l)]
    todo = sorted(b.K, reverse=True)
    while todo:
        n = todo.pop()
        ls = list(at[n].values())
        if nodes[n]["kind"] != "junction" or nodes[n]["demand"] > 0 or not ls or not all(plain(l) for l in ls):
            continue
        ends = [l["n2"] if l["n1"] == n else l["n1"] for l in ls]
        if len(ls) == 1:
            km += ls[0]["length"] / 1000
            dead += 1
            drop(ls[0])
            todo.append(ends[0])
        elif len(ls) == 2 and ends[0] == ends[1]:  # a loop back to one node
            km += sum(l["length"] for l in ls) / 1000
            dead += 1
            for l in ls:
                drop(l)
            todo.append(ends[0])
        elif len(ls) == 2:
            keep, other = sorted(ls, key=lambda l: (-l["length"], l["id"]))
            length = keep["length"] + other["length"]
            c = (10.667 * length / ((_resistance(keep) + _resistance(other)) * (keep["diam"] / 1000) ** 4.871)) ** (1 / 1.852)
            if not c_range[0] <= c <= c_range[1]:
                continue
            # coordinates run n1 -> n2: first pipe towards n, second away from it
            first = keep["coords"] if keep["n2"] == n else keep["coords"][::-1]
            second = other["coords"] if other["n1"] == n else other["coords"][::-1]
            a, z = ends[ls.index(keep)], ends[ls.index(other)]
            drop(other)
            del at[n][id(keep)], at[a][id(keep)]
            keep.update(n1=a, n2=z, coords=list(first) + list(second)[1:], length=length, C=round(c, 4))
            at[a][id(keep)] = at[z][id(keep)] = keep
            merged += 1
    _drop_links(b, gone)
    return dict(dead_ends=dead, merged=merged, km_removed=round(km, 2))


SUPPLY_OFFSET = 30.0  # m east of its tank that a synthetic supply point is drawn


def add_tanks(b, flows, o, measured=None):
    """Turn service reservoirs into tanks, each filled by a pump from its own supply point. All sizes are ASSUMPTIONS,
    except the footprints in `measured` ({asset id: area_m2, depth_m, subtype}, from LiDAR).

    Sources whose type is in `fixed_sources` (treatment plants, bulk supply points) stay fixed heads. For the others:

    - top water level = the fixed head of the base model, so a full tank gives the base pressures;
    - depth: measured depth of a ground tank if above `depth`, else `depth`;
    - area: measured, else for `storage_days` of the tank's mean outflow (`flows`, L/s), at least `min_volume`;
    - fill pump FILL_<id>: `fill_factor` x the mean outflow, lift from the supply point to the start level +
      `fill_margin`, switched by the tank level: on below `levels[0]`, off above `levels[2]`, start at `levels[1]`
      (shares of depth).

    The transfer mains are not in the public data, so each tank has a synthetic reservoir BULK_<id> beside it. All have
    one level, `bulk_below` m below the lowest tank floor, as if they were one supply. The pumps therefore overstate
    the lift wherever the real main has pressure.
    Tanks keep kind "reservoir" (a source) in the Builder and carry a dict `tank`; the writer puts them in [TANKS].
    """
    nodes, out = b.nodes, collections.OrderedDict()
    supply = collections.Counter()
    for l in b.KL:
        supply[l["n1"]] += flows[l["id"]]
        supply[l["n2"]] -= flows[l["id"]]
    tanks = [n for n in b.K if nodes[n]["kind"] == "reservoir" and nodes[n]["src"][0][0] not in o["fixed_sources"]]
    if not tanks:
        return out
    on, start, off = o["levels"]
    for n in tanks:
        nd, q = nodes[n], max(0.0, supply[n])
        m = (measured or {}).get(nd["id"].removeprefix("RES_"), {})
        depth = max(o["depth"], m.get("depth_m", 0.0)) if m.get("subtype") != "Elevated" else o["depth"]
        area = m.get("area_m2") or max(o["min_volume"], q * 86.4 * o["storage_days"]) / depth
        nd["tank"] = dict(floor=round(nd["elev"] - depth, 2), init=round(start * depth, 2), depth=round(depth, 2),
                          diam=round(math.sqrt(4 * area / math.pi), 2), pump="FILL_" + nd["id"],
                          on=round(on * depth, 2), off=round(off * depth, 2))
        out[nd["id"]] = dict(source=nd["src"][0][0], mean_outflow_Lps=round(q, 2), volume_m3=round(area * depth),
                             depth_m=nd["tank"]["depth"], diameter_m=nd["tank"]["diam"],
                             size="LiDAR footprint" if m.get("area_m2") else "assumed")
    level = round(min(nodes[n]["tank"]["floor"] for n in tanks) - o["bulk_below"], 2)
    for n in tanks:
        nd = nodes[n]
        bulk, bid, xy = len(nodes), "BULK_" + nd["id"], (nd["xy"][0] + SUPPLY_OFFSET, nd["xy"][1])
        nodes.append(dict(id=bid, kind="reservoir", elev=level, ground=level, xy=xy, demand=0.0,
                          dem=dict(RES=0.0, NR=0.0, LOSS=0.0), src=[("SYNTHETIC BULK SUPPLY", bid, "")]))
        b.K.append(bulk)
        b.sources.append(bulk)
        q = max(o["min_fill"], round(o["fill_factor"] * out[nd["id"]]["mean_outflow_Lps"], 1))
        h = float(round(nd["tank"]["floor"] + nd["tank"]["init"] - level + o["fill_margin"], 1))
        b.KL.append(dict(id=nd["tank"]["pump"], kind="PUMP", n1=bulk, n2=n, coords=[xy, nd["xy"]], closed=False,
                         curve=[q, h], points=pump_points(q, h), synthetic=True))
        out[nd["id"]].update(fill_flow_Lps=q, fill_head_m=h)
    return out


def make_variant(b, o):
    """Apply the steps to Builder `b` in place. o: the `[opt]` table. Returns the report."""
    rep = collections.OrderedDict()
    rep["closed_devices_removed"] = drop_closed_devices(b)
    keep = o.get("keep_devices", ())
    rep["bypassed_devices_removed"], rep["bypassed_prvs_made_pipes"] = {}, {}

    def drop_bypassed():  # again after each step that moves device ends or opens a PRV
        removed, piped, left = drop_bypassed_devices(b, o.get("bypass_max_m", 100.0), keep)
        rep["bypassed_devices_removed"].update(removed)
        rep["bypassed_prvs_made_pipes"].update(piped)
        rep["bypassed_devices_left"] = left
    drop_bypassed()
    rep["duplicate_pipes_removed"] = drop_duplicate_pipes(b)
    if o.get("short_pipe_m", 0) > 0:
        rep["short_pipes_contracted"] = contract_short_pipes(b, o["short_pipe_m"], o.get("short_pipe_span_m", 5.0))
    rep["device_stubs_removed"], rep["devices_in_series_joined"] = drop_device_stubs(b, o.get("stub_max_nodes", 5), keep)
    drop_bypassed()
    if o.get("fold_dead_end_mm", 0) > 0:
        rep["small_dead_ends_folded"] = fold_small_dead_ends(b, o["fold_dead_end_mm"])
    if o.get("leakage_to_customers", False):
        rep["leakage_moved"] = move_leakage(b)
    if "devices" in o:
        heads, flows, rep["unbalanced_hours_left_out"] = simulate_day(b)
        rep["devices_sized"] = size_devices(b, heads, flows, o["devices"], keep)
        drop_bypassed()
    if "demand" in o:
        rep["low_demand_moved"] = move_low_demand(b, o["demand"])
        rep["idle_zones_removed"] = drop_idle_zones(b)
    if o.get("simplify_demandless", False):
        rep["idle_sources_removed"] = drop_idle_sources(b)
        rep["demandless_junctions_removed"] = simplify_demandless(b)
    if "tanks" in o:
        path = b.city.out_dir / "tank_heights_lidar.json"
        measured = json.loads(path.read_text())["reservoirs"] if path.exists() else None
        _, flows, rep["unbalanced_hours_left_out_for_tanks"] = simulate_day(b)
        rep["tanks"] = add_tanks(b, flows, o["tanks"], measured)
    return rep


def build_variant(b):
    """Write `<city>_opt.inp` and `<city>_opt_report.json` from a finished base Builder, which is changed in place."""
    city = b.city
    before = b.model_summary()
    rep = make_variant(b, city.opt)
    write_inp(b, city.out("_opt.inp"), title="Optimisation variant of the model; see README.md, 'Optimisation variant'",
              energy=city.opt.get("energy"), damp_limit=city.opt.get("damp_limit"))
    rep["model_base"], rep["model"] = before, b.model_summary()
    rep["structural_checks"] = structural_checks(Net.from_inp(city.out("_opt.inp")))
    rep["config"] = city.opt
    with open(city.out("_opt_report.json"), "w") as f:
        json.dump(rep, f, indent=1, default=str)
    return rep
