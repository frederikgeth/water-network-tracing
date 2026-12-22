"""Why is the pressure low? Splits low-pressure demand by cause and ranks the pipes that lose the head.

Causes, tested in this order for each customer junction below a limit at some hour:
- source_too_low: no source could give the limit, even without flow, with every pump at its shutoff head and every PRV
  fully open;
- prv_setting: only the PRV settings keep the head below the limit;
- head_loss: the head would be enough without flow. It is lost in pipes, or a pump delivers less than its shutoff head.
Pumps at shutoff head are optimistic, so source_too_low is a lower bound. Standard library only.
"""
import collections
import heapq
import math

CAUSES = ("source_too_low", "prv_setting", "head_loss")
HL_LIMITS = [[199.9, 5.0], [100000.0, 3.0]]  # [up to DN, m/km]: SEQ WS&S D&C Code Design Criteria v3.0, Table 4.1 A9


def best_heads(net, prv_settings=True):
    """{node: highest head any source could give it without flow, m}. Unreachable nodes are missing. A pump lifts the
    water at most once along a path, so that loops do not add head."""
    out = collections.defaultdict(list)
    for l in net.links:
        if l["closed"]:
            continue
        out[l["n1"]].append((l["n2"], l))
        if l["kind"] == "PIPE" and not l["cv"]:
            out[l["n2"]].append((l["n1"], l))
    best = dict(net.head)
    todo = [(-h, n, ()) for n, h in net.head.items()]
    heapq.heapify(todo)
    while todo:
        h, n, pumps = heapq.heappop(todo)
        h = -h
        if h < best[n]:
            continue
        for m, l in out[n]:
            g, used = h, pumps
            if l["kind"] == "PUMP":
                if l["id"] in pumps:
                    continue
                g, used = h + (l["shutoff"] or 0.0), (*pumps, l["id"])
            elif l["kind"] == "PRV" and prv_settings:
                g = min(h, net.elev[m] + l["setting"])
            if g > best.get(m, -math.inf):
                best[m] = g
                heapq.heappush(todo, (-g, m, used))
    return best


def causes(net, limit, low):
    """{junction: cause} for the junctions `low`."""
    with_prv, without = best_heads(net), best_heads(net, prv_settings=False)
    out = {}
    for n in low:
        need = net.elev[n] + limit
        out[n] = ("source_too_low" if without.get(n, -math.inf) < need else
                  "prv_setting" if with_prv.get(n, -math.inf) < need else "head_loss")
    return out


def supply_tree(net, flow, min_flow=1e-3):
    """{node: (upstream node, link)}: the link that brings most water to each node. flow: {link: L/s, n1 to n2}.
    Where a pump circulates water, the loop hangs on its largest inflow from outside instead."""
    inflow = collections.defaultdict(list)
    for l in net.links:
        q = flow[l["id"]]
        a, b = (l["n1"], l["n2"]) if q > 0 else (l["n2"], l["n1"])
        if abs(q) > min_flow and b not in net.head:
            inflow[b].append((abs(q), a, l))
    up = {}
    for n, rows in inflow.items():
        _, a, l = max(rows, key=lambda r: r[0])
        up[n] = (a, l)
    done = set()
    for start in list(up):
        path, at, n = [], {}, start
        while n in up and n not in done:
            if n in at:  # a loop: every pass takes one link out of `inflow`, so this ends
                loop = path[at[n]:]
                inside = set(loop)
                entry = max(((q, m, a, l) for m in loop for q, a, l in inflow[m] if a not in inside),
                            key=lambda r: r[0], default=None)
                m = entry[1] if entry else n
                inflow[m] = [r for r in inflow[m] if r[2] is not up[m][1]]
                if entry:
                    up[m] = entry[2:]
                else:
                    del up[m]
                path, at, n = [], {}, start
                continue
            at[n] = len(path)
            path.append(n)
            n = up[n][0]
        done.update(path)
    return up


