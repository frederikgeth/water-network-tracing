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


def test_band_zones_booster_hill_and_bypass_closed():
    # reservoir (head 60) on flat ground (10 m); a booster at x=500 serves a hill (40 m) the reservoir can only
    # give 20 m; a parallel bypass main around the booster must become a closed zone boundary
    xs = list(range(0, 1001, 100))
    pipes = [_pipe(i, (X0 + a, Y0), (X0 + b, Y0), None) for i, (a, b) in enumerate(zip(xs, xs[1:]))]
    byp = [(X0 + 400, Y0), (X0 + 400, Y0 + 50), (X0 + 600, Y0 + 50), (X0 + 600, Y0)]
    pipes += [_pipe(100 + i, a, b, None) for i, (a, b) in enumerate(zip(byp, byp[1:]))]
    inp = CityInput(pipes=pipes, sources=[((X0 - 5, Y0), "RES", ("RESERVOIR", "R", "T"), 60.0)],
                    pumps=[((X0 + 500, Y0), ("PUMP_STATION", "B1"))],
                    customers=[dict(xy=(X0 + x, Y0 + 2), cls="RES") for x in (150, 350, 750, 950)])
    city = City("toy", ROOT)
    city.build = dict(city.build, infer_band_zones=True, band_pmin=25.0, band_pmax=80.0, pump_zone_peak_factor=3.0,
                      infer_zone_boundaries=False, pump_orient_dist=150.0)
    b = Builder(city, inp, lambda xy: 10.0 if xy[0] < X0 + 500 else 40.0).run()
    zones = {z["supply"]: z for z in b.report["band_zones"]["zones"]}
    assert set(zones) == {"RES_R", "PU_B1"}
    hill = [n for n in b.K if b.nodes[n]["kind"] == "junction" and b.nodes[n]["xy"][0] > X0 + 600]
    assert hill and all(b.nodes[n]["band_zone"] == "PU_B1" for n in hill)
    assert any(l.get("band_zone_boundary") for l in b.links)  # the bypass is cut
    assert b.report["pumps_sized_by_zone"]["PU_B1"]["design_point"][0] >= 20.0


def test_band_boundary_moves_onto_valve():
    # same hill as above; the natural boundary is the bypass pipe between (400,50) and (600,50), but the only valve
    # on the bypass sits on the pipe (600,50)-(600,0): anchoring moves the boundary there
    xs = list(range(0, 1001, 100))
    pipes = [_pipe(i, (X0 + a, Y0), (X0 + b, Y0), None) for i, (a, b) in enumerate(zip(xs, xs[1:]))]
    byp = [(X0 + 400, Y0), (X0 + 400, Y0 + 50), (X0 + 600, Y0 + 50), (X0 + 600, Y0)]
    pipes += [_pipe(100 + i, a, b, None) for i, (a, b) in enumerate(zip(byp, byp[1:]))]
    inp = CityInput(pipes=pipes, sources=[((X0 - 5, Y0), "RES", ("RESERVOIR", "R", "T"), 60.0)],
                    pumps=[((X0 + 500, Y0), ("PUMP_STATION", "B1"))],
                    customers=[dict(xy=(X0 + x, Y0 + 2), cls="RES") for x in (150, 350, 750, 950)],
                    valves=[(X0 + 600, Y0 + 25)])
    city = City("toy", ROOT)
    city.build = dict(city.build, infer_band_zones=True, band_pmin=25.0, band_pmax=80.0, infer_zone_boundaries=False,
                      pump_orient_dist=150.0, band_anchor_valves=True, band_anchor_slack=5.0)
    b = Builder(city, inp, lambda xy: 10.0 if xy[0] < X0 + 500 else 40.0).run()
    closed = {l["id"] for l in b.links if l.get("band_zone_boundary") and l.get("closed")}
    assert closed == {"P102"}
    va = b.report["band_zones"]["valve_anchoring"]
    assert va["nodes_moved"] == 1 and va["after"]["on_valve"] == 1


