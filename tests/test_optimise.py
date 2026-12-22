"""Optimisation variant: each step on a small hand-made network."""
from types import SimpleNamespace

import pytest

from wntrace import optimise as opt
from wntrace.structure import Net, structural_checks
from wntrace.write import write_inp


def net(junctions, reservoirs, links):
    """junctions: {id: (RES, LOSS)}; reservoirs: {id: head}; links: (id, kind, from, to[, overrides])."""
    ids = [*reservoirs, *junctions]
    nodes = []
    for k, i in enumerate(ids):
        res, loss = junctions.get(i, (0.0, 0.0))
        nodes.append(dict(id=i, kind="reservoir" if i in reservoirs else "junction", elev=reservoirs.get(i, 10.0),
                          xy=(100.0 * k, 0.0), dem=dict(RES=res, NR=0.0, LOSS=loss), demand=res + loss))
    KL = []
    for i, kind, a, z, *more in links:
        a, z = ids.index(a), ids.index(z)
        l = dict(id=i, kind=kind, n1=a, n2=z, closed=False, coords=[nodes[a]["xy"], nodes[z]["xy"]])
        l.update({"PIPE": dict(length=50.0, diam=150.0, C=130), "PUMP": dict(curve=[20.0, 30.0]),
                  "PRV": dict(setting=40.0, diam=150.0)}[kind])
        l.update(*more)
        KL.append(l)
    return SimpleNamespace(nodes=nodes, K=list(range(len(ids))), KL=KL, sources=list(range(len(reservoirs))))


def link_ids(b):
    return [l["id"] for l in b.KL]


def node_ids(b):
    return [b.nodes[n]["id"] for n in b.K]


def test_closed_devices_go_but_closed_pipes_stay():
    b = net({"A": (1, 0), "B": (1, 0)}, {"R": 50, "OFF": 20},
            [("L1", "PIPE", "R", "A"), ("L2", "PIPE", "OFF", "A", dict(closed=True)), ("P", "PIPE", "A", "B"),
             ("P_ZB", "PIPE", "A", "B", dict(closed=True)), ("PU", "PUMP", "A", "B", dict(closed=True))])
    assert opt.drop_closed_devices(b) == ["L2", "PU"]
    assert link_ids(b) == ["L1", "P", "P_ZB"] and node_ids(b) == ["R", "A", "B"]


def test_only_short_bypasses_remove_a_device():
    b = net({"A": (1, 0), "B": (1, 0), "C": (1, 0), "D": (1, 0), "E": (1, 0)}, {"R": 50},
            [("L", "PIPE", "R", "A"), ("P1", "PIPE", "A", "B"), ("P2", "PIPE", "B", "C", dict(length=900.0)),
             ("PU_SHORT", "PUMP", "A", "B"), ("PU_BESIDE_PRV", "PUMP", "B", "C"), ("P3", "PIPE", "C", "E", dict(length=800.0)),
             ("PU_LONG", "PUMP", "B", "E"), ("PRV_ZONE", "PRV", "C", "D"), ("PRV_LONG", "PRV", "C", "B")])
    assert opt.drop_bypassed_devices(b, 100.0) == ({"PU_SHORT": 50.0, "PU_BESIDE_PRV": 1.0}, {"PRV_LONG": 900.0}, {"PU_LONG": 801.0})
    assert link_ids(b) == ["L", "P1", "P2", "P3", "PU_LONG", "PRV_ZONE", "PRV_LONG"]
    assert b.KL[-1]["kind"] == "PIPE" and b.KL[-2]["kind"] == "PRV"
    assert opt.drop_bypassed_devices(b, 1000.0, keep=["PU_LONG"]) == ({}, {}, {"PU_LONG": 801.0})


