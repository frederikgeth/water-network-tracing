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


def ga_dem_tiled(bbox, path, service, res=0.0001, tile=0.1):
    """A Geoscience Australia WCS DEM (e.g. "DEM_LiDAR_5m_2025", CC BY 4.0) for a lon/lat bbox, fetched in tiles of
    `tile` degrees at `res` degrees per pixel and mosaicked into one GeoTIFF (GDA94 lon/lat, -9999 = no data)."""
    import numpy as np
    import tifffile

    url = f"https://services.ga.gov.au/gis/services/{service}/MapServer/WCSServer"
    w, s, e, n = bbox
    nx, ny = int(round((e - w) / res)), int(round((n - s) / res))
    out = np.full((ny, nx), -9999.0, dtype="float32")
    t = int(round(tile / res))
    for r0 in range(0, ny, t):
        for c0 in range(0, nx, t):
            cw, rh = min(t, nx - c0), min(t, ny - r0)
            bb = (w + c0 * res, n - (r0 + rh) * res, w + (c0 + cw) * res, n - r0 * res)
            q = urllib.parse.urlencode({"service": "WCS", "version": "1.0.0", "request": "GetCoverage", "coverage": "1",
                                        "crs": "EPSG:4283", "bbox": ",".join(f"{v:.7f}" for v in bb),
                                        "width": cw, "height": rh, "format": "GeoTIFF"})
            for k in range(4):
                try:
                    with urllib.request.urlopen(f"{url}?{q}", timeout=300) as r:
                        data = r.read()
                    break
                except Exception:  # noqa: BLE001 - retry
                    time.sleep(2 ** k)
            else:
                raise RuntimeError(f"{service}: tile {bb} failed")
            import io
            a = tifffile.imread(io.BytesIO(data)).astype("float32")
            a = np.where(np.isfinite(a) & (a > -1000) & (a < 10000), a, -9999.0)
            out[r0:r0 + rh, c0:c0 + cw] = a[:rh, :cw]
    tifffile.imwrite(path, out, extratags=[(33550, "d", 3, (res, res, 0.0)),
                                           (33922, "d", 6, (0.0, 0.0, 0.0, w, n, 0.0))])
    return float((out > -9999).mean())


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
    for fn, spec in f.get("extra_dems", {}).items():  # {file = {service, bbox, res, tile}}
        cov = ga_dem_tiled(spec["bbox"], city.data_dir / fn, spec["service"], spec.get("res", 0.0001),
                           spec.get("tile", 0.1))
        print(fn, f"ok ({cov:.0%} of cells with data)", flush=True)
    for sub, d in (("reference", city.data_dir / "reference"), ("shared", city.shared_dir)):
        for fn, url in f.get(sub, {}).items():
            d.mkdir(parents=True, exist_ok=True)
            _get(url, d / fn)
            print(fn, "ok", flush=True)
