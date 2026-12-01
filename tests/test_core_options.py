"""Optional Builder features used by Gold Coast: gap bridging, zone-aware valves, source head overrides."""
from pathlib import Path

from wntrace.build import Builder
from wntrace.city import City
from wntrace.schema import CityInput

ROOT = Path(__file__).parent / "data"
X0, Y0 = 400000.0, 7800000.0


def _pipe(i, a, b, zone):
    return dict(id=f"P{i}", coords=[a, b], diam=150.0, dflag=None, mat="PVC", year=2000, asset=None, gid=None,
                zone=zone)


def _build(inp, **opts):
    city = City("toy", ROOT)
    city.build = dict(city.build, **opts)
    return Builder(city, inp, lambda xy: 10.0).run()


def test_gap_bridge_and_head_override():
    # two pipes with a 1.5 m gap between facing ends, reservoir at the west end with a 70 m head override
    pipes = [_pipe(1, (X0, Y0), (X0 + 100, Y0), "A"), _pipe(2, (X0 + 101.5, Y0), (X0 + 200, Y0), "A")]
    inp = CityInput(pipes=pipes, sources=[((X0 - 5, Y0), "RES", ("RESERVOIR", "R", "T"), 70.0)],
                    customers=[dict(xy=(X0 + 150, Y0 + 2), cls="RES")])
    b = _build(inp, gap_bridge_tol=2.0)
    assert b.report["gap_bridges"] == 1
    assert b.model_summary()["pipes"] == 4  # 2 pipes + bridge + reservoir link
    res = [b.nodes[n] for n in b.K if b.nodes[n]["kind"] == "reservoir"]
    assert res[0]["elev"] == 70.0  # override replaces ground + reservoir_level


def test_zone_boundary_only_valve_skipped_inside_zone_and_minority_rule():
    # junction J at (100, 0): pipes from zone A (west, north) and zone B (east)
    J = (X0 + 100, Y0)
    pipes = [_pipe(1, (X0, Y0), J, "A"), _pipe(2, J, (X0 + 100, Y0 + 100), "A"), _pipe(3, J, (X0 + 200, Y0), "B"),
             _pipe(4, (X0, Y0), (X0, Y0 + 100), "A")]
    src = [((X0 - 5, Y0), "RES", ("RESERVOIR", "R", "T")), ((X0 + 205, Y0), "RES", ("RESERVOIR", "R2", "T"))]
    inside = (X0, Y0 + 50)  # mid-pipe on P4, zone A only
    inp = CityInput(pipes=pipes, sources=src,
                    closed_valves=[J, dict(xy=inside, zone_boundary_only=True)],
                    customers=[dict(xy=(X0 + 50, Y0 + 2), cls="RES")])
    b = _build(inp, valve_junction_rule="zone_minority")
    cv = b.report["closed_valves"]
    assert cv["closed minority-zone pipes at node (valve at zone boundary)"] == 1
    assert cv["skipped (zone-boundary-only valve inside one zone)"] == 1
    closed = {l["id"] for l in b.links if l["kind"] == "PIPE" and l.get("closed")}
    assert closed == {"P3"}  # the single zone-B pipe at the junction