def test_band_device_settings_booster_head_from_zone():
    # hill at 40 m served by the booster, inlet zone head 60: target HGL = 40 + 27 = 67, head = 67 - 60 + 5 = 12
    xs = list(range(0, 1001, 100))
    pipes = [_pipe(i, (X0 + a, Y0), (X0 + b, Y0), None) for i, (a, b) in enumerate(zip(xs, xs[1:]))]
    inp = CityInput(pipes=pipes, sources=[((X0 - 5, Y0), "RES", ("RESERVOIR", "R", "T"), 60.0)],
                    pumps=[((X0 + 500, Y0), ("PUMP_STATION", "B1"))],
                    customers=[dict(xy=(X0 + x, Y0 + 2), cls="RES") for x in (150, 350, 750, 950)])
    city = City("toy", ROOT)
    city.build = dict(city.build, infer_band_zones=True, band_pmin=25.0, band_pmax=80.0, infer_zone_boundaries=False,
                      pump_orient_dist=150.0, pump_zone_peak_factor=3.0, band_device_settings=True,
                      band_setting_pmin=27.0, pump_headloss_margin=5.0, pump_min_head=10.0)
    b = Builder(city, inp, lambda xy: 10.0 if xy[0] < X0 + 500 else 40.0).run()
    s = b.report["band_device_settings"]["PU_B1"]
    assert s["target_hgl"] == 67.0 and s["design_point"][1] == 12.0


def test_stub_prv_replaced_by_pipe():
    from types import SimpleNamespace

    from wntrace.pipeline import replace_stub_prvs
    # source 0 - 1 - 2 = PRV_A => 3 (dead stub, 1 node); 2 = PRV_B => 4 - 5 - 6 (zone, 3 nodes, no source)
    nodes = [dict(kind="reservoir")] + [dict(kind="junction") for _ in range(6)]
    pipe = lambda i, a, b: dict(id=f"P{i}", kind="PIPE", n1=a, n2=b, closed=False)  # noqa: E731
    prv = lambda i, a, b: dict(id=i, kind="PRV", n1=a, n2=b, diam=150.0, setting=40.0, coords=[])  # noqa: E731
    KL = [pipe(1, 0, 1), pipe(2, 1, 2), prv("PRV_A", 2, 3), prv("PRV_B", 2, 4), pipe(3, 4, 5), pipe(4, 5, 6)]
    b = SimpleNamespace(nodes=nodes, KL=KL, sources=[0])
    assert replace_stub_prvs(b, 2) == ["PRV_A"]  # PRV_B's zone has 3 nodes
    assert KL[2]["kind"] == "PIPE" and KL[2]["length"] == 1.0 and KL[3]["kind"] == "PRV"
    KL[2].update(kind="PRV")
    assert replace_stub_prvs(b, 3) == ["PRV_A", "PRV_B"]


def test_device_pointing_out_of_dead_pocket_is_flipped():
    from types import SimpleNamespace

    from wntrace.pipeline import flip_devices_into_dead_pockets
    # source 0 - 1; PRV_A points 2 -> 1 (out of pocket 2-3, which nothing else feeds); PRV_B 1 -> 4 is fine
    nodes = [dict(kind="reservoir")] + [dict(kind="junction") for _ in range(4)]
    KL = [dict(id="P1", kind="PIPE", n1=0, n2=1, closed=False, cv=True),
          dict(id="PRV_A", kind="PRV", n1=2, n2=1, coords=[(2, 0), (1, 0)]),
          dict(id="P2", kind="PIPE", n1=2, n2=3, closed=False),
          dict(id="PRV_B", kind="PRV", n1=1, n2=4, coords=[(1, 0), (4, 0)])]
    b = SimpleNamespace(nodes=nodes, KL=KL, sources=[0])
    assert flip_devices_into_dead_pockets(b) == ["PRV_A"]
    assert (KL[1]["n1"], KL[1]["n2"]) == (1, 2) and KL[1]["coords"][0] == (1, 0)
    assert flip_devices_into_dead_pockets(b) == []