def test_dead_end_stubs_go_unless_they_hold_customers():
    b = net({"A": (1, 0), "S1": (0, 0.001), "S2": (0, 0.002), "HOUSE": (0.1, 0)}, {"R": 50},
            [("L", "PIPE", "R", "A"), ("PU", "PUMP", "A", "S1"), ("P", "PIPE", "S1", "S2"),
             ("P_ZB", "PIPE", "S2", "A", dict(closed=True)), ("PRV", "PRV", "A", "HOUSE")])
    dropped, joined = opt.drop_device_stubs(b, 5)
    assert dropped == [dict(device="PU", nodes=["S1", "S2"], leakage_Lps=0.003)] and joined == []
    assert link_ids(b) == ["L", "PRV"] and node_ids(b) == ["R", "A", "HOUSE"]


def test_booster_and_outlet_prv_become_the_booster():
    b = net({"A": (1, 0), "MID": (0, 0.001), "Z": (2, 0)}, {"R": 50},
            [("L", "PIPE", "R", "A"), ("PU", "PUMP", "A", "MID"), ("PC", "PRV", "MID", "Z", dict(setting=33.0))])
    dropped, joined = opt.drop_device_stubs(b, 5)
    assert dropped == [] and joined == [dict(kept="PU", removed="PC", nodes=["MID"], leakage_Lps=0.001)]
    pu = b.KL[1]
    assert (b.nodes[pu["n1"]]["id"], b.nodes[pu["n2"]]["id"]) == ("A", "Z")
    assert b.nodes[pu["n2"]]["demand"] == 2.001  # the stub's leakage moved
    t = structural_checks(Net.from_builder(b))
    assert t["zones_without_reservoir_or_demand"] == 0 and t["unfeedable_demand_Lps"] == 0


def test_pump_with_a_relief_valve_back_to_its_inlet_goes():
    links = [("L", "PIPE", "R", "A"), ("PU", "PUMP", "A", "MID"), ("RELIEF", "PRV", "MID", "A")]
    b = net({"A": (1, 0), "MID": (0, 0.001)}, {"R": 50}, links)
    dropped, joined = opt.drop_device_stubs(b, 5)
    assert joined == [] and dropped == [dict(device="PU", returned_by="RELIEF", nodes=["MID"], leakage_Lps=0.001)]
    assert link_ids(b) == ["L"]
    b = net({"A": (1, 0), "MID": (0, 0.001)}, {"R": 50}, links)
    assert opt.drop_device_stubs(b, 5, keep=["RELIEF"]) == ([], []) and len(b.KL) == 3


def test_two_prvs_in_series_keep_the_downstream_one():
    b = net({"A": (1, 0), "MID": (0, 0), "Z": (2, 0)}, {"R": 50},
            [("L", "PIPE", "R", "A"), ("PRV1", "PRV", "A", "MID"), ("PRV2", "PRV", "MID", "Z", dict(setting=25.0))])
    _, joined = opt.drop_device_stubs(b, 5)
    assert joined[0]["kept"] == "PRV2" and link_ids(b) == ["L", "PRV2"] and b.KL[1]["setting"] == 25.0


def test_duplicate_pipe_on_the_same_line_goes_and_the_wider_stays():
    b = net({"A": (1, 0), "B": (1, 0)}, {"R": 50},
            [("L", "PIPE", "R", "A"), ("P", "PIPE", "A", "B"), ("TWIN", "PIPE", "B", "A", dict(diam=300.0)),
             ("DETOUR", "PIPE", "A", "B", dict(coords=[(100.0, 0.0), (150.0, 40.0), (200.0, 0.0)])),
             ("SHUT", "PIPE", "A", "B", dict(closed=True))])
    assert opt.drop_duplicate_pipes(b) == [dict(removed="P", diam=150.0, kept="TWIN", kept_diam=300.0)]
    assert link_ids(b) == ["L", "TWIN", "DETOUR", "SHUT"]


