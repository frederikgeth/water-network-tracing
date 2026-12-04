"""Download a city's inputs: ArcGIS feature layers, the GA 1-second DEM (WCS) and reference files."""
import json
import time
import urllib.parse
import urllib.request

GA_DEM_WCS = "https://services.ga.gov.au/gis/services/DEM_SRTM_1Second_2024/MapServer/WCSServer"


def _get(url, path, timeout=600):
    with urllib.request.urlopen(url, timeout=timeout) as r, open(path, "wb") as f:
        f.write(r.read())


def arcgis_layer(base, service, layer, out_epsg, page=2000, bbox=None, retries=4, server="FeatureServer", where="1=1",
                 order="OBJECTID", params=None):
    """All features of an ArcGIS FeatureServer layer as a GeoJSON FeatureCollection (paged).

    Servers may cap a page below `page` (maxRecordCount), so advance by the number of features actually
    returned. The server's feature count (returnCountOnly) is fetched first. An empty or failed page before that
    count is retried with backoff, and a layer that still comes back short raises instead of being silently
    truncated. `bbox` = [west, south, east, north] in lon/lat limits the query to features intersecting that box.
    `server` ("FeatureServer" or "MapServer"), `where`, `order` (paging sort field) and extra query `params` (e.g.
    outFields, maxAllowableOffset) are passed through.
    """
    geo = {}
    if bbox:
        geo = {"geometry": ",".join(str(v) for v in bbox), "geometryType": "esriGeometryEnvelope", "inSR": 4326,
               "spatialRel": "esriSpatialRelIntersects"}
    url = f"{base}/{service}/{server}/{layer}/query"

    def get(q):
        for k in range(retries + 1):
            try:
                with urllib.request.urlopen(f"{url}?{urllib.parse.urlencode(q)}", timeout=180) as r:
                    d = json.load(r)
                if "error" not in d:
                    return d
            except Exception:  # noqa: BLE001 - network hiccup: retry
                pass
            time.sleep(2 ** k)
        raise RuntimeError(f"{service}/{layer}: query failed after {retries + 1} attempts")

    expected = get({"where": where, "returnCountOnly": "true", "f": "json", **geo}).get("count")
    feats, off = [], 0
    while expected is None or len(feats) < expected:
        q = {"where": where, "outFields": "*", "outSR": out_epsg, "f": "geojson", "resultOffset": off,
             "resultRecordCount": page, "orderByFields": order, **geo, **(params or {})}
        fs = []
        for k in range(retries + 1):
            fs = get(q).get("features", [])
            if fs or expected is None:
                break
            time.sleep(2 ** k)  # empty page before the expected count: retry
        if not fs:
            break
        feats += fs
        off += len(fs)
    if expected is not None and len(feats) < expected:
        raise RuntimeError(f"{service}/{layer}: got {len(feats)} of {expected} features (incomplete download)")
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
    for name, spec in f.get("layers", {}).items():
        if isinstance(spec, dict):  # {service, layer[, base, server, where, order, params, bbox]}
            spec = dict(spec)
            service, layer, base = spec.pop("service"), spec.pop("layer"), spec.pop("base", f.get("arcgis"))
            kw = dict(bbox=spec.pop("bbox", f.get("bbox")), **spec)
        else:
            (service, layer), base, kw = spec, f["arcgis"], dict(bbox=f.get("bbox"))
        fc = arcgis_layer(base, service, layer, f.get("out_epsg", city.epsg), **kw)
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
