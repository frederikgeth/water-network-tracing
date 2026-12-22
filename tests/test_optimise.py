"""Optimisation variant: each step on a small hand-made network."""
from types import SimpleNamespace

from wntrace import optimise as opt
from wntrace.structure import Net, structural_checks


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