def test_short_pipes_contract_and_keep_the_demand():
    b = net({"A": (1, 0), "B": (0, 0.5), "C": (3, 0), "D": (1, 0)}, {"R": 50},
            [("L", "PIPE", "R", "A", dict(length=0.5, cv=True)), ("S1", "PIPE", "A", "B", dict(length=0.4)),
             ("S2", "PIPE", "B", "C", dict(length=0.3)), ("LOOP", "PIPE", "A", "C", dict(length=30.0)),
             ("SHUT", "PIPE", "C", "D", dict(length=0.2, closed=True)), ("P", "PIPE", "C", "D")])
    r = opt.contract_short_pipes(b, 1.0, 1000.0)
    assert r == dict(nodes_merged=2, pipes_removed=3, pipes_under_max_length_left=2)
    assert link_ids(b) == ["L", "SHUT", "P"]  # the source link and the closed pipe are not contracted
    assert node_ids(b) == ["R", "C", "D"]
    c = b.nodes[b.K[1]]
    assert c["demand"] == 4.5 and c["dem"] == dict(RES=4.0, NR=0.0, LOSS=0.5)
    assert b.KL[0]["coords"][-1] == c["xy"]


def test_contraction_respects_span_and_devices():
    def links(kind):
        return [("L", "PIPE", "R", "A"), ("S1", "PIPE", "A", "B", dict(length=0.4)),
                ("S2", "PIPE", "B", "C", dict(length=0.5)), ("X", kind, "A", "C")]
    b = net({"A": (1, 0), "B": (1, 0), "C": (1, 0)}, {"R": 50}, links("PIPE"))
    assert opt.contract_short_pipes(b, 1.0, 150.0)["nodes_merged"] == 1  # nodes are 100 m apart: two fit, not three
    b = net({"A": (1, 0), "B": (1, 0), "C": (1, 0)}, {"R": 50}, links("PRV"))
    assert opt.contract_short_pipes(b, 1.0, 1000.0)["nodes_merged"] == 1  # the PRV keeps two distinct ends
    assert all(l["n1"] != l["n2"] for l in b.KL)


DEV = dict(peak_factor=3.0, service_head=27.0, max_head=80.0, pump_margin=5.0, pump_min_head=10.0, pump_min_flow=1.0,
           pump_velocity=1.0, min_suction=10.0, prv_bounds=[15.0, 80.0])
ENERGY = dict(price=0.2, tariff=[1.0] * 16 + [2.0] * 5 + [1.0] * 3, efficiency=[[0.5, 60.0], [1.0, 75.0], [1.5, 60.0]])


def test_booster_is_sized_from_the_zones_it_feeds():
    # R (60) - A =PU=> B - C (hill 40 m) =PRV=> D; D's demand is carried by the pump too
    b = net({"A": (1, 0), "B": (2, 0), "C": (2, 0), "D": (1, 1)}, {"R": 60},
            [("L", "PIPE", "R", "A"), ("PU", "PUMP", "A", "B"), ("P", "PIPE", "B", "C"), ("PRV", "PRV", "C", "D")])
    b.nodes[3]["elev"] = 40.0
    heads = {n: (58.0, 59.0, 60.0) for n in b.K}
    heads[3] = (70.0, 71.0, 72.0)
    r = opt.size_devices(b, heads, {}, DEV)
    # target level 40 + 27 = 67; lift 67 - 58 + 5 = 14; flow 3 x (2 + 2 + 2)
    assert r["PU"] == dict(design_flow_Lps=18.0, design_head_m=14.0)
    assert b.KL[1]["points"] == [[0.0, 17.5], [18.0, 14.0], [27.0, 9.1]]
    assert r["PRV"] == dict(setting_m=27.0)  # D: ground 10 + 27 = 37


def test_pump_into_a_zone_with_reservoirs_lifts_to_its_highest_level_within_the_main():
    b = net({"A": (1, 0), "B": (500, 0)}, {"R": 30, "S": 80},
            [("L", "PIPE", "R", "A"), ("PU", "PUMP", "A", "B"), ("L2", "PIPE", "S", "B")])
    r = opt.size_devices(b, {n: (-200.0, 0.0, 80.0) for n in b.K}, {}, DEV)
    # suction zone fails in the base model (-200 m): 10 m of suction pressure is assumed instead -> 80 - 20 + 5
    assert r["PU"] == dict(design_flow_Lps=17.7, design_head_m=65.0)  # DN150 at 1 m/s


