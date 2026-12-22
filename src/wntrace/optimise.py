"""Optimisation variant of a city model: `<city>_opt.inp`, written when city.toml has an `[opt]` table.

The base model answers "is this network plausible?". Used as an optimisation test case it has parts that carry no
decision or leave a head undetermined (issue #4). The variant starts from the finished base Builder and changes it
step by step; every change is listed in `<city>_opt_report.json`. The base model is never touched.
"""
import collections
import heapq
import json
import math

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
    return rep


def build_variant(b):
    """Write `<city>_opt.inp` and `<city>_opt_report.json` from a finished base Builder, which is changed in place."""
    city = b.city
    before = b.model_summary()
    rep = make_variant(b, city.opt)
    write_inp(b, city.out("_opt.inp"), title="Optimisation variant of the model; see README.md, 'Optimisation variant'")
    rep["model_base"], rep["model"] = before, b.model_summary()
    rep["structural_checks"] = structural_checks(Net.from_inp(city.out("_opt.inp")))
    rep["config"] = city.opt
    with open(city.out("_opt_report.json"), "w") as f:
        json.dump(rep, f, indent=1, default=str)
    return rep