def test_band_supply_hints_assign_nodes_to_hinted_reservoir():
    # a straight main between two reservoirs (A west, B east, both head 60 on flat 10 m ground): without hints each
    # takes its nearer half; hinting the western 70% to B moves the boundary west of the middle
    xs = list(range(0, 1001, 100))
    pipes = [_pipe(i, (X0 + a, Y0), (X0 + b, Y0), None) for i, (a, b) in enumerate(zip(xs, xs[1:]))]
    for i, p in enumerate(pipes):
        if 1 <= i < 7:
            p["supply_hint"] = ["B"]
    inp = CityInput(pipes=pipes, sources=[((X0 - 5, Y0), "RES", ("RESERVOIR", "A", "T"), 60.0),
                                          ((X0 + 1005, Y0), "RES", ("RESERVOIR", "B", "T"), 60.0)],
                    customers=[dict(xy=(X0 + x, Y0 + 2), cls="RES") for x in (150, 450, 850)])
    city = City("toy", ROOT)

    def zone_at(b, x):
        n = next(n for n in b.K if b.nodes[n]["kind"] == "junction" and abs(b.nodes[n]["xy"][0] - (X0 + x)) < 1)
        return b.nodes[n]["band_zone"]
    base = dict(city.build, infer_band_zones=True, band_pmin=25.0, band_pmax=80.0, infer_zone_boundaries=False)
    city.build = dict(base)
    b = Builder(city, inp, lambda xy: 10.0).run()
    assert zone_at(b, 300) == "RES_A" and zone_at(b, 700) == "RES_B"
    city.build = dict(base, band_supply_hints=True)
    b = Builder(city, inp, lambda xy: 10.0).run()
    assert zone_at(b, 300) == "RES_B" and zone_at(b, 700) == "RES_B" and zone_at(b, 0) == "RES_A"
    assert b.report["band_zones"]["hinted_nodes"] > 0


def _in_zone(valves, km=1.0, extra=()):
    """Main along y = 0 from source R (west) to source R2 (east), with a customer mid-way. -> (closed pipe ids, report)."""
    xs = [0, 100, 600, 1100, 3000]
    pipes = [_pipe(i + 1, (X0 + a, Y0), (X0 + b, Y0), "A") for i, (a, b) in enumerate(zip(xs, xs[1:]))]
    src = [((X0 - 5, Y0), "RES", ("RESERVOIR", "R", "T")), ((X0 + 3005, Y0), "RES", ("RESERVOIR", "R2", "T"))]
    inp = CityInput(pipes=pipes + list(extra), sources=src, closed_valves=valves,
                    customers=[dict(xy=(X0 + 300, Y0 + 2), cls="RES")])
    b = _build(inp, stranded_source_km=km)
    return {l["id"] for l in b.links if l["kind"] == "PIPE" and l.get("closed")}, b.report.get("in_zone_valves")


def test_in_zone_valve_opens_only_if_it_strands_a_source_or_separates_nothing():
    near, mid = (X0 + 300, Y0), (X0 + 850, Y0)  # mid-pipe on P2 and P3
    # P2 closed leaves R with 100 m of main: stranded
    closed, rep = _in_zone([dict(xy=near, in_zone=True)])
    assert closed == set() and [o["why"] for o in rep["opened"]] == ["strands a source"]
    # P3 closed splits the main into two areas of 600 m and 1.9 km, each with a source: a boundary
    closed, rep = _in_zone([dict(xy=mid, in_zone=True)], km=0.5)
    assert closed == {"P3"} and rep["opened"] == []
    # the same valve with open pipe around it separates nothing
    way_round = _pipe(9, (X0 + 600, Y0), (X0 + 1100, Y0), "A")
    way_round["coords"] = [(X0 + 600, Y0), (X0 + 600, Y0 + 80), (X0 + 1100, Y0 + 80), (X0 + 1100, Y0)]
    closed, rep = _in_zone([dict(xy=mid, in_zone=True)], km=0.5, extra=[way_round])
    assert closed == set() and [o["why"] for o in rep["opened"]] == ["separates nothing"]


def test_other_closed_valves_never_open():
    closed, rep = _in_zone([(X0 + 300, Y0)])  # strands R too, but is not an in-zone valve
    assert closed == {"P2"} and rep is None