def test_prv_between_reservoir_zones_stays_only_if_it_reduces():
    b = net({"A": (1, 0), "B": (1, 0)}, {"R": 80, "S": 60},
            [("L", "PIPE", "R", "A"), ("SHUT", "PRV", "A", "B"), ("REDUCES", "PRV", "A", "B"), ("L2", "PIPE", "S", "B")])
    heads = {0: (80,) * 3, 1: (60,) * 3, 2: (80,) * 3, 3: (55, 60, 62)}
    r = opt.size_devices(b, heads, {"SHUT": 0.0, "REDUCES": 5.0}, DEV)
    assert r == dict(SHUT=dict(replaced_by="closed pipe"), REDUCES=dict(setting_m=40.0))
    assert (b.KL[1]["kind"], b.KL[1]["closed"], b.KL[2]["kind"]) == ("PIPE", True, "PRV")
    heads[2] = (60.2,) * 3
    assert opt.size_devices(b, heads, {"REDUCES": 5.0}, DEV) == dict(REDUCES=dict(replaced_by="open pipe"))
    assert (b.KL[2]["kind"], b.KL[2]["closed"]) == ("PIPE", False)


def test_prv_is_not_shut_if_kept_or_the_only_feed():
    b = net({"A": (1, 0), "Z": (0, 0.005)}, {"R": 80}, [("L", "PIPE", "R", "A"), ("FEED", "PRV", "A", "Z")])
    heads = {0: (80,) * 3, 1: (80,) * 3, 2: (50,) * 3}
    assert opt.size_devices(b, heads, {"FEED": 0.005}, DEV) == dict(FEED=dict(setting_m=40.0))  # leakage only, no customer
    b = net({"A": (1, 0), "B": (1, 0)}, {"R": 80, "S": 60},
            [("L", "PIPE", "R", "A"), ("SHUT", "PRV", "A", "B"), ("L2", "PIPE", "S", "B")])
    heads = {0: (80,) * 3, 1: (60,) * 3, 2: (80,) * 3, 3: (60,) * 3}
    assert opt.size_devices(b, heads, {"SHUT": 0.0}, DEV, keep=["SHUT"]) == dict(SHUT=dict(setting_m=40.0))


def test_unbalanced_hours_are_left_out(monkeypatch):
    pd, wntr = pytest.importorskip("pandas"), pytest.importorskip("wntr")
    b = net({"A": (1, 0)}, {"R": 60}, [("L", "PIPE", "R", "A")])
    for n in b.nodes:
        n.update(ground=n["elev"], src=[("T", "R", "")])
    b.city = SimpleNamespace(output=dict(title_lines=["t"]), crs_label="", patterns=dict(residential=[1.0] * 24,
                                                                                        nonresidential=[1.0] * 24))

    def run_sim(self, file_prefix):
        with open(file_prefix + ".rpt", "w") as f:
            f.write("  WARNING: System unbalanced at 1:00:00 hrs.\n")
        t = [0, 3600, 7200]
        return SimpleNamespace(node={"head": pd.DataFrame({"R": [60.0] * 3, "A": [58.0, -9e5, 56.0]}, index=t)},
                               link={"flowrate": pd.DataFrame({"L": [0.001, 250.0, 0.003]}, index=t)})
    monkeypatch.setattr(wntr.sim.EpanetSimulator, "run_sim", run_sim)
    heads, flows, hours = opt.simulate_day(b)
    assert heads[1] == (56.0, 57.0, 58.0) and flows["L"] == pytest.approx(2.0) and hours == [1.0]


