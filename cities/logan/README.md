# Logan (Qld) - experimental

Approximate model of the Logan City Council (Logan Water) drinking-water network.

> **Status: experimental.** Logan publishes its pipes, valves, reservoirs, pump stations, supply zones and DMAs, but
> not valve status, reservoir levels, PRV settings or customer meters. Pressure zones are therefore **inferred**,
> reservoir levels are **assumed**, and customers are **estimated** from cadastral lots and ABS dwelling counts.
> See [Known limitations](#known-limitations).

- **Config and assumptions:** [`city.toml`](city.toml)
- **Field mapping, customers and zone labels:** [`adapter.py`](adapter.py)
- **Outputs:** [`models/logan/`](../../models/logan/)
- **Attribution:** [`ATTRIBUTION.md`](../../ATTRIBUTION.md)

```bash
wntrace all logan      # fetch (~250 MB) + build (~12 min, zone inference) + check
```

## Data sources

| Data | Publisher | Licence | Use |
|---|---|---|---|
| ["Water Information" feature service](https://data-logancity.opendata.arcgis.com/) (item `73dfa912019041528d44cf87f402f811`): supply pipes, valves, hydrants, fittings, reservoirs, water facilities, supply zones, reservoir zones, DMAs | Logan City Council | [CC BY 3.0 AU](https://creativecommons.org/licenses/by/3.0/au/), stated portal-wide in the [open data terms](https://www.logan.qld.gov.au/about-council/about-the-city-of-logan/open-data) (read 2026-12-04); the item has no licence field of its own | Network, devices, zones |
| [Cadastral parcels](https://spatial-gis.information.qld.gov.au/arcgis/rest/services/PlanningCadastre/LandParcelPropertyFramework/MapServer) (layer 4, Logan City base lots) | State of Queensland | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Customer locations |
| [ASGS 2021 mesh blocks](https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/MB/MapServer) and [mesh-block counts 2021](https://www.abs.gov.au/census/guide-census-data/mesh-block-counts/2021) | Australian Bureau of Statistics | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Customer class and residential weights |
| [DEM SRTM 1 Second 2024](https://services.ga.gov.au/gis/rest/services/DEM_SRTM_1Second_2024/MapServer) | Geoscience Australia | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Elevations |
| [Qld water and sewerage service provider KPIs](https://www.data.qld.gov.au/dataset/water-and-sewerage-service-provider-qld-key-performance-indicator-data) (Logan Potable 2024–25) | State of Queensland | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Demand calibration and checks |

The Queensland LiDAR DEM (QldDem) is not used: it is CC BY-NC, which is not compatible with this repository's
CC BY 4.0 outputs.

## How the model is built

1. **Pipes:** reticulation and trunk mains (`USE_`), including the Seqwater bulk mains that cross Logan
   (`OWNER = "SEQ"`, 826 pipes). Services and raw-water mains are dropped. Diameter, material and construction date
   are almost complete. DI and MS are taken as cement lined (ASSUMPTION).
2. **Topology:** T-junction repairs and gap bridges (pipes broken at valves), as for Gold Coast. Components
   without a source are dropped.
3. **Sources:** the 25 published reservoirs (excluding a 200 L diaphragm tank) as fixed heads at DEM ground + 5 m
   (ground reservoirs) or + 25 m (elevated reservoirs and towers). **These levels are assumptions.** The Seqwater
   bulk reservoirs in the layer (Kimberley Park, Karawatha, Mt Cotton, the Southern Regional Water Pipeline
   balance tanks at Springfield) are included, so the bulk network is supplied too.
4. **Devices:** 159 PRVs from `Pressure Control` valves of type `Pressure Relief` or `Control` (read as pressure
   reducing, ASSUMPTION) and 37 pump stations from Water Facilities.
5. **Pressure zones (inferred):** the `wntrace` pressure-band zone inference used for the private Springfield model
   (`infer_band_zones`, band 30–80 m): each node goes to the nearest supply that gives it a static pressure within the band;
   booster and PRV zones take what the reservoirs cannot serve; boundaries are moved onto the 820 published
   `Zone Boundary` valves where possible (`band_anchor_valves`); PRV settings and booster heads come from the zone
   each device supplies. Devices that point out of an unsupplied pocket are reversed, and PRVs on dead stubs become
   pipes.
6. **Customers:** Queensland cadastral base lots, each placed in its ABS 2021 mesh block. Lots in residential and
   primary-production mesh blocks are residential, weighted by the mesh block's 2021 dwellings over its lots (weight 1
   where it had no dwellings in 2021, mostly newer estates). Lots in commercial, industrial, education, hospital and
   "other" mesh blocks are non-residential. Lots more than 150 m from a main are unserved.
7. **Demand:** calibrated to the 2024–25 KPIs: residential 18,209 ML, non-residential 5,205 ML, losses 3,926 ML
   (spread per km of main), sourced 26,900 ML = 853 L/s. Residential diurnal pattern: SEQ Residential End Use Study,
   Ipswich region (the nearest study region).

## Cross-checks

| Quantity | Published value | Model | Source |
|---|---|---|---|
| Length of water mains | 2,695 km | 2,667 km | Qld KPI QG 1.1, 2024–25 |
| Connected residential properties | 138,539 | 137,005 residential lots in mesh blocks with dwellings (+4,195 in newer estates) | QG 1.13 |
| Connected non-residential properties | 5,875 | 7,169 lots in non-residential mesh blocks | QG 1.14 |
| Water sourced | 26,900 ML/yr = 853 L/s | 867 L/s average day | QG 1.12 |
| Population served | 375,285 | — | QG 1.24 |

Current results are in [`models/logan/sanity_report.md`](../../models/logan/sanity_report.md).

## Known limitations

- **Pressures fail some smell tests** (see the sanity report):
  - 14.3% of customer demand is below 22 m at the average-day peak hour (WNTR and EPANET agree), and 32% on a design
    peak day (generic factor 1.875). The shortfalls sit mainly in the inferred Springwood Low and Wuraga Rd tower
    zones;
  - 41% of demand sees more than 80 m at near-static conditions (19% at 03:00 on an average day).

  Structure, demand, velocities, headloss and fire flow (16 of 20 hydrants) pass. EPANET balances at all 25 steps;
  boosters with generic curves close at some steps.

- **Reservoir levels are assumed** (ground + 5 m on the 30 m SRTM DEM). They were also **measured** and tried:
  - [`tank_heights_lidar.py`](tank_heights_lidar.py) finds each tank in Queensland LiDAR point clouds (Logan 2023,
    Redland 2022 and Ipswich 2023 surveys via ELVIS, public domain) and takes TWL = wall top − 0.5 m. Results are in
    [`models/logan/tank_heights_lidar.json`](../../models/logan/tank_heights_lidar.json): 21 ground tanks measured
    (depth 3.4–15.6 m, median 8.8 m); the Southern Regional Water Pipeline balance tanks agree within 0.3 m with an
    independent footprint-based measurement; Springwood Low 1 and Springwood Elevated were not found cleanly.
  - With the measured levels (`use_lidar_levels = true`), on either the SRTM DEM or Geoscience Australia's 5 m LiDAR
    DEM (`dem_lidar5m.tif`, CC BY 4.0; within about 1 m of the point-cloud ground), the inferred zones redraw: the
    Mt Warren Park zone grows to about 35,000 nodes and 52–54% of peak-hour demand falls below 22 m (13–14% with the
    assumed levels). Ground + 10 m gave 40%.
  - So the zone inference, not the reservoir levels, limits this model. Logan's published reservoir zone of each DMA
    was then mapped to its reservoirs (`[build.reservoir_zone_supplies]`) and used to constrain the inference
    (`band_supply_hints`). That made peak hour worse: 41% of demand below 22 m with the assumed levels, 48.8% with the
    measured levels and the LiDAR DEM. Several published zones are pump-fed (Illaweena reservoir sits beside a DN900
    pump station on a DN1200 main and is filled from Seqwater's Karawatha reservoir); the inference does not yet grow a
    hinted zone from its pump, and pump duty heads are not published. Both options stay off.
- **Zones are inferred**, not published as valve status. Logan's 12 supply zones and reservoir-zone polygons were
  tried as closure rules first: closing every `Zone Boundary` valve cut DMAs off from supply, and closing only where
  the zone label changes left the zones joined (93% of demand above 80 m at near-static conditions).
- **No customer meters:** customers and their weights are estimated from cadastre and 2021 census dwellings.
- **Generic devices:** PRV settings and booster heads come from the inferred zones; pump curves are generic; the
  126 non-return valves are not modelled.