def _levels(sources, closed=(), ground=lambda xy: 10.0, **opts):
    """A 3 km main in zone AA_LLZ, 1 km pipes; -> (builder, {source id: head})."""
    pipes = [_pipe(i + 1, (X0 + 1000 * i, Y0), (X0 + 1000 * (i + 1), Y0), "AA_LLZ") for i in range(3)]
    inp = CityInput(pipes=pipes, sources=sources, closed_valves=list(closed),
                    customers=[dict(xy=(X0 + 500, Y0 + 2), cls="RES")])
    city = City("toy", ROOT)
    city.build = dict(city.build, zone_design_sources=True, zone_source_min_km=0.5, design_node_min_mm=225,
                      zone_head_rule="highest_trunk_raw", zone_label_pattern="[A-Z]+_[A-Z]+", design_min_pressure=22.0,
                      design_max_static=80.0, **opts)
    b = Builder(city, inp, ground).run()
    return b, {n["id"]: n["elev"] for n in b.nodes if n["kind"] == "reservoir"}


def test_cut_off_fragment_takes_the_level_of_the_zones_reservoir():
    res = [((X0 - 5, Y0), "RES", ("RESERVOIR", "R", "T"), 60.0)]
    cut = [(X0 + 1500, Y0)]  # mid-pipe on P2
    _, h = _levels(res, cut)
    assert h["ZS_AALLZ"] != 60.0
    b, h = _levels(res, cut, zone_levels_from_sources=True)
    assert h["RES_R"] == h["ZS_AALLZ"] == 60.0 and b.report["zone_levels"]["from_reservoirs"] == {"AA_LLZ": 60.0}


def test_merged_bulk_points_get_the_level_of_the_zone_they_feed():
    # ground 40 m at the far end sets the zone level; the bulk points are low
    def ground(xy):
        return 40.0 if xy[0] > X0 + 2500 else 10.0
    bulk = [((X0 - 5, Y0 + d), "RES", ("BULK", f"B{d}", "S"), "zone") for d in (0, 2)]
    _, before = _levels(bulk, ground=ground)
    b, after = _levels(bulk, ground=ground, zone_levels_from_sources=True)
    level = 40.0 + b.C["reservoir_level"]
    assert before["RES_B0"] < level and after["RES_B0"] == level
    assert b.report["reservoirs"]["RES_B0"]["head"] == level


def test_zone_head_floor_only_where_one_level_can_serve_the_zone():
    def zone_level(high):
        b, _ = _levels([((X0 - 5, Y0), "RES", ("BULK", "B", "S"), "zone")], zone_levels_from_sources=True,
                       zone_head_floor=True)
        for i, n in enumerate(sorted(b._zone_nodes()["AA_LLZ"])):
            b.nodes[n]["elev"] = high if i else 0.0
        b._zh = {"AA_LLZ": 20.0}
        return b.zone_head("AA_LLZ")
    assert zone_level(30.0) == 52.0   # p90 ground 30 + 22
    assert zone_level(100.0) == 20.0  # 122 m would put the low ground above 80 m


def _trunk(i, a, b, diam, zone="AA_LLZ"):
    return dict(_pipe(i, (X0 + a[0], Y0 + a[1]), (X0 + b[0], Y0 + b[1]), zone), diam=diam)


def test_trunk_valve_that_starves_an_area_opens():
    # source R - 1.5 km - small pipe P2 - 1.5 km (the area) - closed trunk valve on P4 - 1.5 km - source R2
    def opened(small, **opts):
        xs = [0, 1500, 1600, 3100, 3200, 4700]
        pipes = [_trunk(i + 1, (a, 0), (b, 0), small if i == 1 else 300) for i, (a, b) in enumerate(zip(xs, xs[1:]))]
        inp = CityInput(pipes=pipes, closed_valves=[dict(xy=(X0 + 3150, Y0), in_zone=True)],
                        sources=[((X0 - 5, Y0), "RES", ("RESERVOIR", "R", "T")),
                                 ((X0 + 4705, Y0), "RES", ("RESERVOIR", "R2", "T"))],
                        customers=[dict(xy=(X0 + x, Y0 + 2), cls="RES") for x in (300, 2500, 4000)])
        b = _build(inp, stranded_source_km=1.0, design_node_min_mm=225, **opts)
        return [(o["pipe"], o["why"]) for o in b.report["in_zone_valves"]["opened"]]
    assert opened(50) == []  # separates two supplied areas: a boundary, as far as the older rules can tell
    assert opened(50, starved_area_min_mm=100) == [("P4", "starves an area")]
    assert opened(150, starved_area_min_mm=100) == []  # supplied well enough