def test_energy_section_is_read_by_epanet(tmp_path):
    toolkit = pytest.importorskip("wntr.epanet.toolkit")
    b = net({"A": (1, 0), "B": (10, 0)}, {"R": 60}, [("L", "PIPE", "R", "A"), ("PU", "PUMP", "A", "B")])
    for l in b.KL:
        l.setdefault("mat", None)
    for n in b.nodes:
        n.update(ground=n["elev"], src=[("T", "R", "")])
    opt.size_devices(b, {n: (60.0,) * 3 for n in b.K}, {}, DEV)
    b.city = SimpleNamespace(output=dict(title_lines=["t"]), crs_label="", patterns=dict(residential=[1.0] * 24,
                                                                                        nonresidential=[1.0] * 24))
    write_inp(b, tmp_path / "n.inp", energy=ENERGY)
    text = (tmp_path / "n.inp").read_text()
    assert "Pump\tPU\tEfficiency\tE_PU" in text and "Global Pattern\tTARIFF" in text
    try:
        en = toolkit.ENepanet()
    except Exception as e:  # noqa: BLE001 - no EPANET library for this platform
        pytest.skip(str(e))
    en.ENopen(str(tmp_path / "n.inp"), str(tmp_path / "n.rpt"), str(tmp_path / "n.bin"))  # raises on input errors
    en.ENclose()


TANKS = dict(fixed_sources=["TREATMENT_PLANT"], depth=5.0, storage_days=1.0, min_volume=200.0, fill_factor=1.5,
             min_fill=1.0, fill_margin=5.0, bulk_below=10.0, levels=[0.6, 0.75, 0.9])


def tank_net():
    b = net({"A": (10, 0), "B": (10, 0)}, {"RES_1": 60, "RES_2": 50, "WTP": 40},
            [("L_RES_1", "PIPE", "RES_1", "A", dict(cv=True)), ("L_RES_2", "PIPE", "RES_2", "A", dict(cv=True)),
             ("L_WTP", "PIPE", "WTP", "B", dict(cv=True)), ("P", "PIPE", "A", "B")])
    for n in b.nodes:
        n.update(ground=n["elev"], src=[("TREATMENT_PLANT" if n["id"] == "WTP" else "RESERVOIR", n["id"], "")])
    b.city = SimpleNamespace(output=dict(title_lines=["t"]), crs_label="", patterns=dict(residential=[1.0] * 24,
                                                                                        nonresidential=[1.0] * 24))
    r = opt.add_tanks(b, {"L_RES_1": 20.0, "L_RES_2": 0.0, "L_WTP": 0.0, "P": 10.0}, TANKS,
                      {"2": dict(area_m2=300.0, depth_m=8.0, subtype="Ground")})
    return b, r


def test_tanks_are_sized_from_their_outflow_or_footprint():
    b, r = tank_net()
    assert list(r) == ["RES_1", "RES_2"]  # the treatment plant stays a fixed head
    assert (r["RES_1"]["volume_m3"], r["RES_1"]["depth_m"], r["RES_1"]["fill_flow_Lps"]) == (1728, 5.0, 30.0)
    assert (r["RES_2"]["volume_m3"], r["RES_2"]["depth_m"], r["RES_2"]["fill_flow_Lps"]) == (2400, 8.0, 1.0)
    # floors 55 and 42; bulk supply 10 m below the lowest; lift to the start level + 5 m
    assert [(n["id"], n["elev"]) for n in b.nodes[-2:]] == [("BULK_RES_1", 32.0), ("BULK_RES_2", 32.0)]
    assert r["RES_1"]["fill_head_m"] == pytest.approx(31.75, abs=0.06)
    assert [(l["n1"], l["n2"]) for l in b.KL if l["kind"] == "PUMP"] == [(5, 0), (6, 1)]


