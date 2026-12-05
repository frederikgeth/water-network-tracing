"""Unit tests of the EPANET writer."""
from types import SimpleNamespace

import pytest

from wntrace.write import pipe_status, write_inp


def test_pipe_status():
    assert pipe_status({"closed": False}) == "Open"
    assert pipe_status({"closed": False, "cv": True}) == "CV"
    assert pipe_status({"closed": True}) == "Closed"
    # an inactive source: closed outflow-only link must stay closed, not become an open CV pipe
    assert pipe_status({"closed": True, "cv": True}) == "Closed"


def _stub_builder():
    """Two reservoirs feeding one junction; the second source is inactive (closed link with outflow CV)."""
    flat = [1.0] * 24
    node = lambda i, kind, elev, xy: {"id": i, "kind": kind, "elev": elev, "xy": xy, "ground": elev,  # noqa: E731
                                      "src": [("TEST", 0)], "dem": {"RES": 1.0, "NR": 0.0, "LOSS": 0.0}}
    nodes = {0: node("R_ON", "reservoir", 50.0, (0.0, 0.0)), 1: node("R_OFF", "reservoir", 80.0, (200.0, 0.0)),
             2: node("J1", "junction", 0.0, (100.0, 0.0))}
    nodes[1]["inactive"] = True
    pipe = lambda i, n1, n2, **kw: {"id": i, "kind": "PIPE", "n1": n1, "n2": n2, "length": 100.0,  # noqa: E731
                                    "diam": 300, "C": 130.0, "mat": "ASSUMED", "coords": [(0, 0), (1, 1)],
                                    "closed": False, **kw}
    KL = [pipe("L_ON", 0, 2, cv=True), pipe("L_OFF", 1, 2, cv=True, closed=True)]
    city = SimpleNamespace(output={"title_lines": ["test"]}, crs_label="test",
                           patterns={"residential": flat, "nonresidential": flat})
    return SimpleNamespace(nodes=nodes, K=[0, 1, 2], KL=KL, city=city)


def test_closed_source_link_written_closed(tmp_path):
    path = tmp_path / "t.inp"
    write_inp(_stub_builder(), path)
    rows = {r.split("\t")[0]: r.split("\t") for r in path.read_text().splitlines()}
    assert rows["L_ON"][7] == "CV"
    assert rows["L_OFF"][7] == "Closed"


def test_closed_source_carries_no_flow(tmp_path):
    wntr = pytest.importorskip("wntr")
    path = tmp_path / "t.inp"
    write_inp(_stub_builder(), path)
    wn = wntr.network.WaterNetworkModel(str(path))
    wn.options.time.duration = 0
    res = wntr.sim.EpanetSimulator(wn).run_sim(str(tmp_path / "t"))
    q = res.link["flowrate"].iloc[0]
    assert abs(q["L_OFF"]) < 1e-9
    assert q["L_ON"] > 0
    assert res.node["head"].iloc[0]["J1"] < 50.0  # supplied by the 50 m source, not the inactive 80 m one
