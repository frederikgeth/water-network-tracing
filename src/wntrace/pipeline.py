"""Build a city's model end to end: adapter -> Builder -> PRV pre-solve -> .inp, GeoJSON, build report."""
import json
import os
import warnings

from .build import Builder
from .elevation import DEM
from .write import write_geojson, write_inp


def orient_prvs_by_flow(b):
    """Pre-solve with every PRV wide open; orient each PRV along its open-flow direction."""
    import wntr
    tmp = b.city.out_dir / "_prv_presolve.inp"
    write_inp(b, tmp, prv_open=True)
    wn0 = wntr.network.WaterNetworkModel(str(tmp))
    wn0.options.time.duration = 0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        q0 = wntr.sim.WNTRSimulator(wn0).run_sim().link["flowrate"].iloc[0]
    os.remove(tmp)
    flipped = 0
    for l in b.KL:
        if l["kind"] == "PRV" and q0[l["id"]] < -1e-6:
            l["n1"], l["n2"] = l["n2"], l["n1"]
            l["coords"] = l["coords"][::-1]
            flipped += 1
    return flipped


def build_city(city, verbose=True):
    inp = city.adapter().load(city)
    dem = DEM(city.dem_path, city.epsg, city.dem_epsg)
    b = Builder(city, inp, dem).run()
    city.out_dir.mkdir(parents=True, exist_ok=True)
    if city.build["orient_prvs_by_flow"] and any(l["kind"] == "PRV" for l in b.KL):
        b.report["prvs_flipped_by_presolve"] = orient_prvs_by_flow(b)
    if city.build.get("prv_setting_from_zone", False):
        b.set_prv_settings_from_zones()
    write_inp(b, city.out(".inp"))
    write_geojson(b, city.out("_nodes.geojson"), city.out("_links.geojson"))
    b.report["model"] = b.model_summary()
    b.report["config"] = city.build
    with open(city.out("_build_report.json"), "w") as f:
        json.dump(b.report, f, indent=1, default=str)
    if verbose:
        print(json.dumps(b.report, indent=1, default=str))
    return b