def test_tanks_fill_and_empty_in_epanet(tmp_path):
    wntr = pytest.importorskip("wntr")
    b, _ = tank_net()
    write_inp(b, tmp_path / "n.inp", energy=ENERGY)
    assert Net.from_inp(tmp_path / "n.inp").head["RES_1"] == pytest.approx(58.75)
    wn = wntr.network.WaterNetworkModel(str(tmp_path / "n.inp"))
    assert (wn.tank_name_list, wn.reservoir_name_list) == (["RES_1", "RES_2"],
                                                              ["WTP", "BULK_RES_1", "BULK_RES_2"])
    wn.options.time.duration = 72 * 3600
    try:
        r = wntr.sim.EpanetSimulator(wn).run_sim(file_prefix=str(tmp_path / "e"))
    except Exception as e:  # noqa: BLE001 - no EPANET library for this platform
        pytest.skip(str(e))
    level = r.node["pressure"]["RES_1"] / 5.0
    assert 0.55 < level.min() < 0.7 and 0.8 < level.max() < 0.91  # it cycles between the two switching levels


def test_low_demand_moves_to_the_nearest_junctions_with_room():
    b = net({"A": (1, 0), "B": (1, 0), "C": (0.5, 0.1), "D": (0.5, 0)}, {"R": 50}, [("L", "PIPE", "R", "A")])
    b.KL += [dict(b.KL[0], id=f"P{k}", n1=k, n2=k + 1) for k in (1, 2, 3)]
    head = {0: 50.0, 1: 40.0, 2: 40.0, 3: 12.0, 4: 12.0}  # ground 10 m: C and D have 2 m
    calls = []

    def simulate(b):  # once the demand has moved there is nothing left at C and D
        calls.append(1)
        return {n: (h,) * 3 for n, h in head.items()}, {}, []
    r = opt.move_low_demand(b, dict(min_pressure=15.0, margin=3.0, max_added=0.6, rounds=6), simulate)
    assert r["moves"] == {"C": "B", "D": "A"}  # C fills B, so D goes on to A
    assert [round(n["demand"], 3) for n in b.nodes] == [0, 1.5, 1.6, 0, 0] and len(calls) == 2
    assert b.nodes[2]["dem"] == dict(RES=1.5, NR=0.0, LOSS=0.1)


def test_idle_zones_go_unless_they_feed_another():
    b = net({"A": (1, 0), "B": (0, 0), "C": (1, 0), "D": (0, 0), "E": (0, 0)}, {"R": 50},
            [("L", "PIPE", "R", "A"), ("V1", "PRV", "A", "B"), ("V2", "PRV", "B", "C"), ("V3", "PRV", "C", "D"),
             ("V4", "PRV", "D", "E"), ("ZB", "PIPE", "E", "A", dict(closed=True))])
    assert [z["nodes"] for z in opt.drop_idle_zones(b)] == [["D"], ["E"]]
    assert link_ids(b) == ["L", "V1", "V2"] and node_ids(b) == ["R", "A", "B", "C"]


def test_small_dead_ends_fold_with_their_demand_and_through_routes_stay():
    small = dict(diam=40.0)
    b = net({"A": (1, 0), "B": (0, 0.1), "C": (2, 0), "D": (1, 0), "E": (1, 0), "F": (1, 0), "G": (1, 0)}, {"R": 50},
            [("L", "PIPE", "R", "A"), ("S1", "PIPE", "A", "B", small), ("S2", "PIPE", "C", "B", small),
             ("BIG", "PIPE", "A", "D"), ("T1", "PIPE", "A", "E", small), ("T2", "PIPE", "E", "D", small),
             ("S3", "PIPE", "D", "F", small), ("SHUT", "PIPE", "F", "G", dict(closed=True))])
    r = opt.fold_small_dead_ends(b, 40)
    assert (r["pipes"], r["km"], r["moves"]) == (2, 0.1, {"C": "A", "B": "A"})  # C onto B, then both onto A
    assert link_ids(b) == ["L", "BIG", "T1", "T2", "S3", "SHUT"]  # T1-T2 is a loop; F still has the closed pipe
    a = b.nodes[b.K[1]]
    assert a["demand"] == pytest.approx(3.1) and a["dem"]["RES"] == 3 and a["dem"]["LOSS"] == pytest.approx(0.1)


