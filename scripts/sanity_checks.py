"""Engineering smell tests for models/townsville.inp.

Compares the model with (a) published Townsville statistics and (b) typical Australian design criteria.
The aim is plausibility, not a claim that the model represents the real network.

Run: .venv/bin/python scripts/sanity_checks.py        -> models/sanity_report.md + models/sanity_report.json
Each scenario is an independent steady-state snapshot (WNTR's Newton solver).
"""
import collections
import json
import math
import os
import random
import warnings

import numpy as np
import wntr

warnings.simplefilter("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INP = os.path.join(ROOT, "models", "townsville.inp")
BUILD = json.load(open(os.path.join(ROOT, "models", "townsville_build_report.json")))

# ---------------------------------------------------------------- reference values (see README for sources)
REF = dict(
    kpi_mains_km=2640.6,            # QG 1.1, Townsville WSA 2024-25
    kpi_properties=84840 + 5002,    # QG 1.13 + 1.14
    kpi_connections_tcc=79591,      # Townsville open data, total water connections, Q4 2025/26
    kpi_population=204104,          # QG 1.24
    kpi_sourced_ML=49154.6,         # QG 1.12
    p_min_service=22.0,             # m; TCC customer service standard 220 kPa at the meter; LGIP/planning reports 22 m
    p_max_static=80.0,              # m; common Qld upper service pressure limit (WSA 03 supplements)
    v_max_design=2.5,               # m/s; Townsville network-analysis reports (<2.5 m/s); 2.0 in other Qld codes
    hl_trunk_max=5.0,               # m/km; typical trunk-main design head-loss gradient (rule of thumb)
    fire_flow=15.0,                 # L/s residential fire flow (Qld codes, 2 h)
    fire_residual=12.0,             # m residual pressure in reticulation during fire flow
    pd_factor=1.875,                # peak day / average day (CTM Water Alliance code as used for Townsville)
    ph_over_ad_design=4.8,          # peak hour / average day (same source) - for small developments
)

wn0 = wntr.network.WaterNetworkModel(INP)
PAT = {n: list(wn0.get_pattern(n).multipliers) for n in wn0.pattern_name_list}
J = wn0.junction_name_list
cust = []  # junctions with customer (RES/NR) demand
dem_cat = collections.defaultdict(dict)
for j in J:
    for d in wn0.get_node(j).demand_timeseries_list:
        dem_cat[j][d.pattern_name] = dem_cat[j].get(d.pattern_name, 0) + d.base_value
    if dem_cat[j].get("DIURNAL", 0) + dem_cat[j].get("NONRES", 0) > 0:
        cust.append(j)
cust_w = np.array([dem_cat[j].get("DIURNAL", 0) + dem_cat[j].get("NONRES", 0) for j in cust])


def hourly_total(h):
    return sum(sum(v * PAT[p][h % len(PAT[p])] for p, v in d.items()) for d in dem_cat.values()) * 1000


peak_h = max(range(24), key=hourly_total)


def snapshot(hour=None, mult=1.0, fire_node=None, fire_lps=0.0, static=False):
    wn = wntr.network.WaterNetworkModel(INP)
    wn.options.time.duration = 0
    for name in wn.pattern_name_list:
        pt = wn.get_pattern(name)
        pt.multipliers = [0.0 if static else PAT[name][(hour or 0) % len(PAT[name])] * mult]
    if fire_node:
        wn.get_node(fire_node).demand_timeseries_list.append((fire_lps / 1000, None, "FIRE"))
    res = wntr.sim.WNTRSimulator(wn).run_sim(convergence_error=True)
    return wn, res


def hydraulic_metrics(wn, res):
    p = res.node["pressure"].iloc[0]
    h = res.node["head"].iloc[0]
    q = res.link["flowrate"].iloc[0]
    st = res.link["status"].iloc[0]
    pc = p[cust].values
    out = collections.OrderedDict()
    out["customer_p05_m"] = round(float(np.percentile(pc, 5)), 1)
    out["customer_p50_m"] = round(float(np.median(pc)), 1)
    out["customer_p95_m"] = round(float(np.percentile(pc, 95)), 1)
    out["share_customer_demand_below_22m"] = round(float(cust_w[pc < REF["p_min_service"]].sum() / cust_w.sum()), 4)
    out["share_customer_demand_below_0m"] = round(float(cust_w[pc < 0].sum() / cust_w.sum()), 4)
    out["share_customer_demand_above_80m"] = round(float(cust_w[pc > REF["p_max_static"]].sum() / cust_w.sum()), 4)
    L_tot = v_over = v_over2 = 0.0
    hl_tr_len = hl_tr_over = 0.0
    for n in wn.pipe_name_list:
        l = wn.get_link(n)
        if l.initial_status == wntr.network.LinkStatus.Closed:
            continue
        A = math.pi * l.diameter ** 2 / 4
        v = abs(q[n]) / A
        L_tot += l.length
        if v > 2.0:
            v_over += l.length
        if v > REF["v_max_design"]:
            v_over2 += l.length
        if l.diameter >= 0.3 and l.length > 20:
            g = abs(h[l.start_node_name] - h[l.end_node_name]) / l.length * 1000
            hl_tr_len += l.length
            if g > REF["hl_trunk_max"]:
                hl_tr_over += l.length
    out["share_pipe_length_v_above_2.0"] = round(v_over / L_tot, 4)
    out["share_pipe_length_v_above_2.5"] = round(v_over2 / L_tot, 4)
    out["share_trunk_length_headloss_above_5m_per_km"] = round(hl_tr_over / max(hl_tr_len, 1), 4)
    d = res.node["demand"].iloc[0]
    rd = d[wn.reservoir_name_list] * 1000
    out["reservoir_net_supply_Lps"] = round(float(-rd.sum()), 1)
    out["reservoir_gross_inflow_Lps"] = round(float(rd[rd > 0].sum()), 1)
    out["prv_closed"] = int(sum(st[n] == 0 for n in wn.valve_name_list))
    out["prv_active"] = int(sum(st[n] == 2 for n in wn.valve_name_list))
    out["pumps_open"] = int(sum(st[n] == 1 for n in wn.pump_name_list))
    return out


def structure_metrics():
    out = collections.OrderedDict()
    pipes = [wn0.get_link(n) for n in wn0.pipe_name_list]
    real = [l for l in pipes if not l.name.startswith("L_")]
    L = sum(l.length for l in real)
    out["pipe_km"] = round(L / 1000, 1)
    bins = [(0, 0.0999, "<DN100"), (0.0999, 0.1001, "DN100"), (0.1001, 0.2999, "DN101-299"), (0.2999, 0.5999, "DN300-599"), (0.5999, 9, ">=DN600")]
    out["length_share_by_diameter"] = {lab: round(sum(l.length for l in real if lo <= l.diameter < hi) / L, 3) for lo, hi, lab in bins}
    deg = collections.Counter()
    for l in wn0.links():
        deg[l[1].start_node_name] += 1
        deg[l[1].end_node_name] += 1
    out["junction_mean_degree"] = round(sum(deg[j] for j in J) / len(J), 2)
    out["dead_end_share"] = round(sum(1 for j in J if deg[j] == 1) / len(J), 3)
    G = wn0.to_graph().to_undirected()
    import networkx as nx
    comps = nx.number_connected_components(G)
    out["independent_loops"] = G.number_of_edges() - G.number_of_nodes() + comps
    out["components"] = comps
    z = np.array([wn0.get_node(j).elevation for j in J])
    out["junction_elev_min_p50_max_m"] = [round(float(z.min()), 1), round(float(np.median(z)), 1), round(float(z.max()), 1)]
    n_meters = BUILD["meters"].get("allocated RES", 0) + BUILD["meters"].get("allocated NR", 0)
    out["meters_allocated"] = n_meters
    out["m_main_per_meter"] = round(L / n_meters, 1)
    out["avg_day_demand_Lps"] = round(hourly_total(0) * 0 + sum(sum(d.values()) for d in dem_cat.values()) * 1000, 1)
    out["avg_day_demand_L_per_person_day"] = round(out["avg_day_demand_Lps"] * 86400 / REF["kpi_population"], 0)
    out["peak_hour_of_avg_day"] = peak_h
    out["avg_day_peak_hour_factor"] = round(hourly_total(peak_h) / out["avg_day_demand_Lps"], 2)
    return out


report = collections.OrderedDict()
print("structure ...", flush=True)
report["structure"] = structure_metrics()
print("near-static (5% of 03:00 demand) ...", flush=True)
report["static"] = hydraulic_metrics(*snapshot(hour=3, mult=0.05))  # near-static: CVs need some flow to converge
print("average day, 03:00 ...", flush=True)
report["avg_day_night"] = hydraulic_metrics(*snapshot(hour=3))
print(f"average day, peak hour {peak_h}:00 ...", flush=True)
report["avg_day_peak_hour"] = hydraulic_metrics(*snapshot(hour=peak_h))
print("design peak day x peak hour ...", flush=True)
try:
    report["peak_day_peak_hour"] = hydraulic_metrics(*snapshot(hour=peak_h, mult=REF["pd_factor"]))
except Exception as e:
    report["peak_day_peak_hour"] = {"error": str(e)[:200]}

# fire flow at a random sample of hydrants (snapped to the nearest model junction)
print("fire flows ...", flush=True)
hyd = json.load(open(os.path.join(ROOT, "data", "raw", "townsville", "Hydrant.geojson")))["features"]
hyd = [f for f in hyd if f["properties"].get("NOTINUSE") == "N" and f["geometry"]]
random.seed(42)
sample = random.sample(hyd, 200)
coords = {j: wn0.get_node(j).coordinates for j in J}
grid = collections.defaultdict(list)
for j, (x, y) in coords.items():
    grid[(int(x // 50), int(y // 50))].append(j)
fire = []
for f in sample:
    if len(fire) >= 20:
        break
    x, y = f["geometry"]["coordinates"][:2]
    cand = [j for X in range(int(x // 50) - 1, int(x // 50) + 2) for Y in range(int(y // 50) - 1, int(y // 50) + 2)
            for j in grid.get((X, Y), ())]
    if not cand:
        continue
    j = min(cand, key=lambda j: math.dist(coords[j], (x, y)))
    if math.dist(coords[j], (x, y)) > 10 or j not in cust:
        continue
    try:
        wn, res = snapshot(hour=peak_h, fire_node=j, fire_lps=REF["fire_flow"])
        p_fire = float(res.node["pressure"].iloc[0][j])
    except Exception:
        p_fire = float("nan")
    fire.append((j, round(p_fire, 1)))
ok = [p for _, p in fire if p >= REF["fire_residual"]]
report["fire_flow"] = dict(samples=len(fire), passing_12m=len(ok), residuals_m=sorted(p for _, p in fire))

# EPANET 24 h extended-period run (needs a loadable EPANET library; see README for macOS signing)
print("EPANET 24 h ...", flush=True)
try:
    import re as _re
    wn = wntr.network.WaterNetworkModel(INP)
    prefix = os.path.join(ROOT, "models", "_epanet")
    res = wntr.sim.EpanetSimulator(wn).run_sim(file_prefix=prefix)
    pp = res.node["pressure"][cust]
    warn = collections.Counter()
    for line in open(prefix + ".rpt"):
        if "WARNING" in line:
            warn[_re.sub(r" at [0-9:]+ hrs\.?", "", _re.sub(r"(Pump|PRV|Node|Link|Valve) \S+", r"\1 X", line.strip()))] += 1
    report["epanet_24h"] = dict(
        ok=True, timesteps=len(pp),
        median_customer_p_by_hour=[round(float(pp.iloc[i].median()), 1) for i in range(len(pp))],
        share_customer_demand_below_22m_peak=round(float(cust_w[pp.iloc[peak_h].values < 22].sum() / cust_w.sum()), 4),
        warnings=dict(warn))
    for ext in (".inp", ".rpt", ".bin"):
        if os.path.exists(prefix + ext):
            os.remove(prefix + ext)
except Exception as e:  # noqa: BLE001
    report["epanet_24h"] = dict(ok=False, error=str(e)[:300])

json.dump(report, open(os.path.join(ROOT, "models", "sanity_report.json"), "w"), indent=1)

# ---------------------------------------------------------------- verdict table
s, a, pk, pd, st = report["structure"], report["avg_day_peak_hour"], report["avg_day_peak_hour"], report["peak_day_peak_hour"], report["static"]


def verdict(ok, warn=False):
    return "PASS" if ok else ("WARN" if warn else "FAIL")


rows = [
    ("Mains length vs KPI (2,641 km)", f"{s['pipe_km']} km", verdict(abs(s['pipe_km'] / REF['kpi_mains_km'] - 1) < 0.1)),
    ("Meters vs connections (79.6k TCC / 89.8k properties)", f"{s['meters_allocated']}", verdict(0.8 < s['meters_allocated'] / REF['kpi_connections_tcc'] < 1.1)),
    ("Main length per meter (KPI ~29 m/property)", f"{s['m_main_per_meter']} m", verdict(20 < s['m_main_per_meter'] < 45)),
    ("Average-day demand vs sourced (1,559 L/s)", f"{s['avg_day_demand_Lps']} L/s", verdict(abs(s['avg_day_demand_Lps'] / 1558.7 - 1) < 0.05)),
    ("Demand per capita (KPI 660 L/p/d; design AD 600-660)", f"{s['avg_day_demand_L_per_person_day']:.0f} L/p/d", verdict(550 < s['avg_day_demand_L_per_person_day'] < 750)),
    ("Share of length < DN100 (rider mains)", f"{s['length_share_by_diameter']['<DN100']:.1%}", verdict(s['length_share_by_diameter']['<DN100'] < 0.25, True)),
    ("Dead-end junction share", f"{s['dead_end_share']:.1%}", verdict(s['dead_end_share'] < 0.2, True)),
    ("Near-static pressure > 80 m (share of customer demand)", f"{st['share_customer_demand_above_80m']:.1%}", verdict(st['share_customer_demand_above_80m'] < 0.05, st['share_customer_demand_above_80m'] < 0.15)),
    ("Avg-day peak hour: demand below 22 m", f"{pk['share_customer_demand_below_22m']:.1%}", verdict(pk['share_customer_demand_below_22m'] < 0.02, pk['share_customer_demand_below_22m'] < 0.05)),
    ("Avg-day peak hour: median customer pressure", f"{pk['customer_p50_m']} m", verdict(30 <= pk['customer_p50_m'] <= 70)),
    ("Avg-day peak hour: pipe length with v > 2.5 m/s", f"{pk['share_pipe_length_v_above_2.5']:.2%}", verdict(pk['share_pipe_length_v_above_2.5'] < 0.005, pk['share_pipe_length_v_above_2.5'] < 0.02)),
    ("Avg-day peak hour: trunk length with > 5 m/km", f"{pk['share_trunk_length_headloss_above_5m_per_km']:.1%}", verdict(pk['share_trunk_length_headloss_above_5m_per_km'] < 0.05, pk['share_trunk_length_headloss_above_5m_per_km'] < 0.15)),
    ("Avg-day peak hour: reservoir gross inflow (circulation artefact)", f"{pk['reservoir_gross_inflow_Lps']} L/s vs net {pk['reservoir_net_supply_Lps']}", verdict(pk['reservoir_gross_inflow_Lps'] < 0.2 * pk['reservoir_net_supply_Lps'], pk['reservoir_gross_inflow_Lps'] < pk['reservoir_net_supply_Lps'])),
]
if "error" not in pd:
    rows.append(("Design peak day x peak hour: demand below 22 m", f"{pd['share_customer_demand_below_22m']:.1%}",
                 verdict(pd['share_customer_demand_below_22m'] < 0.05, pd['share_customer_demand_below_22m'] < 0.15)))
ep = report.get("epanet_24h", {})
rows.append(("EPANET 2.2 runs 24 h extended period", f"{ep.get('timesteps', 0)} steps, warnings {sum(ep.get('warnings', {}).values())}" if ep.get("ok") else "not run (" + ep.get("error", "")[:60] + ")",
             verdict(ep.get("ok", False))))
if ep.get("ok"):
    rows.append(("EPANET vs WNTR: peak-hour demand below 22 m", f"{ep['share_customer_demand_below_22m_peak']:.1%} vs {pk['share_customer_demand_below_22m']:.1%}",
                 verdict(abs(ep['share_customer_demand_below_22m_peak'] - pk['share_customer_demand_below_22m']) < 0.01)))
ff = report["fire_flow"]
rows.append(("Fire flow 15 L/s at peak hour, residual >= 12 m", f"{ff['passing_12m']}/{ff['samples']} hydrants",
             verdict(ff['passing_12m'] >= 0.8 * ff['samples'], ff['passing_12m'] >= 0.5 * ff['samples'])))

md = ["# Townsville model - sanity report", "",
      "Smell tests, not validation. Criteria and sources: see README.md (repository root).", "",
      "| Check | Model | Verdict |", "|---|---|---|"]
md += [f"| {a_} | {b_} | {c_} |" for a_, b_, c_ in rows]
md += ["", "## Raw metrics", "", "```json", json.dumps(report, indent=1), "```", ""]
open(os.path.join(ROOT, "models", "sanity_report.md"), "w").write("\n".join(md))
print("\n".join(md[:len(rows) + 6]))
