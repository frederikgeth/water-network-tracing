# Gold Coast (Qld) - experimental

Approximate model of the City of Gold Coast drinking-water network.

> **Status: experimental.** The City of Gold Coast does not publish its service reservoirs. Almost all reservoir
> locations and every reservoir level are inferred (the level rule was checked against OpenStreetMap, used as
> validation only). Pipes, valves, PRVs, pump stations, zones and customers come from council data.
>
> The model **fails the pressure smell tests**, mainly because the real network's pressure-reduction structure is
> not published. EPANET balances at every step. See [Known limitations](#known-limitations).

- **Config and assumptions:** [`city.toml`](city.toml)
- **Field mapping and reservoir inference:** [`adapter.py`](adapter.py)
- **Outputs:** [`models/goldcoast/`](../../models/goldcoast/)
- **Attribution:** [`ATTRIBUTION.md`](../../ATTRIBUTION.md)

```bash
wntrace all goldcoast      # fetch (~400 MB) + build (~2 min) + check (15 min to 1.5 h)
```

## Data sources

| Data | Publisher | Licence | Use |
|---|---|---|---|
| [Potable water pipes, valves, hydrants, fittings, service connections, works water pumps](https://data-goldcoast.opendata.arcgis.com/) (ArcGIS feature services, EPSG:28356) | City of Gold Coast | CC BY 3.0 (Unported on the hub; [3.0 AU](https://creativecommons.org/licenses/by/3.0/au/) on data.gov.au) | Network, devices, customers |
| [Functional Location Water Supply](https://data.gov.au/data/dataset/functional-location-water-supply) (catchments, districts, 80 pressure zones, DMAs) | City of Gold Coast | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (data.gov.au) | Zone structure |
| [DEM SRTM 1 Second 2024](https://services.ga.gov.au/gis/rest/services/DEM_SRTM_1Second_2024/MapServer) | Geoscience Australia | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Elevations |
| [Qld water and sewerage service provider KPI data](https://www.data.qld.gov.au/dataset/water-and-sewerage-service-provider-qld-key-performance-indicator-data) | State of Queensland | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Demand calibration and cross-checks |

Every pipe, valve, hydrant and fitting carries a `FUNCTIONAL_LOC` code giving its catchment, district, pressure
zone and district metered area, for example `W-MO-DISTR-MOLE-MOLE_LLZ-NON_DMA`. Assets inside facilities carry the
facility's code instead (`...-RESVR-RC01` for a reservoir, `...-WPUMP-PN2` for a pump station).

## How the model is built

1. **Pipes:** potable mains in service (`INSV`) plus `SPLT` records. These are split records that are still in
   service and supply most of the connecting pieces: without them the network falls into about 3,600 fragments.
   Result: 98,927 pipes, 3,435 km (KPI 3,593 km). Diameter, material and lining are complete. Roughness comes from
   material, lining (DI/MS/CI with cement or epoxy lining use the lined values) and install year.
2. **Topology:** 2,237 T-junction repairs (0.5 m). **876 gap bridges**: the GIS breaks pipes at valves and fittings,
   leaving facing dangling ends up to about 2 m apart, which are joined by short pipes. 15 connected components with a
   source are kept; 5.2 km of orphans are dropped.
   - **Seqwater's pipes at the supply points:** the data also holds 229 bulk mains owned by Seqwater (`GIS_OWNER` =
     `SEQW`, 21 km). Their status `OTSV;ASBS;NONM` reads as out of service, but they are only not the council's. The 42
     within 60 m of a bulk supply point (`bulk_pipe_radius`) are in the model, as they join the council's mains there.
     The rest stay out, since each supply point is already a source. They have no say in the pressure zones.
   - **Other broken-looking trunk mains are left alone.** Of 606 dead ends of mains >= 225 mm, half carry an end cap or
     dead plate, and most gaps that face each other lie at a pump, where a join would short-circuit it.
3. **Sources** (no reservoirs are published). Every source supplies through a check valve (no inflow), as for
   Townsville.
   - **4 from facility codes** (`RC01`, `RC02`, `RUC3`, `RBM2`): reservoir sites whose pipework is tagged. Level is
     DEM ground + 5 m.
   - **5 inferred** (Molendinar, Coomera/Pimpama, Robina, Tallebudgera, Currumbin HLZ): the highest dead-ending trunk
     main (≥ 225 mm) in the zone, at least 17 m above the zone's 90th-percentile ground. Level is ground + 5 m.
   - **16 Seqwater bulk supply points** (`SEQ WATER SUPPLY` valves) feed their zone at the zone head. Where
     the pipes at the point name no zone, or several points are merged, that is the zone with most main in the area
     they feed.
   - **103 zone sources**, added by the core `zone_design_sources` step after valve closures. Every connected zone
     fragment with at least 2 km of main and no source gets one. PRVs and pumps count as separations.
     - **Zone head** = the zone's highest trunk-main node (≥ 225 mm, else ≥ 150 mm) + 5 m. Of the generic rules
       tried, this matched OpenStreetMap reservoir levels best (see [OSM validation](#osm-validation)).
     - **A zone with a located reservoir has that reservoir's level** (`zone_levels_from_sources`: Molendinar, Robina,
       Currumbin HLZ), if that reservoir feeds at least 1 km of main. A single high trunk node had put cut-off parts
       of Molendinar at 137 m, against 73 m at its reservoir.
     - **At least 22 m of pressure at the zone's 90th-percentile ground** (`zone_head_floor`), as the council's published
       minimum is 220 kPa. It raises 11 zones, mostly small ones without a trunk main on high ground; Elanora (9 to 29 m)
       is the largest. Zones too hilly for one level (that would put low ground above 80 m) are left as they are.
     - The source sits at the fragment's highest trunk node below that level. Moving sources to a main large enough for
       the fragment's peak flow was tried and rejected: it did not reduce demand below 22 m.

     **These locations and levels are inferred, not data.**
4. **Zone boundaries:** 651 `RESERVOIR ZONE` and `DMA BOUNDARY` valves are closed:
   - at junctions where the incident pipes carry two zone labels, the smaller zone group is closed (69);
   - otherwise the smallest incident pipe is closed.
   - **Two high zones are cut off the low zones around them** (`high_system_max_joints`). Their trunk mains climb above
     every source that could reach them, so they must have a supply of their own: Gaven (9 km of trunk main up to
     129 m, sources at 82 m) and Reedy Creek (6 km up to 142 m, sources at 95 m). Only three small pipes joined them
     to the low zones (`P51135` DN150, `P58042` DN100, `P88751` DN150); these are closed and each zone gets a zone
     source. The rule does not use OpenStreetMap, which maps a covered reservoir 27 m from the source at Gaven, and
     none within 3.6 km of the one at Reedy Creek. **Both sources are inferred.**

   Zone codes rarely differ across a boundary valve in this data, so the valve itself carries the boundary. Opening
   intra-zone DMA boundaries was tried and made pressures worse.
   - **Reservoir-zone valves inside one zone:** the data does not say whether a valve is open or closed. 175 closed pipes
     are due to a `RESERVOIR ZONE` valve more than 30 m from any edge of the council's mapped zones, with one zone code
     on both sides. 60 of them are opened, because they cannot be a boundary: 3 cut a supply point off from all but
     a few pipes, and 57 have both sides joined by open pipe already. The other 115 separate areas that each have a
     supply, and stay closed, except one: the DN450 main `P71976` at Nerang is opened, because 23 km of main behind it
     was supplied only through a DN50 pipe (`starved_area_min_mm`). Opening all of them made pressures worse. The build
     report lists the opened ones (`in_zone_valves`). **This is inferred, not recorded.** Orphan reconnection reopens
     36 closed pipes.
5. **PRVs (169) and pumps (54):** placed from `PRESSURE REDUCING` valves and Works Water Pump stations, with the
   same orientation rules and generic settings as Townsville (40 m downstream; 20 L/s @ 30 m). Zone-derived PRV
   settings (`prv_setting_from_zone`) are available but did not help. 25 PRVs that border a dead pocket of at most
   5 nodes (no source, no other device; stubs where the GIS breaks a main at the valve) become short pipes
   (`prv_stub_max_nodes`): they carry no through-flow, and EPANET could not settle their status. `PRV_00324252` is
   turned round, because it opposed `PRV_00324239` between two areas of one level (`align_opposing_prvs`).
6. **Demand:** 166,803 potable domestic service connections (fire services excluded). Connections ≥ 32 mm are
   non-residential (24,498). Volumes are calibrated to the 2024–25 KPIs: residential 43,680 ML, non-residential
   14,890 ML, losses 6,777 ML (spread per km of main), sourced 65,921 ML = 2,090 L/s.

The build report (`models/goldcoast/goldcoast_build_report.json`) lists every source:
- `adapter_notes`: facility-coded, inferred and bulk sources, and rejected candidates;
- `zone_design_sources`: each zone source with its zone, km of main, ground and head.

## OSM validation

[`validate_osm.py`](validate_osm.py) compares the model's sources with OpenStreetMap covered reservoirs, water towers
and large water tanks (≥ 200 m²). It is **validation only**. OSM is ODbL (share-alike), so its data is downloaded
into the gitignored `data/` folder and only aggregate statistics are printed. No OSM coordinates or levels are
in the model, its outputs or the repository.

Results for the committed model (31 OSM sites after 150 m clustering, 21 of them within 100 m of a modelled main):

- **Locations:** a model source lies within 100 m of 8 of the 21 sites, within 300 m of 11, and within 1 km of 17.
  The facility-coded reservoirs match OSM within 25 m, and the Molendinar dead-end inference within 56 m.
- **Levels:** for the 11 co-located sources, model head − (OSM site ground + 5 m) has a median of +6.7 m.
- **Rule choice:** per zone, "highest trunk node + 5 m" had a median error of 2 m against OSM levels (9 of 14 zones
  within 15 m). The service-standard design heads tried earlier were off by 16–19 m, mostly too low.
- **Coverage:** 98 of 120 model sources are more than 1 km from any OSM site. OSM coverage of Gold Coast
  reservoirs is incomplete, but this also suggests the fragment rule creates more sources than exist.

OSM was used only to *choose* between generic rules, not as input, so the model stays CC BY 4.0.

## Cross-checks: what we know about Gold Coast

| Quantity | Published value | Model | Source |
|---|---|---|---|
| Length of water mains | 3,593 km (GC Potable) | 3,435 km | Qld KPI QG 1.1, 2024–25 |
| Connected properties | 262,607 residential + 19,785 non-residential | 166,803 domestic connections (units share connections) | QG 1.13/1.14 |
| Water sourced | 65,921 ML/yr = 2,090 L/s | 2,090 L/s average day | QG 1.12 |
| Per-capita sourced | 261 L/person/day (693,094 people); 40% of Townsville | 261 | QG 1.24 |
| Residential use | 166 kL/property/yr | — | derived |
| Losses | 6,777 ML/yr (2025), 6,425 ML/yr (2024) | 6,777 ML/yr | QG 1.23 |
| Main length per property | 12.7 m (SEQ utilities 13–19 m) | 20.6 m per connection | derived |
| Minimum service pressure | 220 kPa at the property connection; network pressures 220–900 kPa | checked at 22 m | [City of Gold Coast: water pressure](https://www.goldcoast.qld.gov.au/Services/Water-sewerage/Water-supply/Water-pressure) |

Current results are in [`models/goldcoast/sanity_report.md`](../../models/goldcoast/sanity_report.md).

## Known limitations

- **Most pumps do little.** 28 of 54 are bypassed by open pipe, mostly the other lanes of their own station, so they
  circulate water. The council maps non-return valves on many of these lanes. Closing those lanes was tried: demand
  below 22 m rose from 5% to 6%, with more warnings of pumps that cannot deliver the head (their curves are assumed).
- **Realistic reservoir levels make pressure management the dominant gap.** With levels that match OSM:
  - about 27% of night-time customer demand sees more than 80 m (35% near static);
  - at peak hour, 2.9% (WNTR) and 3.8% (EPANET) of customer demand is below 22 m, and 12% on a design peak day
    (peak day = 1.82 x average day, from the SEQ Design Criteria Gold Coast column);
  - against the Gold Coast column of the SEQ WS&S D&C Code Design Criteria v3.0 (Table 4.1; `[check.design]`):
    18% of demand is below 22 m at design peak hour (4.65 x average day, reservoirs 30% down, design C), 72% sees
    more than the 55 m target maximum at near-static conditions, and 8 of 20 hydrants deliver the 15 L/s design fire
    flow with 12 m residual.

  See [`models/goldcoast/sanity_report.md`](../../models/goldcoast/sanity_report.md).

  The real network handles high hilltop levels with many PRV-reduced sub-zones whose settings are not published.
  The council's own published range is 220–900 kPa, so high pressures exist in reality, but not on this scale.

  Earlier variants with service-standard design heads passed more pressure checks, but OSM showed their levels
  were wrong. Realistic sources were chosen over passing checks.
- **Boosters with generic curves** close at most timesteps in EPANET ("cannot deliver head").
- **Too many zone sources.** The fragment rule adds 102. Published reservoir sites and top water levels (often in
  LGIP/Netserv plans) would replace them directly.
- **Boundary valves vs zone codes.** Which pipe a junction valve closes is a heuristic.
- **No pump curves or PRV settings; non-return valves not modelled.** 9 of 66 pump stations are more than 10 m
  from a main and are not placed.