def test_leakage_moves_to_the_nearest_customer_within_its_zone():
    b = net({"A": (1, 0.1), "B": (0, 0.2), "C": (0, 0.3), "D": (1, 0), "E": (0, 0.4), "F": (0, 0.5)}, {"R": 50},
            [("L", "PIPE", "R", "A"), ("P1", "PIPE", "A", "B"), ("P2", "PIPE", "B", "C"),
             ("P3", "PIPE", "C", "D", dict(length=20.0)), ("V", "PRV", "D", "E"), ("P4", "PIPE", "E", "F")])
    before = sum(n["demand"] for n in b.nodes)
    r = opt.move_leakage(b)
    demand = {n["id"]: round(n["demand"], 3) for n in b.nodes}
    assert demand == dict(R=0, A=1.3, B=0, C=0, D=1.3, E=0.4, F=0.5)  # E and F: behind a PRV, without customers
    assert (r["junctions"], r["Lps"], r["left"], r["distance_m"]["max"]) == (2, 0.5, 2, 50)
    assert sum(n["demand"] for n in b.nodes) == pytest.approx(before)


def test_demandless_junctions_go_and_heads_stay():
    b = net({"A": (1, 0), "B": (0, 0), "C": (0, 0), "D": (2, 0), "E": (0, 0), "F": (0, 0), "G": (1, 0), "H": (0, 0),
             "X": (0, 0), "Y": (0, 0)}, {"R": 50},
            [("L", "PIPE", "R", "A"), ("P1", "PIPE", "A", "B", dict(length=300.0)),
             ("P2", "PIPE", "C", "B", dict(diam=150.0)), ("P3", "PIPE", "C", "D"),  # A-B-C-D becomes one pipe
             ("S1", "PIPE", "D", "E"), ("S2", "PIPE", "E", "F"),  # dead ends without demand
             ("V", "PRV", "D", "H"), ("P4", "PIPE", "H", "G"),  # H is at a PRV
             ("O1", "PIPE", "G", "X"), ("O2", "PIPE", "X", "Y"), ("O3", "PIPE", "Y", "X")])  # a loop on a stub
    before = sum(opt._resistance(l) for l in b.KL if l["id"] in ("P1", "P2", "P3"))
    r = opt.simplify_demandless(b)
    assert (r["merged"], r["dead_ends"]) == (3, 3)  # E merges into its stub first
    assert link_ids(b) == ["L", "P1", "V", "P4"] and node_ids(b) == ["R", "A", "D", "G", "H"]
    p = next(l for l in b.KL if l["id"] == "P1")
    assert {p["n1"], p["n2"]} == {n for n in b.K if b.nodes[n]["id"] in "AD"}
    assert opt._resistance(p) == pytest.approx(before, rel=1e-5) and p["length"] == 400
    assert p["coords"][0] == b.nodes[p["n1"]]["xy"] and p["coords"][-1] == b.nodes[p["n2"]]["xy"]


def test_pipes_of_very_different_diameter_do_not_merge():
    b = net({"A": (1, 0), "B": (0, 0), "C": (1, 0)}, {"R": 50},
            [("L", "PIPE", "R", "A"), ("P1", "PIPE", "A", "B", dict(diam=600.0)), ("P2", "PIPE", "B", "C", dict(diam=50.0))])
    assert opt.simplify_demandless(b)["merged"] == 0 and link_ids(b) == ["L", "P1", "P2"]


def test_idle_sources_go_unless_they_feed_another_area():
    b = net({"A": (1, 0), "B": (0, 0), "C": (0, 0), "D": (1, 0)}, {"R": 50, "S": 60, "T": 70},
            [("L1", "PIPE", "R", "A"), ("L2", "PIPE", "S", "B", dict(cv=True)), ("L3", "PIPE", "T", "C", dict(cv=True)),
             ("V", "PRV", "C", "D"), ("Z", "PIPE", "A", "B", dict(closed=True))])
    assert opt.drop_idle_sources(b) == [(1, ["S"])]
    assert link_ids(b) == ["L1", "L3", "V"] and "S" not in node_ids(b) and len(b.sources) == 2