def test_opposing_prvs_between_areas_of_one_level_turn_the_same_way():
    from types import SimpleNamespace

    from wntrace.pipeline import align_opposing_prvs

    def run(level_b):
        # area A = nodes 0-2 (source 0), area B = nodes 3-4 (source 3); PRV_1 A -> B, PRV_2 B -> A
        nodes = [dict(elev=60.0), dict(elev=1), dict(elev=1), dict(elev=level_b), dict(elev=1)]
        KL = [dict(id=f"P{a}", kind="PIPE", n1=a, n2=b, coords=[(a, 0), (b, 0)]) for a, b in ((0, 1), (1, 2), (3, 4))]
        KL += [dict(id="PRV_1", kind="PRV", n1=1, n2=4, coords=[(1, 0), (4, 0)]),
               dict(id="PRV_2", kind="PRV", n1=4, n2=2, coords=[(4, 0), (2, 0)])]
        b = SimpleNamespace(nodes=nodes, KL=KL, sources=[0, 3])
        return align_opposing_prvs(b), KL[-1]
    flipped, prv = run(60.0)  # into the smaller area B
    assert flipped == ["PRV_2"] and (prv["n1"], prv["n2"]) == (2, 4) and prv["coords"][0] == (2, 0)
    assert run(50.0)[0] == []  # different levels: the direction has a meaning


def test_high_trunk_system_is_cut_off_the_low_zone():
    # low main (ground 10 m, source at 15 m) - a joint - 2.5 km of high trunk main (ground 100 m)
    def run(joint, **opts):
        pipes = [_trunk(1, (0, 0), (1000, 0), 300), _trunk(2, (1000, 0), (1000, 500), joint),
                 _trunk(3, (1000, 500), (3500, 500), 300, "BB_HLZ")]
        inp = CityInput(pipes=pipes, sources=[((X0 - 5, Y0), "RES", ("RESERVOIR", "R", "T"))],
                        customers=[dict(xy=(X0 + 500, Y0 + 2), cls="RES"), dict(xy=(X0 + 2500, Y0 + 502), cls="RES")])
        city = City("toy", ROOT)
        city.build = dict(city.build, design_node_min_mm=225, zone_design_sources=True, zone_source_min_km=2.0,
                          zone_head_rule="highest_trunk_raw", infer_zone_boundaries=False, **opts)
        b = Builder(city, inp, lambda xy: 100.0 if xy[1] > Y0 + 250 else 10.0).run()
        return {b.nodes[n]["id"] for n in b.sources}, b.report.get("high_systems")
    assert run(150) == ({"RES_R"}, None)
    sources, rep = run(150, high_system_max_joints=3)
    assert sources == {"RES_R", "ZS_BBHLZ"} and rep["separated"][0]["closed"] == ["P2"]
    # joined by a trunk main: one system with its own source, left alone
    sources, rep = run(300, high_system_max_joints=3)
    assert sources == {"RES_R"} and rep["separated"] == [] and len(rep["left"]) == 1


def test_iwa_losses_split_between_mains_and_connections():
    def losses(**opts):
        pipes = [_pipe(1, (X0, Y0), (X0 + 1000, Y0), None), _pipe(2, (X0 + 1000, Y0), (X0 + 2000, Y0), None)]
        inp = CityInput(pipes=pipes, sources=[((X0 - 5, Y0), "RES", ("RESERVOIR", "R", "T"))],
                        customers=[dict(xy=(X0 + 2000, Y0 + 2), cls="RES")])
        b = _build(inp, **opts)
        return [n["dem"]["LOSS"] for n in b.nodes if n["kind"] == "junction"]
    even, iwa = losses(), losses(losses_iwa=[18, 36])  # 36 for 2 km of main, 36 for the connection at the far end
    assert abs(sum(even) - sum(iwa)) < 1e-9
    assert [round(v / sum(iwa), 3) for v in iwa] == [0.125, 0.25, 0.625]
