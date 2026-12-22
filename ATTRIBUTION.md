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

## Logan model (`models/logan/`) - experimental

### Short credit line

> Logan water network model (water-network-tracing), CC BY 4.0. Contains data © Logan City Council (CC BY 3.0 AU);
> © State of Queensland (CC BY 4.0); © Australian Bureau of Statistics (CC BY 4.0); © Commonwealth of Australia
> (Geoscience Australia) 2024 (CC BY 4.0). Modified from the originals. Not endorsed by any of these organisations.

### Upstream material

#### 1. Logan City Council: water information
- **Material:** water supply pipes, valves, hydrants, fittings, reservoirs, water facilities (pump stations), supply
  zones, reservoir zones and DMA boundaries ("Water Information" feature service, item
  `73dfa912019041528d44cf87f402f811`, at `services5.arcgis.com/ZUCWDRj8F77Xo351`).
- **Source:** Logan City Council open data portal, <https://data-logancity.opendata.arcgis.com/>.
- **Licence:** [CC BY 3.0 AU](https://creativecommons.org/licenses/by/3.0/au/). The portal's terms of use
  (<https://www.logan.qld.gov.au/about-council/about-the-city-of-logan/open-data>, read 2026-12-04) state that "all
  content accessible on the portal is made available under" CC BY 3.0 AU. The item itself carries no licence field.
- **Attribution:** © Logan City Council. The item's description notes that the data is not a substitute for a Before
  You Dig enquiry and that locations are approximate.

#### 2. Queensland Government: cadastral parcels
- **Material:** base lots in Logan City (lot/plan, tenure, parcel type), used to place customers.
- **Source:** `PlanningCadastre/LandParcelPropertyFramework` MapServer layer 4,
  <https://spatial-gis.information.qld.gov.au/arcgis/rest/services/PlanningCadastre/LandParcelPropertyFramework/MapServer>
- **Licence:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Attribution:** © State of Queensland (Department of Resources).

#### 3. Australian Bureau of Statistics: mesh blocks and mesh-block counts 2021
- **Material:** ASGS Edition 3 (2021) mesh-block boundaries and categories; Census 2021 mesh-block dwelling and
  person counts. Used to classify lots and weight residential demand.
- **Source:** <https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/MB/MapServer>;
  <https://www.abs.gov.au/census/guide-census-data/mesh-block-counts/2021>
- **Licence:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Attribution:** © Australian Bureau of Statistics.

#### 4. Geoscience Australia: DEM SRTM 1 Second 2024
- As for Townsville (item 2), Logan extent.

#### 5. Queensland Government: LiDAR point clouds (measurement only)
- **Material:** classified LAS point clouds (AHD) around the reservoirs: Logan 2023 LGA (20 tiles), Redland 2022 LGA
  (1 tile), Ipswich 2023 LGA (1 tile), via ELVIS (<https://elevation.fsdf.org.au/>). Used to measure tank heights
  (`models/logan/tank_heights_lidar.json`), which set the model's reservoir levels; the point clouds are not
  redistributed.
- **Licence:** [Public Domain Mark 1.0](https://creativecommons.org/publicdomain/mark/1.0/) (dataset metadata).
- **Attribution (courtesy):** State of Queensland (Department of Environment, Tourism, Science and Innovation).

#### 6. Geoscience Australia: DEM LiDAR 5 m 2025 (optional alternative DEM)
- **Material:** `DEM_LiDAR_5m_2025` by WCS, Logan extent (`data/logan/dem_lidar5m.tif`, not used by the default build).
- **Licence:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). **Attribution:** © Commonwealth of
  Australia (Geoscience Australia).

#### 7. Queensland Government: water and sewerage service provider KPI data
- Logan Potable 2024–25 KPIs (mains length, properties, volumes, losses, population). As for Townsville (item 3).

### Changes made (CC BY 4.0 §3(a)(1)(B); CC BY 3.0 AU §4(b))

The GIS was filtered (reticulation and trunk mains; Seqwater bulk mains, services and raw-water mains dropped),
re-noded and repaired. Hydraulic elements were added: reservoirs as fixed heads at assumed levels, pump stations,
PRVs, closed zone-boundary valves and design-head sources for unsupplied zone fragments. Customers were placed on
cadastral lots and weighted by ABS dwelling counts. Elevations were sampled from the DEM, and demands, roughness, pump
curves, PRV settings and reservoir levels were estimated or assumed. See `cities/logan/README.md` and
`models/logan/logan_build_report.json`. The result is not the operational Logan network.
