"""Solver-free structural checks, and the build steps that keep every demand feedable."""
from types import SimpleNamespace

import pytest

from wntrace.pipeline import flip_devices_into_dead_pockets, require_feedable
from wntrace.structure import Net, shutoff_head, structural_checks

INP = """[JUNCTIONS]
A 10 0
B 10 0
C 10 0
D 10 0
E 10 0
F 10 0
G 10 0
H 10 0
[RESERVOIRS]
R1 50 ;ground 45
R2 120
[PIPES]
L1 R1 A 1 300 130 0 CV ;link
P1 A B 100 150 130 0 Open
P2 A B 0.5 150 130 0 Open
P3 B C 100 150 130 0 Closed
P4 F G 100 150 130 0 Open
P5 G H 100 150 130 0 Open
L2 R2 E 1 300 130 0 CV
[PUMPS]
PU_OUT C A HEAD C1
PU_LOW B E HEAD C1
PU_BYP A B HEAD C1
[VALVES]
PRV_D E D 150 PRV 40 0
PRV_F E F 150 PRV 40 0
[STATUS]
[CURVES]
C1 20 30
[DEMANDS]
B 1.5 DIURNAL ;RES
C 0.001 FLAT ;LOSS
D 0.5 DIURNAL ;RES
D 0.25 FLAT ;LOSS
[END]
"""


def _checks(tmp_path, text):
    path = tmp_path / "net.inp"
    path.write_text(text)
    return structural_checks(Net.from_inp(path))


def test_structural_checks_find_each_defect(tmp_path):
    t = _checks(tmp_path, INP)
    assert t["unfeedable_demand_Lps"] == 0.001
    assert t["unfeedable_pockets"] == [dict(nodes=["C"], demand_Lps=0.001, outbound_devices=["PU_OUT"], junctions=1)]
    assert t["zones"] == 5  # R1-A-B, C, R2-E, D, F-G-H
    floating = {tuple(z["nodes"]): z for z in t["floating_zones"]}
    assert set(floating) == {("C",), ("D",), ("F", "G", "H")}
    assert floating[("D",)]["fed_by"] == ["PRV_D"] and floating[("D",)]["demand_Lps"] == 0.75
    assert floating[("C",)]["fed_by"] == []
    assert t["zones_without_reservoir_stubs"] == 2
    assert t["zones_without_reservoir_or_demand_above_stub"] == 1  # F-G-H
    assert t["bypassed_pumps"] == ["PU_BYP"] and t["bypassed_valves"] == []
    assert t["open_pumps"] == 3 and t["pumps_lift_assessed"] == 1  # PU_OUT's zone has no reservoir, PU_BYP is bypassed
    assert t["pumps_below_static_lift"] == [dict(pump="PU_LOW", static_lift_m=70.0, shutoff_m=40.0)]
    assert t["pipes_under_1m"] == 1 and t["parallel_pipe_pairs"] == 1


def test_closed_links_and_check_valves_do_not_feed(tmp_path):
    # closing the PRV through [STATUS] cuts D off
    t = _checks(tmp_path, INP.replace("[STATUS]", "[STATUS]\nPRV_D Closed"))
    assert ["D"] in [p["nodes"] for p in t["unfeedable_pockets"]]
    # a check valve feeds forwards only
    t = _checks(tmp_path, INP.replace("P3 B C 100 150 130 0 Closed", "P3 C B 100 150 130 0 CV"))
    assert ["C"] in [p["nodes"] for p in t["unfeedable_pockets"]]
    t = _checks(tmp_path, INP.replace("P3 B C 100 150 130 0 Closed", "P3 B C 100 150 130 0 CV"))
    assert t["unfeedable_pockets"] == []


def test_shutoff_head():
    assert shutoff_head([(20, 30)]) == pytest.approx(40)
    assert shutoff_head([(0, 50), (20, 40), (40, 10)]) == 50
    assert shutoff_head([]) is None


def _builder():
    """Source 0 - 1. Pocket 2-3 (leakage only) and pocket 4 (a customer) have only outbound devices."""
    def node(i, res=0.0, loss=0.0, kind="junction"):
        return dict(id=f"N{i}", kind=kind, elev=50.0, dem=dict(RES=res, NR=0.0, LOSS=loss), demand=res + loss)
    nodes = [node(0, kind="reservoir"), node(1, 1.0), node(2, loss=0.001), node(3, loss=0.001), node(4, 0.1)]
    KL = [dict(id="L0", kind="PIPE", n1=0, n2=1, cv=True, length=1.0),
          dict(id="P1", kind="PIPE", n1=2, n2=3, closed=False, length=9.0),
          dict(id="P2", kind="PIPE", n1=1, n2=3, closed=True, length=9.0),
          dict(id="PRV_A", kind="PRV", n1=2, n2=1, coords=[(2, 0), (1, 0)]),
          dict(id="PU_B", kind="PUMP", n1=4, n2=1, curve=[20.0, 30.0], coords=[(4, 0), (1, 0)])]
    return SimpleNamespace(nodes=nodes, K=list(range(5)), KL=KL, sources=[0])


def test_build_guard_passes_once_devices_feed_their_pockets():
    b = _builder()
    with pytest.raises(ValueError, match="PRV_A.*PU_B"):
        require_feedable(b)
    assert flip_devices_into_dead_pockets(b) == ["PRV_A", "PU_B"]
    require_feedable(b)


def test_guard_reports_pocket_without_any_device():
    b = _builder()
    b.KL = [l for l in b.KL if l["id"] != "PRV_A"]
    with pytest.raises(ValueError, match="N2, N3"):
        require_feedable(b)


def test_tank_is_a_source_at_its_initial_level(tmp_path):
    text = INP.replace("R2 120\n", "").replace("[PIPES]", "[TANKS]\nR2 117 3 0 6 20 0\n[PIPES]")
    assert _checks(tmp_path, text) == _checks(tmp_path, INP)


def test_kept_fragments_do_not_stop_the_build():
    b = _builder()
    b.KL = [l for l in b.KL if l["id"] != "PRV_A"]  # 2-3 becomes a fragment, 4 still has an outbound pump
    with pytest.raises(ValueError, match="PU_B") as e:
        require_feedable(b, keep_fragments=True)
    assert "N2" not in str(e.value)
    flip_devices_into_dead_pockets(b)
    assert [p["nodes"] for p in require_feedable(b, keep_fragments=True)] == [["N2", "N3"]]
    with pytest.raises(ValueError, match="N2, N3") as e:  # no device to reverse, so no such advice
        require_feedable(b)
    assert "flip_devices" not in str(e.value)