def bottlenecks(net, flow, head, low, hl_limits=HL_LIMITS, v_max=2.5):
    """Runs of pipes over the head loss or velocity limit that supply low-pressure customers, worst first.

    low: {junction: customer demand, L/s}. Pipes over a limit that follow each other along the supply tree are one
    bottleneck. Score = head lost beyond the limit (m, along the worst path) x low-pressure demand behind it (L/s)."""
    up = supply_tree(net, flow)
    down = collections.defaultdict(list)
    for n, (a, _) in up.items():
        down[a].append(n)
    order = [n for n in down if n not in up]
    for n in order:
        order.extend(down.get(n, ()))
    behind = collections.defaultdict(float, low)
    for n in reversed(order):
        if n in up:
            behind[up[n][0]] += behind[n]

    group, runs = {}, {}
    for n in order:
        if n not in up or behind[n] <= 0:
            continue
        a, l = up[n]
        if l["kind"] != "PIPE" or not l["diam"] or not l["length"]:
            continue
        q = abs(flow[l["id"]])
        v = q / 1000 / (math.pi * (l["diam"] / 1000) ** 2 / 4)
        loss = abs(head[a] - head[n])
        allowed = next(g for dn, g in hl_limits if l["diam"] <= dn) * l["length"] / 1000
        if loss <= allowed and v <= v_max:
            continue
        first, lost, excess = group.get(a, (n, 0.0, 0.0))
        group[n] = (first, lost + loss, excess + max(0.0, loss - allowed))
        r = runs.setdefault(first, dict(low_demand_behind_Lps=0.0, head_loss_m=0.0, excess_m=0.0, peak_flow_Lps=0.0,
                                        v_max=0.0, length_m=0.0, diameters_mm=set(), pipes=[]))
        if n == first or a == up[first][0]:
            r["low_demand_behind_Lps"] += behind[n]
        r["head_loss_m"] = max(r["head_loss_m"], group[n][1])
        r["excess_m"] = max(r["excess_m"], group[n][2])
        r["peak_flow_Lps"], r["v_max"] = max(r["peak_flow_Lps"], q), max(r["v_max"], v)
        r["length_m"] += l["length"]
        r["diameters_mm"].add(l["diam"])
        r["pipes"].append((-loss, l["id"]))
    out = []
    for r in runs.values():
        out.append(dict(score=round(r["excess_m"] * r["low_demand_behind_Lps"], 1),
                        low_demand_behind_Lps=round(r["low_demand_behind_Lps"], 2),
                        head_loss_m=round(r["head_loss_m"], 1), peak_flow_Lps=round(r["peak_flow_Lps"], 1),
                        v_max=round(r["v_max"], 1), length_m=round(r["length_m"], 1),
                        diameters_mm=sorted(r["diameters_mm"]), pipe_count=len(r["pipes"]),
                        pipes=[i for _, i in sorted(r["pipes"])]))
    out.sort(key=lambda r: (-r["score"], r["pipes"]))
    return out


def diagnose(net, customers, lowest, flow, head, limits, hl_limits=HL_LIMITS, v_max=2.5, list_max=20):
    """JSON-ready diagnosis, and {limit: {junction: cause}}.

    customers: {junction: L/s}; lowest: {junction: lowest pressure of the day, m}; flow and head: at the peak hour;
    limits: pressures to test, m, the first being the one that ranks zones; bottlenecks use the highest."""
    total = sum(customers.values())
    zone = net.zones()
    sources = collections.defaultdict(list)
    for n in net.head:
        sources[zone[n]].append(n)
    of = {t: causes(net, t, [n for n in customers if lowest[n] < t]) for t in limits}
    rows = {}
    for n, q in customers.items():
        r = rows.setdefault(zone[n], dict(demand=0.0, lowest=math.inf, low={t: collections.Counter() for t in limits}))
        r["demand"] += q
        r["lowest"] = min(r["lowest"], lowest[n])
        for t in limits:
            if n in of[t]:
                r["low"][t][of[t][n]] += q

    def split(count):
        return {c: round(count[c], 2) for c in CAUSES if count[c] > 0}
    worst = sorted((z for z in rows if any(rows[z]["low"].values())),
                   key=lambda z: tuple(-sum(rows[z]["low"][t].values()) for t in limits))
    share = {f"{t:g}m": {c: round(sum(r["low"][t][c] for r in rows.values()) / total, 4) for c in CAUSES}
             for t in limits}
    low = {n: customers[n] for n in of[max(limits)]}
    necks = bottlenecks(net, flow, head, low, hl_limits, v_max)
    return collections.OrderedDict(
        share_of_customer_demand_below=share,
        zones_with_low_pressure=len(worst),
        zones=[dict(sources=sorted(sources[z], key=lambda n: -net.head[n])[:5], node=z,
                    customer_demand_Lps=round(rows[z]["demand"], 2), lowest_pressure_m=round(rows[z]["lowest"], 1),
                    **{f"below_{t:g}m_Lps": split(rows[z]["low"][t]) for t in limits}) for z in worst[:list_max]],
        bottleneck_count=len(necks),
        bottlenecks=[dict(b, pipes=b["pipes"][:5]) for b in necks[:list_max]]), of
