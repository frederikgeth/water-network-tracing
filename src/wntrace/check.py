"""Engineering smell tests for a built city model.

Compares the model with published statistics and typical Australian design criteria from the city's `[check]`
table. The aim is plausibility, not a claim that the model represents the real network. Each scenario is an
independent steady-state snapshot (WNTR's Newton solver); an EPANET 24 h run is added when the library loads.
Writes models/<city>/sanity_report.md and .json.
"""
import collections
import json
import math
import os
import random
import re
import shutil
import tempfile
import warnings

import numpy as np

from .lowpressure import CAUSES, HL_LIMITS, diagnose
from .structure import STUB_MAX_NODES, Net, structural_checks


def verdict(ok, warn=False):
    return "PASS" if ok else ("WARN" if warn else "FAIL")


class Checker:
    def __init__(self, city):
        import wntr
        self.wntr = wntr
        self.city = city
        self.R = city.check
        self.inp = str(city.out(".inp"))
        with open(city.out("_build_report.json")) as f:
            self.build = json.load(f)
        wn0 = wntr.network.WaterNetworkModel(self.inp)
        self.wn0 = wn0
        self.PAT = {n: list(wn0.get_pattern(n).multipliers) for n in wn0.pattern_name_list}
        self.J = wn0.junction_name_list
        self.cust = []
        self.dem_cat = collections.defaultdict(dict)
        for j in self.J:
            for d in wn0.get_node(j).demand_timeseries_list:
                self.dem_cat[j][d.pattern_name] = self.dem_cat[j].get(d.pattern_name, 0) + d.base_value
            if self.dem_cat[j].get("DIURNAL", 0) + self.dem_cat[j].get("NONRES", 0) > 0:
                self.cust.append(j)
        self.cust_w = np.array([self.dem_cat[j].get("DIURNAL", 0) + self.dem_cat[j].get("NONRES", 0)
                                for j in self.cust])
        self.peak_h = max(range(24), key=self.hourly_total)

    def hourly_total(self, h):
        return sum(sum(v * self.PAT[p][h % len(self.PAT[p])] for p, v in d.items())
                   for d in self.dem_cat.values()) * 1000

    def snapshot(self, hour=None, mult=1.0, fire_node=None, fire_lps=0.0, static=False):
        wntr = self.wntr
        wn = wntr.network.WaterNetworkModel(self.inp)
        wn.options.time.duration = 0
        for name in wn.pattern_name_list:
            pt = wn.get_pattern(name)
            pt.multipliers = [0.0 if static else self.PAT[name][(hour or 0) % len(self.PAT[name])] * mult]
        if fire_node:
            wn.get_node(fire_node).demand_timeseries_list.append((fire_lps / 1000, None, "FIRE"))
        res = wntr.sim.WNTRSimulator(wn).run_sim(convergence_error=True)
        return wn, res

    def design_snapshot(self, fire=(), background=1.0):
        """Utility design scenario ([check.design]): customer demand x ph_ad (non-residential x ph_ad_nr), losses
        unpeaked, reservoir levels lowered by reservoir_drawdown (minimum operating level), pipe Hazen-Williams C
        replaced by the design values (hw_c_by_max_dn), optional fire demands [(node, L/s)]."""
        wntr, D = self.wntr, self.R["design"]
        wn = wntr.network.WaterNetworkModel(self.inp)
        wn.options.time.duration = 0
        mult = {"DIURNAL": D["ph_ad"] * background, "NONRES": D.get("ph_ad_nr", D["ph_ad"]) * background}
        for name in wn.pattern_name_list:
            wn.get_pattern(name).multipliers = [mult.get(name, 1.0)]
        info = self.build.get("reservoirs", {})
        for r in wn.reservoir_name_list:
            if "reservoir_drawdown_fraction" in D and r in info:  # minimum operating level = fraction of water depth
                depth = D.get("reservoir_depth_override", {}).get(r, info[r]["head"] - info[r]["ground"])
                dd = D["reservoir_drawdown_fraction"] * max(0.0, depth)
            else:
                dd = D.get("reservoir_drawdown", 0.0)
            wn.get_node(r).head_timeseries.base_value -= dd
        rules = sorted(D.get("hw_c_by_max_dn", []))
        for n in wn.pipe_name_list:
            l = wn.get_link(n)
            if rules and not n.startswith("L_"):
                l.roughness = next((c for dn, c in rules if l.diameter * 1000 <= dn + 0.5), rules[-1][1])
        for node, lps in fire:
            wn.get_node(node).demand_timeseries_list.append((lps / 1000, None, "FIRE"))
        res = wntr.sim.WNTRSimulator(wn).run_sim(convergence_error=True)
        return wn, res

    def design_fire_flows(self, hydrants, n=20, pool=200, seed=42):
        """Design fire flow split over the flowing hydrant and the nearest other hydrant(s), on 2/3 PH background."""
        D, wn0, J = self.R["design"], self.wn0, self.J
        coords = {j: wn0.get_node(j).coordinates for j in J}
        grid = collections.defaultdict(list)
        for j, (x, y) in coords.items():
            grid[(int(x // 50), int(y // 50))].append(j)
        cust = set(self.cust)
        hnode = []
        for x, y in hydrants:
            cand = [j for X in range(int(x // 50) - 1, int(x // 50) + 2)
                    for Y in range(int(y // 50) - 1, int(y // 50) + 2) for j in grid.get((X, Y), ())]
            if cand:
                j = min(cand, key=lambda j: math.dist(coords[j], (x, y)))
                if math.dist(coords[j], (x, y)) <= 10:
                    hnode.append(j)
        hset = sorted(set(hnode))
        random.seed(seed)
        sample = [j for j in random.sample(hset, min(pool, len(hset))) if j in cust][:n]
        k = max(1, int(D.get("fire_hydrants", 1)))
        out = []
        for j in sample:
            others = sorted((h for h in hset if h != j), key=lambda h: math.dist(coords[h], coords[j]))[:k - 1]
            flowing = [j] + [h for h in others if math.dist(coords[h], coords[j]) <= D.get("fire_hydrant_spacing", 200.0)]
            q = D["fire_flow"] / len(flowing)
            try:
                _, res = self.design_snapshot(fire=[(h, q) for h in flowing], background=D.get("fire_background", 2 / 3))
                p = min(float(res.node["pressure"].iloc[0][h]) for h in flowing)
            except Exception:  # noqa: BLE001
                p = float("nan")
            out.append((j, len(flowing), round(p, 1)))
        ok = [r for r in out if r[2] >= D.get("fire_residual", 12.0)]
        return dict(samples=len(out), passing=len(ok), residuals_m=sorted(r[2] for r in out),
                    hydrants_used=collections.Counter(r[1] for r in out))

    def hydraulic_metrics(self, wn, res):
        R, cust, cust_w = self.R, self.cust, self.cust_w
        p = res.node["pressure"].iloc[0]
        h = res.node["head"].iloc[0]
        q = res.link["flowrate"].iloc[0]
        st = res.link["status"].iloc[0]
        pc = p[cust].values
        out = collections.OrderedDict()
        out["customer_p05_m"] = round(float(np.percentile(pc, 5)), 1)
        out["customer_p50_m"] = round(float(np.median(pc)), 1)
        out["customer_p95_m"] = round(float(np.percentile(pc, 95)), 1)
        out["share_customer_demand_below_22m"] = round(float(cust_w[pc < R["p_min_service"]].sum() / cust_w.sum()), 4)
        out["share_customer_demand_below_0m"] = round(float(cust_w[pc < 0].sum() / cust_w.sum()), 4)
        out["share_customer_demand_above_80m"] = round(float(cust_w[pc > R["p_max_static"]].sum() / cust_w.sum()), 4)
        if R.get("design", {}).get("p_target_max"):
            out["share_customer_demand_above_target_max"] = round(float(
                cust_w[pc > R["design"]["p_target_max"]].sum() / cust_w.sum()), 4)
        L_tot = v_over = v_over2 = 0.0
        hl_tr_len = hl_tr_over = 0.0
        for n in wn.pipe_name_list:
            l = wn.get_link(n)
            if l.initial_status == self.wntr.network.LinkStatus.Closed:
                continue
            A = math.pi * l.diameter ** 2 / 4
            v = abs(q[n]) / A
            L_tot += l.length
            if v > 2.0:
                v_over += l.length
            if v > R["v_max_design"]:
                v_over2 += l.length
            if l.diameter >= 0.3 and l.length > 20:
                g = abs(h[l.start_node_name] - h[l.end_node_name]) / l.length * 1000
                hl_tr_len += l.length
                if g > R["hl_trunk_max"]:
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

    def structure_metrics(self):
        import networkx as nx
        wn0, J = self.wn0, self.J
        out = collections.OrderedDict()
        real = [wn0.get_link(n) for n in wn0.pipe_name_list if not n.startswith("L_")]
        L = sum(l.length for l in real)
        out["pipe_km"] = round(L / 1000, 1)
        bins = [(0, 0.0999, "<DN100"), (0.0999, 0.1001, "DN100"), (0.1001, 0.2999, "DN101-299"),
                (0.2999, 0.5999, "DN300-599"), (0.5999, 9, ">=DN600")]
        out["length_share_by_diameter"] = {lab: round(sum(l.length for l in real if lo <= l.diameter < hi) / L, 3)
                                           for lo, hi, lab in bins}
        deg = collections.Counter()
        for _, l in wn0.links():
            deg[l.start_node_name] += 1
            deg[l.end_node_name] += 1
        out["junction_mean_degree"] = round(sum(deg[j] for j in J) / len(J), 2)
        out["dead_end_share"] = round(sum(1 for j in J if deg[j] == 1) / len(J), 3)
        G = wn0.to_graph().to_undirected()
        comps = nx.number_connected_components(G)
        out["independent_loops"] = G.number_of_edges() - G.number_of_nodes() + comps
        out["components"] = comps
        z = np.array([wn0.get_node(j).elevation for j in J])
        out["junction_elev_min_p50_max_m"] = [round(float(z.min()), 1), round(float(np.median(z)), 1),
                                              round(float(z.max()), 1)]
        n_meters = sum(v for k, v in self.build["meters"].items() if k.startswith("allocated"))
        out["meters_allocated"] = n_meters
        out["m_main_per_meter"] = round(L / n_meters, 1)
        out["avg_day_demand_Lps"] = round(sum(sum(d.values()) for d in self.dem_cat.values()) * 1000, 1)
        out["avg_day_demand_L_per_person_day"] = round(out["avg_day_demand_Lps"] * 86400 / self.R["kpi_population"], 0)
        out["peak_hour_of_avg_day"] = self.peak_h
        out["avg_day_peak_hour_factor"] = round(self.hourly_total(self.peak_h) / out["avg_day_demand_Lps"], 2)
        return out

    def fire_flows(self, hydrants, n=20, pool=200, seed=42):
        R, wn0, J = self.R, self.wn0, self.J
        random.seed(seed)
        sample = random.sample(hydrants, min(pool, len(hydrants)))
        coords = {j: wn0.get_node(j).coordinates for j in J}
        grid = collections.defaultdict(list)
        for j, (x, y) in coords.items():
            grid[(int(x // 50), int(y // 50))].append(j)
        cust = set(self.cust)
        fire = []
        for x, y in sample:
            if len(fire) >= n:
                break
            cand = [j for X in range(int(x // 50) - 1, int(x // 50) + 2)
                    for Y in range(int(y // 50) - 1, int(y // 50) + 2) for j in grid.get((X, Y), ())]
            if not cand:
                continue
            j = min(cand, key=lambda j: math.dist(coords[j], (x, y)))
            if math.dist(coords[j], (x, y)) > 10 or j not in cust:
                continue
            try:
                _, res = self.snapshot(hour=self.peak_h, fire_node=j, fire_lps=R["fire_flow"])
                p_fire = float(res.node["pressure"].iloc[0][j])
            except Exception:  # noqa: BLE001
                p_fire = float("nan")
            fire.append((j, round(p_fire, 1)))
        ok = [p for _, p in fire if p >= R["fire_residual"]]
        return dict(samples=len(fire), passing_12m=len(ok), residuals_m=sorted(p for _, p in fire))

    def low_pressure_diagnosis(self):
        """Causes of low pressure and the pipes behind them, from the EPANET run; also writes <city>_low_pressure.csv."""
        p, head, flow = self.epanet
        limits = [0.0, self.R["p_min_service"]]
        out, cause = diagnose(
            Net.from_inp(self.inp), {j: w * 1000 for j, w in zip(self.cust, self.cust_w)},
            dict(zip(self.cust, p.values.min(axis=0).tolist())), (flow.iloc[self.peak_h] * 1000).to_dict(),
            head.iloc[self.peak_h].to_dict(), limits, self.R.get("hl_limits", HL_LIMITS), self.R["v_max_design"])
        self.write_low_pressure(p.values, p.values < 0, cause[0.0])
        return out

    def write_low_pressure(self, p, below, cause):
        """<city>_low_pressure.csv: every customer junction below 0 m at some hour of the average day, with the hours
        and the cause (wntrace.lowpressure)."""
        with open(self.city.out("_low_pressure.csv"), "w") as f:
            f.write("junction,customer_demand_Lps,lowest_pressure_m,cause,hours_below_0m\n")
            for i in np.flatnonzero(below.any(axis=0)):
                hours = " ".join(str(h) for h in np.flatnonzero(below[:, i]))
                f.write(f"{self.cust[i]},{self.cust_w[i] * 1000:.5f},{p[:, i].min():.1f},{cause[self.cust[i]]},{hours}\n")

    def epanet_24h(self):
        try:
            wn = self.wntr.network.WaterNetworkModel(self.inp)
            tmpdir = tempfile.mkdtemp(prefix="wntrace_")  # short path: EPANET limits file names to ~255 chars
            prefix = os.path.join(tmpdir, "ep")
            res = self.wntr.sim.EpanetSimulator(wn).run_sim(file_prefix=prefix)
            pp = res.node["pressure"][self.cust]
            warn = collections.Counter()
            with open(prefix + ".rpt") as f:
                for line in f:
                    if "WARNING" in line:
                        warn[re.sub(r" at [0-9:]+ hrs\.?", "",
                                    re.sub(r"(Pump|PRV|Node|Link|Valve) \S+", r"\1 X", line.strip()))] += 1
            shutil.rmtree(tmpdir, ignore_errors=True)
            below = pp.values < 0
            self.epanet = (pp, res.node["head"], res.link["flowrate"])
            return dict(ok=True, timesteps=len(pp),
                        customer_junctions_below_0m_by_hour=[int(n) for n in below.sum(axis=1)],
                        share_customer_demand_ever_below_0m=round(float(
                            self.cust_w[below.any(axis=0)].sum() / self.cust_w.sum()), 4),
                        median_customer_p_by_hour=[round(float(pp.iloc[i].median()), 1) for i in range(len(pp))],
                        share_customer_demand_below_22m_peak=round(float(
                            self.cust_w[pp.iloc[self.peak_h].values < self.R["p_min_service"]].sum()
                            / self.cust_w.sum()), 4),
                        warnings=dict(warn))
        except Exception as e:  # noqa: BLE001
            return dict(ok=False, error=str(e)[:300])


def _rows_or_error(rows, scenario, label):
    """Keep rows that need `scenario` only if it solved; otherwise one FAIL row naming the solver error."""
    if "error" in scenario:
        return [(f"{label}: WNTR snapshot solves", "did not converge: " + scenario["error"][:60], "FAIL")]
    return rows


def structural_rows(t):
    """Rows of the solver-free checks. INFO rows describe the model for optimisation users; they are not criteria."""
    if not t:
        return []  # report written before these checks existed
    big = t["zones_without_reservoir_or_demand_above_stub"]
    lift = t["pumps_below_static_lift"]
    return [
        ("Demand that no reservoir can feed", f"{t['unfeedable_demand_Lps']:g} L/s, "
         f"{len(t['unfeedable_pockets'])} unreachable pockets",
         verdict(t["unfeedable_demand_Lps"] == 0 and not t["unfeedable_pockets"], t["unfeedable_demand_Lps"] == 0)),
        (f"Zones without reservoir or demand, over {STUB_MAX_NODES} nodes (head undetermined)", f"{big}",
         verdict(big == 0)),
        ("Zones fed only through pumps or PRVs (head undetermined if these close)",
         f"{t['zones_without_reservoir']} of {t['zones']}, {t['zones_without_reservoir_junctions']} nodes, "
         f"{t['zones_without_reservoir_demand_Lps']} L/s", "INFO"),
        ("Devices bypassed by open pipes", f"{len(t['bypassed_pumps'])} of {t['open_pumps']} pumps, "
         f"{len(t['bypassed_valves'])} of {t['open_valves']} PRVs", "INFO"),
        ("Pumps whose static lift exceeds their shutoff head (assessed: pumps between two zones with reservoirs)",
         f"{len(lift)} of {t['pumps_lift_assessed']} assessed, {t['open_pumps']} open"
         + (f" ({', '.join(p['pump'] for p in lift[:5])}{', ...' if len(lift) > 5 else ''})" if lift else ""), "INFO"),
        ("Pipes under 1 m; node pairs joined by parallel pipes",
         f"{t['pipes_under_1m']} of {t['pipes']}; {t['parallel_pipe_pairs']}", "INFO"),
    ]


def low_pressure_rows(t):
    """INFO rows: why customers have low pressure at some hour of the average day."""
    if not t:
        return []
    label = {"source_too_low": "source too low", "prv_setting": "PRV setting", "head_loss": "head loss"}
    rows = [(f"EPANET 24 h: demand ever below {limit[:-1]} m, by cause",
             f"{sum(s.values()):.1%}: " + ", ".join(f"{label[c]} {s[c]:.1%}" for c in CAUSES), "INFO")
            for limit, s in t["share_of_customer_demand_below"].items()]
    if t["bottlenecks"]:
        b = t["bottlenecks"][0]
        dn = "-".join(f"{d:g}" for d in sorted({b["diameters_mm"][0], b["diameters_mm"][-1]}))
        rows.append(("Worst bottleneck (pipes over the head loss or velocity limit that supply low-pressure demand)",
                     f"{b['pipes'][0]}: DN{dn}, {b['length_m']:.0f} m, {b['peak_flow_Lps']:.0f} L/s, loses "
                     f"{b['head_loss_m']:.0f} m before {b['low_demand_behind_Lps']:.2g} L/s of low-pressure demand; "
                     f"{t['bottleneck_count']} in all", "INFO"))
    return rows


def verdict_rows(report, R):
    s, pk, pd, st = report["structure"], report["avg_day_peak_hour"], report["peak_day_peak_hour"], report["static"]
    lpcd_kpi = R["kpi_sourced_Lps"] * 86400 / R["kpi_population"]
    ad = R.get("design_ad_L_per_person")
    lo, hi = R.get("m_per_customer_range", [20, 45])
    rows = [(f"Mains length vs KPI ({R['kpi_mains_km']:,.0f} km)", f"{s['pipe_km']} km",
             verdict(abs(s['pipe_km'] / R['kpi_mains_km'] - 1) < 0.1))]
    if R.get("kpi_connections"):
        rows.append((f"Customers vs connections ({R['kpi_connections'] / 1000:.1f}k connections / "
                     f"{R['kpi_properties'] / 1000:.1f}k properties)", f"{s['meters_allocated']}",
                     verdict(0.8 < s['meters_allocated'] / R['kpi_connections'] < 1.1)))
    rows += [
        (f"Main length per customer (KPI ~{R['kpi_m_per_property']:.0f} m/property; range {lo}-{hi})",
         f"{s['m_main_per_meter']} m", verdict(lo < s['m_main_per_meter'] < hi)),
        (f"Average-day demand vs sourced ({R['kpi_sourced_Lps']:,.0f} L/s)", f"{s['avg_day_demand_Lps']} L/s",
         verdict(abs(s['avg_day_demand_Lps'] / R['kpi_sourced_Lps'] - 1) < 0.05)),
        (f"Demand per capita (KPI {lpcd_kpi:.0f} L/p/d" + (f"; design AD {ad[0]}-{ad[1]}" if ad else "") + ")",
         f"{s['avg_day_demand_L_per_person_day']:.0f} L/p/d",
         verdict(abs(s['avg_day_demand_L_per_person_day'] / lpcd_kpi - 1) < 0.15)),
        ("Share of length < DN100 (rider mains)", f"{s['length_share_by_diameter']['<DN100']:.1%}",
         verdict(s['length_share_by_diameter']['<DN100'] < 0.25, True)),
        ("Dead-end junction share", f"{s['dead_end_share']:.1%}", verdict(s['dead_end_share'] < 0.2, True)),
    ]
    rows += structural_rows(report.get("structural_checks"))
    if "error" not in st:
        rows.append((f"Near-static pressure > {R['p_max_static']:.0f} m (share of customer demand)",
                     f"{st['share_customer_demand_above_80m']:.1%}",
                     verdict(st['share_customer_demand_above_80m'] < 0.05, st['share_customer_demand_above_80m'] < 0.15)))
    else:
        rows += _rows_or_error([], st, "Near-static")
    if "error" not in pk:
        rows += [
            (f"Avg-day peak hour: demand below {R['p_min_service']:.0f} m",
             f"{pk['share_customer_demand_below_22m']:.1%}",
             verdict(pk['share_customer_demand_below_22m'] < 0.02, pk['share_customer_demand_below_22m'] < 0.05)),
            ("Avg-day peak hour: median customer pressure", f"{pk['customer_p50_m']} m",
             verdict(30 <= pk['customer_p50_m'] <= 70)),
            (f"Avg-day peak hour: pipe length with v > {R['v_max_design']} m/s",
             f"{pk['share_pipe_length_v_above_2.5']:.2%}",
             verdict(pk['share_pipe_length_v_above_2.5'] < 0.005, pk['share_pipe_length_v_above_2.5'] < 0.02)),
            (f"Avg-day peak hour: trunk length with > {R['hl_trunk_max']:.0f} m/km",
             f"{pk['share_trunk_length_headloss_above_5m_per_km']:.1%}",
             verdict(pk['share_trunk_length_headloss_above_5m_per_km'] < 0.05,
                     pk['share_trunk_length_headloss_above_5m_per_km'] < 0.15)),
            ("Avg-day peak hour: reservoir gross inflow (circulation artefact)",
             f"{pk['reservoir_gross_inflow_Lps']} L/s vs net {pk['reservoir_net_supply_Lps']}",
             verdict(pk['reservoir_gross_inflow_Lps'] < 0.2 * pk['reservoir_net_supply_Lps'],
                     pk['reservoir_gross_inflow_Lps'] < pk['reservoir_net_supply_Lps'])),
        ]
    else:
        rows += _rows_or_error([], pk, "Avg-day peak hour")
    if "error" not in pd:
        rows.append((f"Design peak day x peak hour: demand below {R['p_min_service']:.0f} m",
                     f"{pd['share_customer_demand_below_22m']:.1%}",
                     verdict(pd['share_customer_demand_below_22m'] < 0.05, pd['share_customer_demand_below_22m'] < 0.15)))
    else:
        rows += _rows_or_error([], pd, "Design peak day x peak hour")
    D = R.get("design")
    if D:
        dz = report.get("design_peak_hour", {})
        lab = D.get("label", "utility design")
        rows += _rows_or_error([(
            f"{lab}: PH = {D['ph_ad']}x AD, reservoirs "
            + (f"-{D['reservoir_drawdown_fraction']:.0%} of depth" if "reservoir_drawdown_fraction" in D
               else f"-{D.get('reservoir_drawdown', 0):g} m") + ", design C: demand below "
            f"{R['p_min_service']:.0f} m", f"{dz.get('share_customer_demand_below_22m', float('nan')):.1%}",
            verdict(dz.get('share_customer_demand_below_22m', 1) < 0.05,
                    dz.get('share_customer_demand_below_22m', 1) < 0.15))], dz, lab)
        if "share_customer_demand_above_target_max" in st:
            rows.append((f"Near-static pressure > {D['p_target_max']:.0f} m (target maximum)",
                         f"{st['share_customer_demand_above_target_max']:.1%}",
                         verdict(st['share_customer_demand_above_target_max'] < 0.25, True)))
        df = report.get("design_fire_flow")
        if df:
            rows.append((f"{lab}: fire flow {D['fire_flow']:g} L/s from up to {D.get('fire_hydrants', 1)} hydrants, "
                         f"2/3 PH background, residual >= {D.get('fire_residual', 12):g} m",
                         f"{df['passing']}/{df['samples']} hydrants",
                         verdict(df['passing'] >= 0.8 * df['samples'], df['passing'] >= 0.5 * df['samples'])))
    ep = report.get("epanet_24h", {})
    if ep:
        unbal = ep.get("warnings", {}).get("WARNING: System unbalanced", 0)
        rows.append(("EPANET 2.2 runs 24 h extended period",
                     f"{ep.get('timesteps', 0)} steps, warnings {sum(ep.get('warnings', {}).values())}"
                     if ep.get("ok") else "not run (" + ep.get("error", "")[:60] + ")", verdict(ep.get("ok", False))))
        if ep.get("ok"):
            rows.append(("EPANET: hydraulically balanced at every step", f"{unbal} unbalanced steps", verdict(unbal == 0)))
            rows.append((f"EPANET: peak-hour demand below {R['p_min_service']:.0f} m",
                         f"{ep['share_customer_demand_below_22m_peak']:.1%}",
                         verdict(ep['share_customer_demand_below_22m_peak'] < 0.02,
                                 ep['share_customer_demand_below_22m_peak'] < 0.05)))
            if "error" not in pk:
                rows.append((f"EPANET vs WNTR: peak-hour demand below {R['p_min_service']:.0f} m",
                             f"{ep['share_customer_demand_below_22m_peak']:.1%} vs {pk['share_customer_demand_below_22m']:.1%}",
                             verdict(abs(ep['share_customer_demand_below_22m_peak']
                                         - pk['share_customer_demand_below_22m']) < 0.01)))
    rows += low_pressure_rows(report.get("low_pressure_diagnosis"))
    ff = report["fire_flow"]
    if ff.get("error"):
        rows.append((f"Fire flow {R['fire_flow']:.0f} L/s at peak hour", "not run: " + ff["error"], "FAIL"))
        return rows
    rows.append((f"Fire flow {R['fire_flow']:.0f} L/s at peak hour, residual >= {R['fire_residual']:.0f} m",
                 f"{ff['passing_12m']}/{ff['samples']} hydrants",
                 verdict(ff['passing_12m'] >= 0.8 * ff['samples'], ff['passing_12m'] >= 0.5 * ff['samples'])))
    return rows


def render_report(city, report=None):
    """Write models/<city>/sanity_report.md from the report (or the saved sanity_report.json); returns the table."""
    if report is None:
        with open(city.out_dir / "sanity_report.json") as f:
            report = json.load(f)
    rows = verdict_rows(report, city.check)
    md = [f"# {city.title} model - sanity report", "",
          "Smell tests, not validation. Criteria and sources: see README.md and cities/"
          f"{city.name}/city.toml.", "",
          "| Check | Model | Verdict |", "|---|---|---|"]
    md += [f"| {a} | {b} | {v} |" for a, b, v in rows]
    table = "\n".join(md)
    md += ["", "## Raw metrics", "", "```json", json.dumps(report, indent=1), "```", ""]
    with open(city.out_dir / "sanity_report.md", "w") as f:
        f.write("\n".join(md))
    return table


def check_city(city, epanet=True):
    warnings.simplefilter("ignore")
    ad = city.adapter()
    hydrants = ad.hydrants(city) if hasattr(ad, "hydrants") else ad.load(city).hydrants
    c = Checker(city)
    R = c.R
    report = collections.OrderedDict()
    print("structure ...", flush=True)
    report["structure"] = c.structure_metrics()
    report["structural_checks"] = structural_checks(Net.from_inp(c.inp))
    for key, label, kw in (("static", "near-static (5% of 03:00 demand)", dict(hour=3, mult=0.05)),
                           ("avg_day_night", "average day, 03:00", dict(hour=3)),
                           ("avg_day_peak_hour", f"average day, peak hour {c.peak_h}:00", dict(hour=c.peak_h)),
                           ("peak_day_peak_hour", "design peak day x peak hour", dict(hour=c.peak_h, mult=R["pd_factor"]))):
        print(label, "...", flush=True)
        try:  # near-static uses 5% demand because check valves need some flow to converge
            report[key] = c.hydraulic_metrics(*c.snapshot(**kw))
        except Exception as e:  # noqa: BLE001 - a non-converging snapshot is itself a finding
            report[key] = {"error": str(e)[:200]}
    print("fire flows ...", flush=True)
    report["fire_flow"] = c.fire_flows(hydrants) if "error" not in report["avg_day_peak_hour"] else \
        dict(samples=0, passing_12m=0, residuals_m=[], error="peak-hour snapshot did not converge")
    if R.get("design"):
        print("utility design peak hour ...", flush=True)
        try:
            report["design_peak_hour"] = c.hydraulic_metrics(*c.design_snapshot())
        except Exception as e:  # noqa: BLE001
            report["design_peak_hour"] = {"error": str(e)[:200]}
        if R["design"].get("fire_flow") and "error" not in report["design_peak_hour"]:
            print("utility design fire flows ...", flush=True)
            report["design_fire_flow"] = c.design_fire_flows(hydrants)
    if epanet:
        print("EPANET 24 h ...", flush=True)
        report["epanet_24h"] = c.epanet_24h()
        if report["epanet_24h"]["ok"]:
            report["low_pressure_diagnosis"] = c.low_pressure_diagnosis()
    with open(city.out_dir / "sanity_report.json", "w") as f:
        json.dump(report, f, indent=1)
    print(render_report(city, report))
    return report
