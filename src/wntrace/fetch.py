"""Download a city's inputs: ArcGIS feature layers, the GA 1-second DEM (WCS) and reference files."""
import json
import urllib.parse
import urllib.request

GA_DEM_WCS = "https://services.ga.gov.au/gis/services/DEM_SRTM_1Second_2024/MapServer/WCSServer"


def _get(url, path, timeout=600):
    with urllib.request.urlopen(url, timeout=timeout) as r, open(path, "wb") as f:
        f.write(r.read())


def arcgis_layer(base, service, layer, out_epsg, page=2000, bbox=None):
    """All features of an ArcGIS FeatureServer layer as a GeoJSON FeatureCollection (paged).

    Servers may cap a page below `page` (maxRecordCount), so advance by the number of features actually
    returned and stop on an empty page. `bbox` = [west, south, east, north] in lon/lat limits the query to
    features intersecting that box.
    """
    feats, off = [], 0
    geo = {}
    if bbox:
        geo = {"geometry": ",".join(str(v) for v in bbox), "geometryType": "esriGeometryEnvelope", "inSR": 4326,
               "spatialRel": "esriSpatialRelIntersects"}
    while True:
        q = urllib.parse.urlencode({"where": "1=1", "outFields": "*", "outSR": out_epsg, "f": "geojson",
                                    "resultOffset": off, "resultRecordCount": page, "orderByFields": "OBJECTID",
                                    **geo})
        with urllib.request.urlopen(f"{base}/{service}/FeatureServer/{layer}/query?{q}", timeout=180) as r:
            fs = json.load(r).get("features", [])
        if not fs:
            break
        feats += fs
        off += len(fs)
    return {"type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": f"EPSG:{out_epsg}"}},
            "features": feats}


def ga_dem(bbox, path):
    """Geoscience Australia DEM SRTM 1 Second 2024 (CC BY 4.0) for a lon/lat bbox, as GeoTIFF."""
    q = urllib.parse.urlencode({"service": "WCS", "version": "1.0.0", "request": "GetCoverage", "coverage": "1",
                                "crs": "EPSG:4326", "bbox": ",".join(str(v) for v in bbox),
                                "resx": "0.000277777777778", "resy": "0.000277777777778", "format": "GeoTIFF"})
    _get(f"{GA_DEM_WCS}?{q}", path)


def fetch_city(city):
    f = city.fetch
    raw = city.data_dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    for name, (service, layer) in f.get("layers", {}).items():
        fc = arcgis_layer(f["arcgis"], service, layer, f.get("out_epsg", city.epsg), bbox=f.get("bbox"))
        with open(raw / f"{name}.geojson", "w") as fh:
            json.dump(fc, fh)
        print(f"{name}: {len(fc['features'])} features", flush=True)
    if "dem_bbox" in f:
        ga_dem(f["dem_bbox"], city.dem_path)
        print("DEM ok", flush=True)
    for sub, d in (("reference", city.data_dir / "reference"), ("shared", city.shared_dir)):
        for fn, url in f.get(sub, {}).items():
            d.mkdir(parents=True, exist_ok=True)
            _get(url, d / fn)
            print(fn, "ok", flush=True)
