# Changelog

## Unreleased

- Optimisation variants of all cities: each tank is filled from its own supply point `BULK_<id>` beside it, in place of one
  `BULK_SUPPLY` for all. The points have the level it had, so flows and pressures are unchanged, and maps no longer show
  fill pumps as straight lines across the city (up to 66 km in Townsville).
- Optimisation variants of all cities: junctions without demand are removed where no other head or flow changes, and
  sources that serve no demand go (`simplify_demandless`). Nodes: Gold Coast 71,848 to 47,512, Logan 86,948 to 58,841,
  Townsville 23,221 to 19,450. Total demand is unchanged; customers' pressures match within 7 mm at the first hour, and
  within 0.2 m over 72 h (Gold Coast 1.4 m). As a nonlinear program with fixed controls (Tellegen, NC), Townsville and
  Logan solve about six and seven times faster, and Gold Coast, which did not finish in 10 minutes, in about 30 s. The
  base models are unchanged.
- Optimisation variants of all cities (#12): dead-end pipes of 40 mm or less are folded into the node they hang from
  (`fold_dead_end_mm`), and leakage of junctions without customers moves to the nearest customer junction
  (`leakage_to_customers`). Junctions with demand: Gold Coast 69,502 to 42,202, Logan 85,986 to 54,759, Townsville
  22,729 to 17,639. Total demand is unchanged, and no customer's lowest pressure in 72 h moves by more than 0.5 m. The
  base models are unchanged. New option `losses_iwa` weights leakage by connections; no city uses it.
- Gold Coast: the main causes of low pressure behind real supplies are repaired (#12). Two high zones that hung off low
  ones through three small pipes are separated and get a source (`high_system_max_joints`); a trunk valve that left 23 km
  of main on one DN50 pipe is opened (`starved_area_min_mm`); two PRVs that opposed each other point the same way
  (`align_opposing_prvs`), which lets bulk point `B762535` have the level of its zone (23 to 71 m). Demand below 0 m
  falls from 3.8% to 0.8%, below 22 m from 8.0% to 3.9%; above 80 m rises from 24.0% to 25.5%. `_opt` gets a
  `damp_limit`. Townsville and Logan are unchanged.
- Gold Coast: one level per pressure zone (`zone_levels_from_sources`, `zone_head_floor`, #12). Cut-off parts of a zone take
  the level of its located reservoir, merged bulk supply points that of the zone they feed, and zones one level
  can serve lie no lower than 22 m of pressure needs. Demand below 22 m falls from 10.8% to 8.0%, below 0 m from 3.9%
  to 3.8%, above 80 m from 28.6% to 24.0%. Townsville and Logan are unchanged.
- Gold Coast: Seqwater-owned pipes within 60 m of a bulk supply point are now in the model (`bulk_pipe_radius`, #12). The
  council marks them out of service because they are not its own, so they were dropped, which cut council mains
  off at supply points.
- Gold Coast: `RESERVOIR ZONE` valves inside one mapped zone are no longer all taken as closed (`in_zone_valve_uses`, #12).
  60 of 175 are opened: they cut a supply point off, or separate nothing. Demand below 0 m falls from 10.2% to 3.9%,
  below 22 m from 17.3% to 10.8%; above 80 m stays at 28.6%. Townsville and Logan are unchanged.
- `wntrace check` explains low pressures (`wntrace.lowpressure`, #12): demand below 0 m and below the minimum service
  pressure split into source too low, PRV setting and head loss, per zone, and the bottlenecks that supply it, ranked.
  `<city>_low_pressure.csv` gains a `cause` column. Gold Coast: 9.5 of the 10.2% of demand below 0 m is head loss, not
  high ground. All models are unchanged.
- Optimisation variant (#4): with an `[opt]` table, `wntrace build` also writes `<city>_opt.inp`, without always-closed,
  locally bypassed and dead-end devices, duplicate pipes and pipes under 1 m. Pumps get three-point
  curves and PRVs settings from the zones they join, with assumed efficiencies and a time-of-use tariff. Service
  reservoirs become tanks with fill pumps and level controls. Demand of junctions
  below 15 m moves to the nearest that have enough. Pressures stay about as in the base model. The base build report now lists the zones
  without a reservoir and the devices feeding them; the base models are unchanged.
- `wntrace check` starts with structural checks that need no solver (`wntrace.structure`, #4): demand no reservoir can
  feed, zones without a reservoir, devices bypassed by open pipes, pumps whose static lift exceeds their shutoff head,
  and very short or parallel pipes. The committed sanity reports gain these rows; all models are unchanged.
- The build stops with an error if any demand is left that no source can reach.
- Townsville and Gold Coast: `flip_devices_into_dead_pockets = true` (#4). 3 and 11 devices pointed out of pockets
  that no source reaches; two pockets in each city carried demand, so the hydraulic equations had no solution.
  EPANET's `Node X disconnected` and `System disconnected` warnings are gone (warnings 247 -> 120 and 309 -> 140);
  pressure checks are unchanged.
- `band_close_idle` no longer clears `cv` on the reservoirs it closes: that worked around the writer bug fixed
  below. Logan, Gold Coast and Townsville rebuild byte-identical.
- Fix: the `[PIPES]` writer wrote a closed pipe that carries a check valve as `CV`, i.e. open. The links of
  inactive sources (closed, outflow-only) are now written `Closed`. Townsville: `L_WTP_DWTP` and `L_RES_RES28`
  become `Closed`; hydraulics unchanged, since both reservoirs sit ~50 m below the network head and the check
  valve already kept them shut (sanity report: EPANET warnings 246 -> 247, trunk length > 5 m/km 0.19% -> 0.18%,
  every verdict the same). The rebuilt build report also gains the `reservoirs` section, which earlier code adds
  but the committed report did not yet have. Gold Coast and Logan rebuild byte-identical (Logan already cleared
  `cv` on closed reservoirs).
- Logan: pressure checks. The inferred zones now follow Logan's published reservoir-zone map and the reservoirs sit
  at their LiDAR-measured levels. Avg-day peak hour below 22 m 14.3% -> 0.5%, design peak day 32.0% -> 3.6%,
  near-static above 80 m 40.6% -> 24.9% (still FAIL; see cities/logan/README.md); 17 of 18 checks pass. 95% of
  customer demand is now fed from a reservoir its published zone is named after (46% before). What changed and why:
  - a synthetic pump-station manifold pipe joined Springwood LL and Mt Warren: the oversized inferred Mt Warren zone
    (39% of demand vs 15% published) was in fact fed from Springwood LL (`band_close_station_hubs`);
  - PRVs whose supply path crossed other zones lost their inlet and fed nothing (zones fed through a reopened DN100);
    supply paths are now kept (`band_lock_supply_paths`), and the orphan check follows device direction
    (`reconnect_directional`);
  - PRVs without a zone kept the 40 m default setting between zones or hunted inside one (`band_close_idle`); closed
    PRVs were not written to the .inp at all (writer fix);
  - Illaweena Reservoir 3's DN600 outlet is broken 4.8 m from its main into Logan (`gap_bridge_trunk`), and the
    Illaweena zone maps to it alone, not to Seqwater's Karawatha bulk reservoir beside it;
  - Springwood Low 1 (35 ML) is partly buried: the LiDAR script now finds low-profile tanks (TWL 104.65 m; the
    fallback was 112.9 m); Springwood Elevated keeps its own source; Springwood HL maps to the High tanks;
  - PRV zones no longer take nodes on published trunk mains (`band_prv_trunk_flag`), which cut the Springwood LL
    feeders and left the zone's far end on DN150s;
  - `use_lidar_levels` and `band_supply_hints` are on.
  Townsville and Gold Coast rebuild byte-identical.
- `band_supply_hints`: published zone maps can limit which reservoir supplies a pipe in the band-zone inference.
  Tried for Logan (reservoir zone of each DMA mapped to reservoirs) and left off there: pump-fed zones are not yet
  grown from their pumps, so peak-hour pressures got worse.
- Logan: reservoir tank heights measured from Queensland LiDAR point clouds (`cities/logan/tank_heights_lidar.py`,
  `models/logan/tank_heights_lidar.json`); optional `use_lidar_levels` (off: with measured levels the inferred zones
  give much worse peak-hour pressures). The model itself is unchanged.
- `[fetch] extra_dems`: Geoscience Australia WCS DEMs fetched in tiles and mosaicked (e.g. `DEM_LiDAR_5m_2025`).
- New city: **Logan** (experimental), from Logan City Council's open water GIS (CC BY 3.0 AU), with customers on
  Queensland cadastral lots weighted by ABS 2021 mesh-block dwellings.
- `flip_devices_into_dead_pockets`: PRVs and pumps pointing out of an unsupplied pocket are reversed (they left WNTR
  with a singular matrix).
- `[fetch] layers` table form: per-layer server, base URL, `where` filter, sort field and query parameters.
- `prv_stub_max_nodes`: PRVs bordering a dead pocket (no source, no other device) become short open pipes; they
  made EPANET's PRV status logic hunt and leave every timestep unbalanced.
- Gold Coast: utility design check (`[check.design]`, SEQ Design Criteria v3.0 Table 4.1 Gold Coast column) and
  design peak-day factor 1.82 (was a generic 1.875); the fresh download matches v0.2 feature counts exactly.
- Gold Coast: measured SEQREUS Gold Coast residential diurnal pattern (peak 1.96 x average day, was 1.55) and
  `prv_stub_max_nodes = 5` (25 stub PRVs become pipes). EPANET now balances at all 25 steps (v0.2: 2 unbalanced);
  avg-day peak hour below 22 m 13.9% -> 16.2% because of the sharper peak.
- Fix: the EPANET check writes its temporary files to a short system temp folder (EPANET fails on paths over
  ~255 characters).
- Fix: the ArcGIS downloader checks the server's feature count, retries empty or failed pages, and raises on a
  short download (a transient empty page could silently truncate a layer).
- Builder options for GIS without valve status or pressure zones:
  - pump-station pipework replacement (`pump_station_radius`);
  - far-terrain booster orientation (`pump_orient_dist`);
  - pressure-band zone inference (`infer_band_zones`);
  - booster sizing by zone demand (`pump_zone_peak_factor`).
- `fetch.bbox` limits ArcGIS downloads to a bounding box.
- `band_anchor_valves`: inferred zone boundaries are moved onto pipes with real valves and off pipes with flow
  meters (new optional `CityInput.valves` and `CityInput.meters`).
- `band_device_settings` (PRV settings and booster heads from inferred zones) and `booster_pressure_control`
  (outlet PRV approximating variable-speed boosters).
- Customers may carry a weight `w`; a demand class's volume is shared in proportion to it (e.g. non-residential by
  service size). Default 1, so existing builds are unchanged.
- Zone inference: `band_relax_reservoirs` / `band_relax_reach`, `band_device_inlet`, closing boosters without a
  zone (booster comfort pass runs before the reservoir pass, so boosters keep their marginal ground); fix: the run-length limit on crossing other zones now restarts on a zone's own nodes.
- `[check.design]` `reservoir_drawdown_fraction`: minimum operating level as a fraction of each reservoir's depth
  (the build report now lists reservoir heads and grounds).
- Optional `[check.design]` utility design scenario: design peak hour with reservoirs at minimum operating level and
  design C, target maximum pressure, and multi-hydrant design fire flow.
- The node GeoJSON carries the inferred zone (`zone`) when zones are inferred.

## v0.2 (2026-12-01)

**Models** (CC BY 4.0, attached to the release as zip files; see [ATTRIBUTION.md](ATTRIBUTION.md)):

- **Townsville (Qld):** unchanged from v0.1. 24,208 junctions, 2,765 km, KPI-calibrated demand.
  - Passes 15 of 19 smell tests.
  - FAIL: about 5% of peak demand below 22 m, 22% of demand above 80 m near static, and the matching EPANET row.
  - WARN: design peak day (7.6% of demand below 22 m).
- **Gold Coast (Qld), experimental:** 93,747 junctions, 3,435 km, KPI-calibrated demand.
  - Reservoirs are not published, so source locations and levels are inferred; the level rule was checked against
    OpenStreetMap (validation only).
  - Fails the pressure smell tests (about 28–32% of demand above 80 m at night, 14–16% below 22 m at peak).
  - Usable for topology, demand, asset and solver-benchmark studies, not for pressure-dependent studies.

**Software:**

- Restructured into the `wntrace` package with a `wntrace fetch|build|check|all <city>` CLI. Each city is a
  `city.toml` plus an `adapter.py`; the Townsville build is byte-identical to v0.1.
- Optional builder features for zone-coded GIS:
  - gap bridging;
  - zone-aware boundary valves;
  - zone design sources and zone head rules;
  - source head overrides;
  - zone-derived PRV settings.
- Sanity checks are generic, take per-city references, record non-converging scenarios as FAIL, and include an
  EPANET balance check.
- Fix: the ArcGIS downloader stopped early on services that cap pages below 2,000 features.
- Tests (unit tests, a synthetic toy city, opt-in Townsville regression) and GitHub Actions CI.

## v0.1 (2026-12-01)

- First Townsville model traced from Townsville City Council GIS, with MIT (code) and CC BY 4.0 (models) licences.
