# Attribution

Each city's model and data outputs (`models/<city>/`) are **adapted material** under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). If you share them or anything derived from them, keep
**all** the notices below.

## Townsville model (`models/townsville/`)

### Short credit line (for figures, file headers and slides)

> Townsville water network model (water-network-tracing), CC BY 4.0. Contains data © Townsville City Council
> (CC BY 4.0); © Commonwealth of Australia (Geoscience Australia) 2024 (CC BY 4.0); © State of Queensland
> (Department of Local Government, Water and Volunteers) (CC BY 4.0). Modified from the originals. Not endorsed by
> any of these organisations.

### Upstream material

#### 1. Townsville City Council: water asset GIS
- **Material:** water mains, network structures, regulators, control and system valves, meters, hydrants, fittings and
  services (feature services "Asset Water … GDA2020").
- **Source:** Townsville City Council open data,
  <https://data-tsvcitycouncil.opendata.arcgis.com/search?tags=Water>. Also listed on data.gov.au as
  [Water Utility Network](https://data.gov.au/data/dataset/tcc-water-utility-network).
- **Licence:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Attribution:** © Townsville City Council.

#### 2. Geoscience Australia: DEM SRTM 1 Second 2024
- **Material:** National Digital Elevation Model 1 Second (bare earth), Townsville extent, retrieved by WCS.
- **Source:** <https://services.ga.gov.au/gis/rest/services/DEM_SRTM_1Second_2024/MapServer>
- **Licence:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Attribution (as requested by the publisher):** © Commonwealth of Australia (Geoscience Australia) 2024. This
  product is released under the Creative Commons Attribution 4.0 International Licence.

#### 3. Queensland Government: water and sewerage service provider KPI data
- **Material:** Townsville WSA key performance indicators 2023–2025 (mains length, connected properties, volumes
  sourced and supplied, losses, population), used to calibrate demands and as cross-checks.
- **Source:** <https://www.data.qld.gov.au/dataset/water-and-sewerage-service-provider-qld-key-performance-indicator-data>
- **Licence:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Attribution:** © State of Queensland (Department of Local Government, Water and Volunteers).

#### 4. Townsville City Council: water consumption
- **Material:** quarterly water consumption and connection counts (used for cross-checks only).
- **Source:** <https://data.gov.au/data/dataset/tcc-water-consumption>
- **Licence:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Attribution:** © Townsville City Council.

### Changes made (CC BY 4.0 §3(a)(1)(B))

The GIS was filtered, re-noded and repaired: T-junctions, ring pipes and unknown diameters. Hydraulic elements were
added: reservoirs, pumps, PRVs, closed valves, treatment-plant pressure breaks and inferred zone boundaries. Elevations
were sampled from the DEM, and demands, roughness, pump curves, PRV settings and reservoir levels were estimated or
assumed. See `cities/townsville/README.md` and `models/townsville/townsville_build_report.json`. The result is not the operational Townsville
network.

## Gold Coast model (`models/goldcoast/`) - experimental

### Short credit line

> Gold Coast water network model (water-network-tracing), CC BY 4.0. Contains data © City of Gold Coast (CC BY 3.0 AU
> / CC BY 3.0 / CC BY 4.0); © Commonwealth of Australia (Geoscience Australia) 2024 (CC BY 4.0); © State of Queensland
> (Department of Local Government, Water and Volunteers) (CC BY 4.0). Modified from the originals. Not endorsed by any
> of these organisations. City of Gold Coast: "The information is provided to assist in field investigations. All
> locations, dimensions and depths shown are to be confirmed on site."

### Upstream material

#### 1. City of Gold Coast: water asset GIS
- **Material:** potable water pipes, water valves, hydrants, fittings, service connections, works water pumps,
  water supply properties and water treatment plants (ArcGIS feature services at
  `services.arcgis.com/3vStCH7NDoBOZ5zn`).
- **Source:** City of Gold Coast open data, <https://data-goldcoast.opendata.arcgis.com/>. Related data.gov.au
  listings include [Underground Water Assets](https://data.gov.au/data/dataset/underground-water-assets) and
  [City of Gold Coast Water Valves](https://data.gov.au/data/dataset/city-of-gold-coast-water-valves).
- **Licence:** the hub items state [CC BY 3.0 Unported](https://creativecommons.org/licenses/by/3.0/); the
  data.gov.au listings state [CC BY 3.0 AU](https://creativecommons.org/licenses/by/3.0/au/). Both permit
  adaptation; this work keeps the attribution and the required statement.
- **Attribution:** © City of Gold Coast. Required statement for the underground water assets: "The information is
  provided to assist in field investigations. All locations, dimensions and depths shown are to be confirmed on site."

#### 2. City of Gold Coast: Functional Location Water Supply
- **Material:** catchment, district, pressure zone and DMA polygons.
- **Source:** <https://data.gov.au/data/dataset/functional-location-water-supply>
- **Licence:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (data.gov.au; the hub item states CC BY 4.0).
- **Attribution:** © City of Gold Coast.

#### 3. Geoscience Australia: DEM SRTM 1 Second 2024 (Gold Coast extent)
As for Townsville above.

#### 4. Queensland Government: water and sewerage service provider KPI data
Gold Coast City Council / GC Potable indicators 2024–2025, used to calibrate demands and as cross-checks. Licence and
attribution as for Townsville above.

### Changes made (CC BY 4.0 §3(a)(1)(B))

Same processing as for Townsville, plus gap bridging. Most reservoir locations and every reservoir level are
inferred, because they are not published. OpenStreetMap was used only to validate the inference rules; no
OpenStreetMap data is included. See `cities/goldcoast/README.md` and
`models/goldcoast/goldcoast_build_report.json`. The result is not the operational Gold Coast network.

## No endorsement and no warranty

None of the organisations above endorse this work. Like CC BY 4.0 itself, this work is provided as-is, without
warranties. Do not use it for operational, design or safety decisions.

## Software (not redistributed here)

The scripts use [WNTR](https://github.com/USEPA/WNTR) (Revised BSD) and EPANET 2.2 (MIT), installed separately via
pip. The scripts in this repository are MIT licensed (`LICENSE`).
