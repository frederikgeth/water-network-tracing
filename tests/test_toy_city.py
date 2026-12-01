"""End-to-end build of a synthetic city through the city-agnostic Builder, writer and a WNTR solve."""
import math
import warnings
from pathlib import Path

import numpy as np
import pytest
import tifffile

from wntrace.build import ML_TO_LPS, Builder
from wntrace.city import City
from wntrace.elevation import DEM
from wntrace.write import write_geojson, write_inp

ROOT = Path(__file__).parent / "data"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    city = City("toy", ROOT)
    city.out_dir = tmp_path_factory.mktemp("toy")
    ad = city.adapter()
    b = Builder(city, ad.load(city), ad.ground).run()
    write_inp(b, city.out(".inp"))
    write_geojson(b, city.out("_nodes.geojson"), city.out("_links.geojson"))
    return city, b


def test_topology_repairs(built):
    _, b = built
    r = b.report
    assert r["tjunction_repairs"] == 1
    assert r["ring_pipes_split"] == 1
    assert r["unknown_diameter_inherited"] == 1 and r["unknown_diameter_defaulted"] == 0
    assert r["closed_valves"]["closed pipe (valve mid-pipe)"] == 1
    m = b.model_summary()
    assert m["reservoirs"] == 1 and m["pumps"] == 0 and m["prvs"] == 0
    assert m["closed_pipes"] == 1
    # every link has distinct end nodes (EPANET Error 222)
    assert all(l["n1"] != l["n2"] for l in b.KL)


def test_reservoir_head_and_demand_totals(built):
    city, b = built
    res = [b.nodes[n] for n in b.K if b.nodes[n]["kind"] == "reservoir"]
    assert res[0]["elev"] == pytest.approx(50.0 + city.build["reservoir_level"])
    total = sum(b.nodes[n]["demand"] for n in b.K if b.nodes[n]["kind"] == "junction")
    assert total == pytest.approx(city.build["sourced_ML"] * ML_TO_LPS, rel=1e-6)
    assert b.report["meters"] == {"allocated RES": 25, "allocated NR": 1, "skipped (test)": 1}


def test_inp_solves_with_wntr(built):
    wntr = pytest.importorskip("wntr")
    city, _ = built
    wn = wntr.network.WaterNetworkModel(str(city.out(".inp")))
    wn.options.time.duration = 0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = wntr.sim.WNTRSimulator(wn).run_sim()
    p = res.node["pressure"].iloc[0][wn.junction_name_list]
    assert p.min() > 30 and p.max() < 50  # 55 m head over 10 m ground, small losses
    assert wn.title[0] == "Toy network - synthetic test data"


def test_dem_bilinear(tmp_path):
    a = np.array([[10, 20], [30, 40]], dtype="float32")
    path = tmp_path / "dem.tif"
    tifffile.imwrite(path, a, extratags=[(33550, "d", 3, (1.0, 1.0, 0.0)),
                                         (33922, "d", 6, (0.0, 0.0, 0.0, 146.0, -19.0, 0.0))])
    dem = DEM(path, 4326, 4326)
    assert dem((146.5, -19.5)) == pytest.approx(10)       # centre of the top-left cell
    assert dem((147.0, -20.0)) == pytest.approx(25)       # middle of the grid: bilinear
    assert dem((150.0, -25.0)) is None
    assert math.isclose(dem((146.5, -20.5)), 30)
