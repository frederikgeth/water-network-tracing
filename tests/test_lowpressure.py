"""Causes of low pressure and the ranking of bottlenecks, on hand-checked networks."""
import pytest

from wntrace.lowpressure import best_heads, bottlenecks, causes, diagnose, supply_tree
from wntrace.structure import Net


def pipe(i, a, b, length=1000.0, diam=150.0, cv=False, closed=False):
    return dict(id=i, kind="PIPE", n1=a, n2=b, length=length, diam=diam, cv=cv, closed=closed)


def pump(i, a, b, shutoff):
    return dict(id=i, kind="PUMP", n1=a, n2=b, shutoff=shutoff, closed=False)


def prv(i, a, b, setting):
    return dict(id=i, kind="PRV", n1=a, n2=b, setting=setting, closed=False)


def net(elev, head, links):
    return Net({n: 0.0 for n in elev}, head, links, elev)


def test_best_heads_follow_devices_and_do_not_grow_in_pump_loops():
    n = net({"A": 0, "B": 10, "C": 0, "D": 0, "X": 0}, {"R": 50},
            [pipe("L", "R", "A", cv=True), pump("P1", "A", "C", 20), pipe("BACK", "C", "A"),
             prv("V", "A", "B", 25), pipe("SHUT", "A", "D", closed=True), pipe("CV", "X", "A", cv=True)])
    assert best_heads(n) == {"R": 50, "A": 70, "C": 70, "B": 35}  # the pump lifts once; D and X are out of reach
    assert best_heads(n, prv_settings=False)["B"] == 70


def test_causes():
    n = net({"HIGH": 60, "SET": 0, "FAR": 0, "CUT": 0}, {"R": 50},
            [pipe("1", "R", "HIGH"), prv("V", "R", "SET", 10), pipe("2", "R", "FAR")])
    assert causes(n, 22, ["HIGH", "SET", "FAR", "CUT"]) == dict(
        HIGH="source_too_low", SET="prv_setting", FAR="head_loss", CUT="source_too_low")


def test_supply_tree_takes_the_main_inflow_and_enters_pump_loops_from_outside():
    n = net({"A": 0, "B": 0, "C": 0, "D": 0}, {"R": 50},
            [pipe("1", "R", "A"), pipe("2", "B", "R"), pipe("3", "A", "B"), pump("P", "B", "C", 5), pipe("4", "C", "B"),
             pipe("5", "C", "D")])
    up = supply_tree(n, {"1": 9.0, "2": -2.0, "3": 3.0, "P": 8.0, "4": 7.0, "5": 1.0})
    assert {k: (a, l["id"]) for k, (a, l) in up.items()} == {
        "A": ("R", "1"), "B": ("A", "3"), "C": ("B", "P"), "D": ("C", "5")}
    n = net({"B": 0, "C": 0}, {}, [pump("P", "B", "C", 5), pipe("4", "C", "B")])
    assert len(supply_tree(n, {"P": 8.0, "4": 8.0})) == 1  # nothing from outside: the loop is only cut


def test_bottlenecks_join_consecutive_pipes_and_rank_by_loss_and_demand():
    links = [pipe("OK", "R", "A", 1000, 300), pipe("N1", "A", "B", 200), pipe("N2", "C", "B", 300),
             pipe("OK2", "C", "D"), pipe("SIDE", "A", "E", 100, 100)]
    n = net(dict.fromkeys("ABCDE", 0), {"R": 60}, links)
    flow = {"OK": 50.0, "N1": 40.0, "N2": -40.0, "OK2": 5.0, "SIDE": 5.0}
    head = {"R": 60, "A": 58, "B": 38, "C": 8, "D": 6, "E": 50}
    r = bottlenecks(n, flow, head, {"D": 4.0, "C": 1.0, "E": 0.5})
    assert [b["pipes"] for b in r] == [["N2", "N1"], ["SIDE"]]
    assert r[0]["head_loss_m"] == 50 and r[0]["length_m"] == 500 and r[0]["low_demand_behind_Lps"] == 5
    assert r[0]["score"] == pytest.approx((50 - 5 * 0.5) * 5, abs=0.1)
    assert bottlenecks(n, flow, head, {}) == []


def test_diagnose_shares_add_up():
    n = net({"A": 0, "H": 55}, {"R": 60}, [pipe("1", "R", "A", 100, 100), pipe("2", "R", "H", 100, 300)])
    d, cause = diagnose(n, {"A": 3.0, "H": 1.0}, {"A": -5.0, "H": 4.9}, {"1": 40.0, "2": 1.0},
                        {"R": 60, "A": -5, "H": 59.9}, [0.0, 22.0])
    assert d["share_of_customer_demand_below"] == {
        "0m": dict(source_too_low=0, prv_setting=0, head_loss=0.75),
        "22m": dict(source_too_low=0.25, prv_setting=0, head_loss=0.75)}
    assert cause[0.0] == {"A": "head_loss"}
    assert d["zones"][0]["sources"] == ["R"] and d["zones"][0]["lowest_pressure_m"] == -5
    assert [b["pipes"] for b in d["bottlenecks"]] == [["1"]]
