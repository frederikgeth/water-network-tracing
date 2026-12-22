# water-network-tracing

**Approximate** EPANET models of Australian drinking-water networks, traced from open GIS data. Each model is
calibrated to published utility statistics and smell-tested against Australian design criteria.

> These are plausible, engineering-smell-tested networks for research and benchmarking. They are **not** the real
> utility models: pressure zones, reservoir levels, pump curves and PRV settings are inferred or assumed.
> Do not use them for operational, design or safety decisions.

| City | Model | Status | Notes |
|---|---|---|---|
| Townsville (Qld) | [`models/townsville/`](models/townsville/) | built | [details, data, assumptions, limitations](cities/townsville/README.md) |
| Gold Coast (Qld) | [`models/goldcoast/`](models/goldcoast/) | experimental | [reservoirs inferred; details and limitations](cities/goldcoast/README.md) |
| Logan (Qld) | [`models/logan/`](models/logan/) | experimental | [zones inferred from the published zone map, reservoir levels from LiDAR; details and limitations](cities/logan/README.md) |

## Download

Ready-to-use models are attached to each [GitHub release](https://github.com/frederikgeth/water-network-tracing/releases)
as one zip per city. Each zip holds the `.inp`, the GeoJSON, the build and sanity reports, the city README and
assumptions, plus `ATTRIBUTION.md` and `LICENSE-DATA`. See [CHANGELOG.md](CHANGELOG.md). To cite, use
[CITATION.cff](CITATION.cff) and keep the data attributions.

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/wntrace fetch townsville   # GIS layers, DEM and reference data into data/townsville/ (all CC BY 4.0)
.venv/bin/wntrace build townsville   # -> models/townsville/townsville.inp (+ GeoJSON, build report)
.venv/bin/wntrace check townsville   # -> models/townsville/sanity_report.md (~5 min)
```

`wntrace all <city>` runs all three. Run commands from the repository root, or pass `--root`.

Outputs per city, in `models/<city>/`:

| File | Content |
|---|---|
| `<city>.inp` | EPANET 2.2 input, SI units (LPS, H-W), projected coordinates with pipe vertices |
| `<city>_nodes.geojson`, `<city>_links.geojson` | The same network for GIS viewing; links carry source asset ids |
| `<city>_build_report.json` | Every count, repair and assumption the build applied |
| `sanity_report.md/.json` | Smell-test results |

## Repository layout

```
src/wntrace/        city-agnostic package
  fetch.py          ArcGIS feature layers (paged), GA 1-second DEM (WCS), reference files
  schema.py         CityInput: the canonical assets an adapter provides
  build.py          Builder: topology repair, junctions, sources, pumps/PRVs, valves, pressure breaks,
                    zone separation, orphan reconnection, components, KPI-calibrated demands
  geom.py, elevation.py, roughness.py
  write.py          .inp and GeoJSON writers (attribution metadata from the city config)
  check.py          sanity checks (structure, snapshots, fire flow, EPANET 24 h)
  optimise.py       optimisation variant of a built model
  structure.py      solver-free structural checks (feedable demand, zones, bypassed devices)
  cli.py            `wntrace fetch|build|check|all <city>`
cities/<city>/
  city.toml         sources, CRS, every build assumption, roughness, patterns, attribution, check references
  adapter.py        maps the utility's GIS fields to CityInput
  README.md         city data sources, method details, cross-checks, limitations
  validate_*.py     optional validation scripts (e.g. Gold Coast vs OpenStreetMap, validation only)
models/<city>/      committed outputs (CC BY 4.0)
data/               downloads (gitignored)
tests/              unit tests, a synthetic toy city, an opt-in Townsville regression test
scripts/explore/    one-off GIS exploration scripts used while developing the Townsville model
```

## Adding a city

1. Create `cities/<city>/city.toml`, starting from [`cities/townsville/city.toml`](cities/townsville/city.toml):
   CRS, `[fetch]` layers, `[build]` assumptions and KPI volumes, `[output]` attribution, `[check]` references.
2. Write `cities/<city>/adapter.py` with `load(city) -> CityInput` (and optionally `hydrants(city)`). It holds the
   utility-specific rules: field names, in-service filters, diameter and date parsing, valve semantics, customers.
3. Run `wntrace all <city>`. Add the city's sources to [ATTRIBUTION.md](ATTRIBUTION.md) and a city README.

Optional builder features, all off by default and set in `[build]`, used by Gold Coast:
- `gap_bridge_tol`: join pipes broken at valves and fittings.
- `gap_bridge_trunk = [tol, min_dn]`: also join mutual-nearest dangling ends of mains of the same diameter (>= min_dn)
  up to `tol` m apart (breaks at reservoir sites and valve chambers).
- `structure_cluster_separate`: source refs kept as sources of their own instead of being merged into a nearby site
  (e.g. an elevated tower beside ground tanks that serve another zone).
- `valve_junction_rule = "zone_minority"`: zone-aware boundary valves (pipes carry a `zone` label).
- Closed valves given with `in_zone=True` (a boundary valve by name, inside one published zone) open only if they cut
  a source off from all but `stranded_source_km` of main, or have both sides joined by open pipe anyway. With
  `starved_area_min_mm` also if they are on a trunk main into an area supplied only through smaller pipes than that.
- `high_system_max_joints`: trunk mains that reach higher than every source supplying them are cut off the lower zone,
  if at most this many small pipes join them; `zone_design_sources` then gives them a source.
- `align_opposing_prvs`: PRVs that join two areas of one level in opposite directions are turned the same way. Solvers
  keep switching such a pair.
- `zone_design_sources`: a source for every unsupplied zone fragment, with `zone_head_rule` setting its level.
- `zone_levels_from_sources`: a zone's fragments take the level of its located reservoir; bulk points without a usable
  zone label take that of the zone they feed (`zone_label_pattern` tells zones from site codes).
- `zone_head_floor`: zone level at least p90 ground + `design_min_pressure`, where one level can serve the zone.
- `losses_iwa = [18, 0.8]`: leakage in proportion to km of main and number of connections (weights of the IWA formula
  for unavoidable losses) instead of km of main only. No city uses it.
- `prv_setting_from_zone`: PRV settings from the downstream zone head.
- `prv_stub_max_nodes`: a PRV bordering a dead pocket (at most this many nodes, no source, no other PRV or pump) becomes
  a short open pipe. Such PRVs carry no through-flow, and EPANET flips their status every trial and never balances.
- Head overrides on adapter sources, including `"zone"` for the zone head.

For GIS that has no valve status or pressure zones (zones must be inferred), also off by default:
- `pump_station_radius`: pump stations drawn with their internal pipework (manifolds, pump branches) are replaced by
  one pump between the station's outside connections. Suction is the connection group with the lowest surrounding
  terrain (`station_orient_dist`, `station_orient_q`, `station_suction_dz`).
- `pump_orient_dist`: inline boosters pump towards the higher terrain within this network distance.
- `infer_band_zones`: pressure zones inferred from reservoirs, boosters, PRVs and terrain.
  - Each node goes to the nearest supply whose head keeps it within `band_pmin`–`band_pmax`.
  - Booster and PRV zones take only what earlier zones cannot serve, plus inlet-zone nodes below
    `band_pmin_comfort`, reaching them across at most `band_device_reach` m of main.
  - Reservoir outlets and device supply paths are locked to their zone. Pockets cut off from their own supply join
    the neighbouring zone that reaches them.
  - Pipes between zones are closed.
  - `band_anchor_valves`: boundaries are moved node by node onto pipes carrying a real valve (`CityInput.valves`) and
    off pipes carrying a flow meter (`CityInput.meters`). Moved nodes stay within the band ± `band_anchor_slack`.
- `pump_zone_peak_factor`: booster design flow = factor × base demand of its inferred zone.
- `band_relax_reservoirs` (with `band_relax_reach`): reservoir zones may take out-of-band nodes of other zones that
  they serve better, crossing up to that length of another reservoir zone's in-band main (those nodes move too, if
  they stay in band). Booster zones may then also take out-of-band nodes stranded in any reservoir zone.
- `band_device_inlet`: pin a device's inlet zone by supply id (for documented assumptions).
- `band_supply_hints`: pipes may carry `supply_hint`, the source refs allowed to supply them (e.g. from a published
  reservoir-zone map). A zone takes a hinted node only if its root reservoir (a device zone's: through its inlet
  zones) is one of them; leftover nodes join a compatible neighbouring zone first.
- Boosters left without a zone of their own are closed (reported as `pumps_closed_without_zone`).
- Consistency options (Logan), all off by default:
  - `band_lock_supply_paths`: a device's supply path (its inlet back to its zone's supply) is taken into the inlet zone
    even where another zone reached it first; released nodes on that path never rejoin the device's own zone, and a
    device whose inlet ends up in another zone is fed from that zone (`device_inlet_zone_changed`).
  - `band_close_station_hubs`: the manifold pipes that join a replaced pump station's connections may be zone
    boundaries (otherwise a station could join two zones).
  - `band_prv_trunk_dn` / `band_prv_trunk_flag`: a PRV zone never takes a node on a trunk main (a pipe of at least
    this diameter, or one the adapter flags `trunk`), unless the PRV sits on a trunk main itself: the trunk carries
    its inlet zone's supply past PRVs on branches.
  - `band_close_idle`: reservoirs left without a zone are closed, and so are PRVs between zoned nodes that have no zone
    of their own or were never seeded (with the default setting they link two zones or hunt inside one);
    reported as `sources_and_prvs_closed_without_zone`.
- `reconnect_directional`: the orphan check follows PRVs, pumps and check valves in their direction only, and reopens
  the largest closed pipe first.
- `band_device_settings`: PRV settings and booster heads from the zone each device supplies.
  - Target head = the zone's high customer ground (`band_setting_q`) + `band_setting_pmin`, capped at its lowest
    customer ground + `band_pmax`.
  - Booster head = target − inlet zone head + `pump_headloss_margin` (at least `pump_min_head`).
- `booster_pressure_control`: a booster also gets an outlet PRV at the target head, approximating a variable-speed
  booster that holds a set outlet pressure.
- `fetch.bbox`: limit ArcGIS downloads to a lon/lat box.
- `flip_devices_into_dead_pockets`: a PRV or pump pointing out of a pocket that no source can reach (the pocket's only
  links to the network are outbound devices) is reversed, so it feeds the pocket.
- `[fetch] layers` entries may be tables `{service, layer, base, server, where, order, params, bbox}` to download
  from other ArcGIS servers (e.g. cadastre or ABS MapServers) with a filter and extra query parameters.

The build stops with an error if any demand is left that no source can reach through open pipes and devices in their
direction: such a model has no hydraulic solution, although EPANET runs it with warnings. Pipe fragments kept on
purpose with `keep_only_sourced_components = false` do not stop it; those with demand are listed in the build report
(`unsourced_fragments_with_demand`).

`wntrace check` starts with structural checks that need no solver (`wntrace.structure`): demand no reservoir can feed,
zones without a reservoir and the devices feeding them, devices bypassed by open pipes, pumps whose static lift exceeds
their shutoff head (only pumps between two zones with reservoirs can be assessed), and very short or parallel pipes. Rows marked INFO describe the model for optimisation use and are
not pass/fail criteria. The full lists are in `sanity_report.json` under `structural_checks`.

After the EPANET run it also explains low pressures (`wntrace.lowpressure`; lists under `low_pressure_diagnosis`):
- **Cause** of each customer junction below 0 m or below `p_min_service` at some hour: `source_too_low` (not enough head
  even without flow, with pumps at shutoff head and PRVs open; a lower bound), `prv_setting`, or `head_loss`.
- **Bottlenecks:** runs of pipes over the head loss limit (`hl_limits` in `[check]`, default 5 m/km below DN200 and
  3 m/km from DN200, SEQ Design Criteria v3.0) or `v_max_design` at the peak hour, along the path that supplies
  low-pressure customers. Score = head lost beyond the limit x low-pressure demand behind it.

### Optimisation variant

With an `[opt]` table in `city.toml`, `wntrace build` also writes `<city>_opt.inp`: the same network prepared for use as
an optimisation test case, where every device should carry a decision and every head should be determined
(`wntrace.optimise`). The base model is not affected. Each change is listed in `<city>_opt_report.json`:
- devices and source links that are always closed are removed;
- pumps and PRVs whose ends are also joined by at most `bypass_max_m` of open pipe are removed. With a longer loop, a PRV
  becomes an open pipe and a pump stays, as it does raise the pressure around it. `keep_devices` lists ids that these
  steps leave in;
- of pipes drawn twice along the same line, the widest stays; open pipes shorter than `short_pipe_m` are contracted to
  one node, within `short_pipe_span_m`;
- dead-end pipes of at most `fold_dead_end_mm` are folded into the node they hang from, with their demand;
- leakage of junctions without customers moves to the nearest customer junction along open pipe
  (`leakage_to_customers`), so that fewer junctions carry demand. It does not cross pumps, PRVs or closed pipes. On a long main without
  customers it can move far (Townsville: up to 11.8 km; median 23 m);
- with `simplify_demandless`, junctions without demand go where no other head or flow changes: dead ends, and junctions
  between two pipes, which become one pipe with their total length and the roughness that gives the same head loss.
  Sources that serve no demand go too. This matters for solvers with tight tolerances: pipes without flow have no
  head loss slope, and heads behind an unused source are undetermined. Use it whenever `leakage_to_customers` is on;
- customerless dead ends of at most `stub_max_nodes` nodes behind a single device are removed with the device, and two
  devices in series with only such a stub between them become one. A booster with an outlet PRV becomes the booster.

With `[opt.devices]`, pumps and PRVs get sizes that follow from the zones they join (`size_devices`): a pump carries
`peak_factor` × the demand behind it and lifts it from its lowest suction level to 27 m above the zone's high customers,
or to the zone's highest reservoir; curves have three points. PRV settings follow from the zone they feed; a PRV
between two zones with reservoirs that never reduces becomes a closed or open pipe. With
`[opt.energy]` the file gets a pump efficiency curve, a price and a time-of-use tariff in `[ENERGY]`. **All of these are
assumptions**, documented in `city.toml`: use them to compare methods, not to conclude anything about the real pumps.
WNTR's own simulator does not support efficiency curves; EPANET does.

With `[opt.tanks]`, service reservoirs become tanks, so the hours are coupled and pumping can be scheduled. Treatment
plants and bulk supply points stay fixed heads. Each tank is filled by its own pump `FILL_<id>`, with level controls, from
a synthetic reservoir `BULK_<id>` beside it, all at one level: the transfer mains are not in the public data. Logan's tanks have their LiDAR
footprint; the others hold one day of mean outflow. On Gold Coast most tanks stand in for inferred zone sources, not
for tanks known to exist. The report lists every tank with its size and where it came from. Without `[opt.tanks]` the
sources stay fixed heads.

With `[opt.demand]`, junctions that fall below `min_pressure` (15 m, plus a margin) at some hour of the average day hand
their demand to the nearest junctions that have enough, so that a minimum-pressure constraint can be met. Total demand
stays the same, but the place of the moved part does not: the report lists every move. Junctions left without demand
can still be below 0 m, so apply a pressure constraint only to junctions with demand. The base models are not repaired
this way; `<city>_low_pressure.csv` lists their customer junctions below 0 m, with the hours.

The base build report lists every zone without a reservoir with the devices feeding it (`zones_without_reservoir`), as
its head is undetermined when they all close.

Optional utility design check, `[check.design]` (off unless the table is present):
- a peak-hour scenario at `ph_ad` × average day (`ph_ad_nr` for non-residential), with losses not peaked;
- reservoirs lowered to minimum operating level: by `reservoir_drawdown_fraction` × water depth (head − ground from
  the build report; `reservoir_depth_override` for elevated tanks), or by a fixed `reservoir_drawdown`;
- design Hazen-Williams C by diameter (`hw_c_by_max_dn`);
- the share of demand above a target maximum (`p_target_max`);
- a design fire flow (`fire_flow`) split over up to `fire_hydrants` hydrants within `fire_hydrant_spacing`, on a
  `fire_background` × peak-hour background.

## Tests

```bash
.venv/bin/pytest                                              # unit tests + synthetic toy city
WNTRACE_REGRESSION=1 .venv/bin/pytest tests/test_regression_townsville.py   # byte-identical Townsville rebuild
```

## Licence

- **Code** (`src/`, `cities/*/adapter.py`, `tests/`, `scripts/` and other software files): [MIT](LICENSE). The MIT
  licence does not cover the model and data outputs.
- **Model and data outputs** (`models/`): [CC BY 4.0](LICENSE-DATA). They are adapted from openly licensed sources,
  so when you share them, keep the attributions in [ATTRIBUTION.md](ATTRIBUTION.md). Each city's credit line is
  also written into its `.inp` `[TITLE]` and into the GeoJSON outputs (`attribution`, `license`).

## EPANET on Apple Silicon

The EPANET library bundled in the WNTR 1.5.0 wheel has an invalid code signature, and macOS kills Python when it is
loaded (exit 137). Re-sign both libraries ad hoc after every (re)install of WNTR:

```bash
codesign --force --sign - .venv/lib/python3.14/site-packages/wntr/epanet/libepanet/darwin-arm/libepanet2.dylib
codesign --force --sign - .venv/lib/python3.14/site-packages/wntr/epanet/libepanet/darwin-arm/libepanetmsx.dylib
```

Without that, `wntrace check --no-epanet <city>` still runs every WNTR-solver check.
