# water-network-tracing

An **approximate** EPANET model of the Townsville (Qld) drinking-water network, traced from public CC BY 4.0 GIS
data and checked against published statistics and Australian design criteria.

> This is a plausible, engineering-smell-tested network for research and benchmarking. It is **not** the real
> Townsville network model: pressure zones, reservoir levels, pump curves and PRV settings are inferred or assumed.
> Do not use it for operational, design or safety decisions.

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/download_inputs.py   # ~280 MB of GIS, DEM and reference data (all CC BY 4.0)
.venv/bin/python scripts/build_inp.py         # -> models/townsville.inp (+ GeoJSON, build report)
.venv/bin/python scripts/sanity_checks.py     # -> models/sanity_report.md (takes ~5 min)
```

Outputs in `models/`:

| File | Content |
|---|---|
| `townsville.inp` | EPANET 2.2 input, SI units (LPS, H-W), coordinates EPSG:7855 (GDA2020 / MGA55) with pipe vertices |
| `townsville_nodes.geojson`, `townsville_links.geojson` | Same network for GIS viewing; links carry `asset_number`/`globalid` back to the source GIS |
| `townsville_build_report.json` | Every count, repair and assumption the build applied |
| `sanity_report.md/.json` | Smell-test results (see below) |

## Licence

- **Code** (`scripts/` and any other software files): [MIT](LICENSE). The MIT licence does not cover the model and data outputs.
- **Model and data outputs** (`models/`): [CC BY 4.0](LICENSE-DATA). They are adapted from CC BY 4.0 sources, so
  when you share them, keep the attributions in [ATTRIBUTION.md](ATTRIBUTION.md). The short credit line is:

  > Townsville water network model (water-network-tracing), CC BY 4.0. Contains data © Townsville City Council
  > (CC BY 4.0); © Commonwealth of Australia (Geoscience Australia) 2024 (CC BY 4.0); © State of Queensland
  > (Department of Local Government, Water and Volunteers) (CC BY 4.0). Modified from the originals. Not endorsed by
  > any of these organisations.

The same credit line is written into the `.inp` `[TITLE]` and into the GeoJSON outputs (`attribution`, `license`).

## Data sources

| Data | Publisher | Licence | Use |
|---|---|---|---|
| [Water asset GIS](https://data-tsvcitycouncil.opendata.arcgis.com/search?tags=Water) (mains, structures, regulators, valves, meters, hydrants) | Townsville City Council | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Network geometry and attributes |
| [DEM SRTM 1 Second 2024](https://services.ga.gov.au/gis/rest/services/DEM_SRTM_1Second_2024/MapServer) (~30 m, bare earth) | Geoscience Australia | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Junction and reservoir elevations |
| [Qld water and sewerage service provider KPI data 2015–2025](https://www.data.qld.gov.au/dataset/water-and-sewerage-service-provider-qld-key-performance-indicator-data) | State of Queensland | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Demand calibration and cross-checks |
| [Townsville water consumption](https://data.gov.au/data/dataset/tcc-water-consumption) (quarterly) | Townsville City Council | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Seasonality and connection counts |

Not used: the Queensland Government elevation service (QldDem). It looks open but is licensed **CC BY-NC**.
The council's 1 m LiDAR (CC BY 4.0) sits behind an interactive download tool. Adding it would improve elevations.

## How the model is built (`scripts/build_inp.py`)

1. **Pipes:** in-service mains, including "WATER CONDUITS" (mostly 32–50 mm rider mains). Excluded: 3,295 not-in-use
   pipes and scour pipes.
2. **Topology:** endpoints snapped at 1 cm (the GIS is already well noded). Dangling ends within 0.5 m of another pipe
   are split into it (368 T-junction repairs). Pipes that cross without a shared vertex stay unconnected.
   The 37 ring pipes (same start and end node, which EPANET rejects) are split at a middle vertex.
3. **Diameters:** nominal mm from `PIPE_SIZE`; "1000+" becomes 1050. The 142 unknown sizes inherit the largest
   adjacent known diameter.
4. **Roughness:** Hazen-Williams C from material and age, e.g. PVC 145, AC 130 − 0.3/yr (≥100), unlined CI
   120 − 0.6/yr (≥70). `CONST_DATE` placeholder years (1920/1950/1970) are treated as unknown (age 40).
5. **Elevations:** bilinear sample of the GA DEM at every node.
6. **Sources:** service reservoirs and tanks are clustered into 43 sites (150 m). Each becomes a fixed-head EPANET
   reservoir at the highest DEM ground of the site **+ 5 m**. Gravity treatment plants get ground + 3 m. Each source
   connects through a **check valve**, so it supplies only: no filling or inter-reservoir circulation in snapshots.
   The pumped plant (Douglas WTP) and its clear-water tank are kept but closed, and its delivery pumps start Closed.
7. **Pumps (23) and PRVs (55):** inserted at their GIS points by splitting the pipe.
   - Pump direction: away from a treatment plant, otherwise from lower to higher terrain.
   - Pump curves: assumed single-point, 150 L/s @ 50 m near plants and 20 L/s @ 30 m for boosters.
   - PRVs: set to 40 m downstream pressure, oriented along the flow of a pre-solve with all PRVs open.
8. **Normally closed valves (225 placed):** close the pipe they sit on. When a valve sits at a junction, the smallest
   incident pipe is closed. Afterwards, any pocket cut off from every source by closed pipes gets its connecting pipe
   reopened (55 pipes, none of them inferred zone boundaries).
9. **Pressure breaks:** at gravity treatment plants, the pipe towards any higher source is closed
   (raw water arrives at atmospheric pressure). This separates the Paluma/Crystal Creek raw-water side from the city.
10. **Inferred zone boundaries (23 pipes closed):** two sources whose heads differ by more than 60 m must not share an
    open path. One pipe on that path is closed where the ground is mid-way between the high zone's 80 m static
    limit and the low zone's 22 m minimum. These are *inferred*, not from the GIS.
11. **Components:** only those containing a source are kept. The Haughton raw-water pipeline and small orphans
    (46 km) are dropped.
12. **Demands:** calibrated to Townsville WSA 2024–25 KPIs (see next section), as three EPANET demand categories:
    - `RES`: 73,770 meters ≤ 25 mm share 26,236 ML/yr, `DIURNAL` pattern.
    - `NR`: 2,820 meters ≥ 32 mm share 11,665 ML/yr, `NONRES` business-hours pattern.
    - Unbilled authorised use (sourced − billed − losses ≈ 6.9 GL/yr): added pro rata to customers.
    - `LOSS`: 4,394 ML/yr of losses spread uniformly per metre of main, `FLAT` pattern.
    - Each meter is allocated to the two end nodes of its nearest main, split by position along the main.

All tunables are in `CONFIG` at the top of `build_inp.py`.

## Cross-checks: what we know about Townsville

| Quantity | Published value | Model | Source |
|---|---|---|---|
| Length of water mains | 2,641 km (Townsville WSA; 2,782 km all schemes) | 2,765 km incl. rider mains | Qld KPI QG 1.1, 2024–25 |
| Connected properties | 84,840 residential + 5,002 non-residential | 76,590 meters (multi-unit properties share meters) | QG 1.13/1.14 |
| Metered connections | 79,591 | 76,590 | TCC consumption data, Q4 2025/26 |
| Water sourced | 49,155 ML/yr = 1,559 L/s | 1,559 L/s average day | QG 1.12 |
| Billed residential / non-residential | 26,236 / 11,665 ML/yr | calibrated to these | QG 1.17a/1.18a |
| Residential use | 309 kL/property/yr; about 2× SEQ utilities (131–173) | — | derived from KPIs |
| Per-capita sourced | 660 L/person/day (204,104 people) | 660 | QG 1.24 |
| Design average-day demand | 600 L/EP/day (planning scheme SC6.4) or 660 L/EP/day (CTM code) | 660 | quoted in TCC development network reports |
| Peak day / average day (design) | 1.875; peak hour / average day 4.8 (development scale) | tested ×1.875 | same |
| Seasonality (quarterly max/mean) | 1.08–1.17 (2021–25) | — | TCC consumption data |
| Real + apparent losses | 2.7–6.1 GL/yr (2023–24) | 4.4 GL/yr | QG 1.23 |

For comparison, other large Queensland providers have 13–19 m of main per property in SEQ and 27–31 m in regional
cities. Townsville's 31 m per property is typical of a regional city. Source: Qld KPI data.

## Design criteria used as smell tests

| Criterion | Value | Source |
|---|---|---|
| Minimum service pressure | 22 m (220 kPa at the meter, 30 L/min) | TCC Water Services Customer Service Standard 2025–2030; LGIP/planning reports |
| Maximum static pressure | 80 m | common Qld limit in WSA 03 supplements |
| Max pipe velocity | 2.5 m/s (2.0 in some Qld codes) | Townsville developer network analyses; Livingstone Shire |
| Trunk head-loss gradient | ≤ 5 m/km | rule of thumb |
| Residential fire flow | 15 L/s for 2 h with ≥ 12 m residual | Qld council codes (Livingstone, Douglas) |
| Reticulation | DN100 minimum in streets; rider mains DN50 | WSA 03 practice; matches GIS (DN100 = 41% of length) |

Current results are in [`models/sanity_report.md`](models/sanity_report.md).

## Known limitations

- **Pressure zones are inferred.** The GIS records 230 normally-closed valves but clearly not every zone boundary.
  The 23 inferred closures are plausible, not real. Remaining smells (see `models/sanity_report.md`):
  - 5.3% of customer demand sits below 22 m at the average-day peak hour (7.4% on a design peak day), mostly on
    hills above their supply reservoir's DEM-derived level.
  - 22% sits above 80 m when the network is near static. At realistic night demand this falls to 2.5%.
- **Reservoir levels come from a 30 m DEM + 5 m.** The DEM smooths hilltops, so hilltop reservoirs are probably
  low. Real top water levels would help most (often published in LGIP / Netserv plans).
- **Snapshot model.** Fixed-head reservoirs with check valves are right for steady-state checks. For extended-period
  simulation, convert them to tanks with real volumes and add inlet controls and pump schedules.
- **Pump curves and PRV settings are generic.**
- **EPANET warnings to expect:** some booster pumps close because the assumed curves cannot deliver the head, and two
  zero-demand nodes sit beyond a pump that never runs.

### EPANET on Apple Silicon

The EPANET library bundled in the WNTR 1.5.0 wheel has an invalid code signature, and macOS kills Python when it is
loaded (exit 137). Re-sign both libraries ad hoc after every (re)install of WNTR:

```bash
codesign --force --sign - .venv/lib/python3.14/site-packages/wntr/epanet/libepanet/darwin-arm/libepanet2.dylib
codesign --force --sign - .venv/lib/python3.14/site-packages/wntr/epanet/libepanet/darwin-arm/libepanetmsx.dylib
```

Without that, `sanity_checks.py` still runs every WNTR-solver check and marks the EPANET row as not run.
