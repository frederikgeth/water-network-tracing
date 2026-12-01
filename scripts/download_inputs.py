"""Download every input used by build_inp.py and sanity_checks.py (all CC BY 4.0).

Run: .venv/bin/python scripts/download_inputs.py
"""
import json
import os
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "townsville")
ELEV = os.path.join(ROOT, "data", "elevation")
REFD = os.path.join(ROOT, "data", "reference")

# Townsville City Council water assets (ArcGIS feature services), CC BY 4.0
TCC = "https://services6.arcgis.com/3VCE6mezZtwKJeIR/arcgis/rest/services"
LAYERS = {"Water_Main": 15, "Network_Structure": 7, "Regulator": 13, "Control_Valve": 3, "System_Valve": 12,
          "Meter": 6, "Hydrant": 5, "Fitting": 4, "Water_Service": 17}

# Geoscience Australia, DEM SRTM 1 Second 2024 (WCS), CC BY 4.0
DEM_URL = ("https://services.ga.gov.au/gis/services/DEM_SRTM_1Second_2024/MapServer/WCSServer?service=WCS"
           "&version=1.0.0&request=GetCoverage&coverage=1&crs=EPSG:4326&bbox=146.13,-19.72,147.13,-18.94"
           "&resx=0.000277777777778&resy=0.000277777777778&format=GeoTIFF")

REFS = {
    # Queensland water and sewerage service provider KPI data 2015-2025, CC BY 4.0 (data.qld.gov.au)
    "qld_water_service_provider_kpis_2015-2025.xlsx":
        "https://www.data.qld.gov.au/dataset/9b0e233e-dc18-4c13-889a-40731d3fe11a/resource/"
        "7ea7771a-5713-4630-9c4d-3cbbd4034b4c/download/qld_water_service_provider_kpis_2015-2025.xlsx",
    # Townsville City Council water consumption (quarterly), CC BY 4.0 (data.gov.au)
    "tcc_water_consumption.csv":
        "https://data.gov.au/data/dataset/bc963a5c-2385-49e7-bb39-c3f026cb5019/resource/"
        "c8688a92-e181-4589-8676-596209645ca6/download/water-consumption.csv",
    "tcc_residential_consumption_by_suburb_2019_2020.xlsx":
        "https://data.gov.au/data/dataset/bc963a5c-2385-49e7-bb39-c3f026cb5019/resource/"
        "ff8f9936-6ba8-4a19-9e74-b081455292a7/download/residential-water-consumption-by-suburb-2019-2020.xlsx",
}


def get(url, path):
    with urllib.request.urlopen(url, timeout=600) as r, open(path, "wb") as f:
        f.write(r.read())


def main():
    for d in (RAW, ELEV, REFD):
        os.makedirs(d, exist_ok=True)
    for name, lid in LAYERS.items():
        feats, off = [], 0
        while True:
            q = urllib.parse.urlencode({"where": "1=1", "outFields": "*", "outSR": 7855, "f": "geojson",
                                        "resultOffset": off, "resultRecordCount": 2000, "orderByFields": "OBJECTID"})
            j = json.load(urllib.request.urlopen(f"{TCC}/Asset_Water_{name}_GDA2020/FeatureServer/{lid}/query?{q}",
                                                 timeout=120))
            fs = j.get("features", [])
            feats += fs
            if len(fs) < 2000:
                break
            off += 2000
        json.dump({"type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": "EPSG:7855"}},
                   "features": feats}, open(os.path.join(RAW, f"{name}.geojson"), "w"))
        print(name, len(feats), flush=True)
    get(DEM_URL, os.path.join(ELEV, "ga_dem1s_townsville.tif"))
    print("DEM ok", flush=True)
    for fn, url in REFS.items():
        get(url, os.path.join(REFD, fn))
        print(fn, "ok", flush=True)


if __name__ == "__main__":
    main()
