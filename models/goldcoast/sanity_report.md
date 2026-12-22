# Gold Coast model - sanity report

Smell tests, not validation. Criteria and sources: see README.md and cities/goldcoast/city.toml.

| Check | Model | Verdict |
|---|---|---|
| Mains length vs KPI (3,593 km) | 3435.0 km | PASS |
| Main length per customer (KPI ~13 m/property; range 10-30) | 20.6 m | PASS |
| Average-day demand vs sourced (2,090 L/s) | 2090.3 L/s | PASS |
| Demand per capita (KPI 261 L/p/d) | 261 L/p/d | PASS |
| Share of length < DN100 (rider mains) | 0.6% | PASS |
| Dead-end junction share | 10.8% | PASS |
| Demand that no reservoir can feed | 0 L/s, 0 unreachable pockets | PASS |
| Zones without reservoir or demand, over 2 nodes (head undetermined) | 0 | PASS |
| Zones fed only through pumps or PRVs (head undetermined if these close) | 54 of 171, 975 nodes, 18.7 L/s | INFO |
| Devices bypassed by open pipes | 29 of 54 pumps, 12 of 144 PRVs | INFO |
| Pumps whose static lift exceeds their shutoff head (assessed: pumps between two zones with reservoirs) | 3 of 8 assessed, 54 open (PU_MU1, PU_W7, PU_SS6) | INFO |
| Pipes under 1 m; node pairs joined by parallel pipes | 22051 of 98630; 229 | INFO |
| Near-static pressure > 80 m (share of customer demand) | 32.3% | FAIL |
| Avg-day peak hour: demand below 22 m | 9.7% | FAIL |
| Avg-day peak hour: median customer pressure | 57.8 m | PASS |
| Avg-day peak hour: pipe length with v > 2.5 m/s | 0.08% | PASS |
| Avg-day peak hour: trunk length with > 5 m/km | 1.1% | PASS |
| Avg-day peak hour: reservoir gross inflow (circulation artefact) | 0.0 L/s vs net 4106.7 | PASS |
| Design peak day x peak hour: demand below 22 m | 19.2% | FAIL |
| GC design: PH = 4.65x AD, reservoirs -30% of depth, design C: demand below 22 m | 25.0% | FAIL |
| Near-static pressure > 55 m (target maximum) | 66.2% | WARN |
| GC design: fire flow 15 L/s from up to 1 hydrants, 2/3 PH background, residual >= 12 m | 8/20 hydrants | FAIL |
| EPANET 2.2 runs 24 h extended period | 25 steps, warnings 137 | PASS |
| EPANET: hydraulically balanced at every step | 0 unbalanced steps | PASS |
| EPANET: peak-hour demand below 22 m | 10.6% | FAIL |
| EPANET vs WNTR: peak-hour demand below 22 m | 10.6% vs 9.7% | PASS |
| EPANET 24 h: demand ever below 0 m, by cause | 3.9%: source too low 0.2%, PRV setting 0.6%, head loss 3.2% | INFO |
| EPANET 24 h: demand ever below 22 m, by cause | 10.8%: source too low 3.2%, PRV setting 1.1%, head loss 6.4% | INFO |
| Worst bottleneck (pipes over the head loss or velocity limit that supply low-pressure demand) | P85978: DN50-200, 1787 m, 32 L/s, loses 279 m before 11 L/s of low-pressure demand; 112 in all | INFO |
| Fire flow 15 L/s at peak hour, residual >= 12 m | 16/20 hydrants | PASS |

## Raw metrics

```json
{
 "structure": {
  "pipe_km": 3435.0,
  "length_share_by_diameter": {
   "<DN100": 0.006,
   "DN100": 0.441,
   "DN101-299": 0.419,
   "DN300-599": 0.093,
   ">=DN600": 0.041
  },
  "junction_mean_degree": 2.11,
  "dead_end_share": 0.108,
  "independent_loops": 4935,
  "components": 8,
  "junction_elev_min_p50_max_m": [
   -7.1,
   10.4,
   235.1
  ],
  "meters_allocated": 166803,
  "m_main_per_meter": 20.6,
  "avg_day_demand_Lps": 2090.3,
  "avg_day_demand_L_per_person_day": 261.0,
  "peak_hour_of_avg_day": 7,
  "avg_day_peak_hour_factor": 1.96
 },
 "structural_checks": {
  "unfeedable_demand_Lps": 0,
  "unfeedable_pockets": [],
  "zones": 171,
  "zones_without_reservoir": 54,
  "zones_without_reservoir_junctions": 975,
  "zones_without_reservoir_demand_Lps": 18.7,
  "zones_without_reservoir_stubs": 10,
  "zones_without_reservoir_or_demand": 5,
  "zones_without_reservoir_or_demand_above_stub": 0,
  "open_pumps": 54,
  "bypassed_pumps": [
   "PU_BH1",
   "PU_C2",
   "PU_C4",
   "PU_CA1",
   "PU_CO1",
   "PU_CO4",
   "PU_CO5",
   "PU_CU1",
   "PU_DA4",
   "PU_G1",
   "PU_G2",
   "PU_MA2",
   "PU_MA4",
   "PU_MO3",
   "PU_MU11",
   "PU_MU13",
   "PU_MU2",
   "PU_N2",
   "PU_OR1",
   "PU_OX7",
   "PU_SS5",
   "PU_T1",
   "PU_T5",
   "PU_UC2",
   "PU_UC6",
   "PU_UC7",
   "PU_W1",
   "PU_W4",
   "PU_W6"
  ],
  "open_valves": 144,
  "bypassed_valves": [
   "PRV_00127220",
   "PRV_00133416",
   "PRV_00194672",
   "PRV_00195281",
   "PRV_00321550",
   "PRV_00337836",
   "PRV_00358898",
   "PRV_00413504",
   "PRV_00430320",
   "PRV_00539210",
   "PRV_00690431",
   "PRV_00793888"
  ],
  "pumps_lift_assessed": 8,
  "pumps_below_static_lift": [
   {
    "pump": "PU_MU1",
    "static_lift_m": 73.9,
    "shutoff_m": 40.0
   },
   {
    "pump": "PU_W7",
    "static_lift_m": 73.6,
    "shutoff_m": 40.0
   },
   {
    "pump": "PU_SS6",
    "static_lift_m": 60.2,
    "shutoff_m": 40.0
   }
  ],
  "pipes": 98630,
  "pipes_under_1m": 22051,
  "parallel_pipe_pairs": 229,
  "floating_zones": [
   {
    "junctions": 75,
    "demand_Lps": 0.532161,
    "fed_by": [
     "PRV_00719067",
     "PRV_00719071"
    ],
    "nodes": [
     "J25194",
     "J25195",
     "J25196",
     "J25197",
     "J25198",
     "J25199",
     "J25200",
     "J25225",
     "J25226",
     "J25287"
    ]
   },
   {
    "junctions": 63,
    "demand_Lps": 0.806793,
    "fed_by": [
     "PRV_00570922"
    ],
    "nodes": [
     "J25223",
     "J25224",
     "J25276",
     "J25277",
     "J25333",
     "J25385",
     "J25386",
     "J25410",
     "J25411",
     "J25442"
    ]
   },
   {
    "junctions": 56,
    "demand_Lps": 0.393707,
    "fed_by": [
     "PU_BU1"
    ],
    "nodes": [
     "J30355",
     "J30356",
     "J30427",
     "J30599",
     "J30600",
     "J30684",
     "J30685",
     "J30768",
     "J30769",
     "J30770"
    ]
   },
   {
    "junctions": 46,
    "demand_Lps": 0.323594,
    "fed_by": [
     "PRV_00120548",
     "PRV_00770983"
    ],
    "nodes": [
     "J16124",
     "J16912",
     "J16913",
     "J17120",
     "J17121",
     "J17804",
     "J17805",
     "J22510",
     "J22766",
     "J57835"
    ]
   },
   {
    "junctions": 43,
    "demand_Lps": 0.126379,
    "fed_by": [
     "PRV_00250705"
    ],
    "nodes": [
     "J10367",
     "J10368",
     "J10369",
     "J10394",
     "J14685",
     "J15869",
     "J16105",
     "J16106",
     "J16773",
     "J16920"
    ]
   },
   {
    "junctions": 42,
    "demand_Lps": 1.250933,
    "fed_by": [
     "PRV_00133055"
    ],
    "nodes": [
     "J52726",
     "J52727",
     "J52774",
     "J52775",
     "J52809",
     "J52810",
     "J52820",
     "J52821",
     "J52838",
     "J52839"
    ]
   },
   {
    "junctions": 41,
    "demand_Lps": 1.006335,
    "fed_by": [
     "PRV_00381115",
     "PRV_00381154"
    ],
    "nodes": [
     "J16234",
     "J16596",
     "J16875",
     "J16876",
     "J16877",
     "J18009",
     "J19657",
     "J20282",
     "J20722",
     "J20837"
    ]
   },
   {
    "junctions": 40,
    "demand_Lps": 1.107474,
    "fed_by": [
     "PRV_00072016",
     "PRV_00389830"
    ],
    "nodes": [
     "J24464",
     "J24465",
     "J24480",
     "J24481",
     "J24482",
     "J24483",
     "J24484",
     "J24485",
     "J24638",
     "J24731"
    ]
   },
   {
    "junctions": 35,
    "demand_Lps": 0.736313,
    "fed_by": [
     "PRV_00425448"
    ],
    "nodes": [
     "J41694",
     "J41695",
     "J42048",
     "J43103",
     "J44421",
     "J44422",
     "J44423",
     "J44424",
     "J44426",
     "J44427"
    ]
   },
   {
    "junctions": 30,
    "demand_Lps": 0.572084,
    "fed_by": [
     "PRV_00193295"
    ],
    "nodes": [
     "J25185",
     "J25186",
     "J25189",
     "J25215",
     "J25216",
     "J25222",
     "J25228",
     "J25229",
     "J25239",
     "J25526"
    ]
   },
   {
    "junctions": 28,
    "demand_Lps": 0.003655,
    "fed_by": [
     "PRV_00366454"
    ],
    "nodes": [
     "J10392",
     "J10393",
     "J17850",
     "J17880",
     "J17881",
     "J17882",
     "J17903",
     "J17904",
     "J17905",
     "J18182"
    ]
   },
   {
    "junctions": 27,
    "demand_Lps": 0.404254,
    "fed_by": [
     "PRV_00427080"
    ],
    "nodes": [
     "J25248",
     "J25249",
     "J25278",
     "J25279",
     "J25343",
     "J25344",
     "J25464",
     "J25465",
     "J25528",
     "J25529"
    ]
   },
   {
    "junctions": 27,
    "demand_Lps": 0.133524,
    "fed_by": [
     "PRV_00200625",
     "PRV_00436234"
    ],
    "nodes": [
     "J25258",
     "J25259",
     "J25427",
     "J25428",
     "J25429",
     "J25430",
     "J25431",
     "J25432",
     "J25433",
     "J25506"
    ]
   },
   {
    "junctions": 27,
    "demand_Lps": 0.934259,
    "fed_by": [
     "PRV_00321465"
    ],
    "nodes": [
     "J35419",
     "J35420",
     "J35423",
     "J35424",
     "J36299",
     "J36300",
     "J36301",
     "J36302",
     "J36406",
     "J36777"
    ]
   },
   {
    "junctions": 27,
    "demand_Lps": 0.479942,
    "fed_by": [
     "PRV_00323379"
    ],
    "nodes": [
     "J36769",
     "J36770",
     "J37307",
     "J39358",
     "J39359",
     "J39514",
     "J39743",
     "J39744",
     "J39874",
     "J39914"
    ]
   },
   {
    "junctions": 24,
    "demand_Lps": 0.274651,
    "fed_by": [
     "PRV_00675899"
    ],
    "nodes": [
     "J10496",
     "J15237",
     "J15238",
     "J15693",
     "J15833",
     "J15834",
     "J16144",
     "J3315",
     "J3316",
     "J7735"
    ]
   },
   {
    "junctions": 24,
    "demand_Lps": 0.975613,
    "fed_by": [
     "PRV_00349735"
    ],
    "nodes": [
     "J57843",
     "J57844",
     "J58227",
     "J59103",
     "J60052",
     "J60194",
     "J60195",
     "J60533",
     "J60534",
     "J61056"
    ]
   },
   {
    "junctions": 22,
    "demand_Lps": 0.411007,
    "fed_by": [
     "PRV_00248211"
    ],
    "nodes": [
     "J41736",
     "J41737",
     "J41943",
     "J41990",
     "J41991",
     "J46853",
     "J46854",
     "J46860",
     "J46861",
     "J46885"
    ]
   },
   {
    "junctions": 21,
    "demand_Lps": 0.157077,
    "fed_by": [
     "PRV_00511141"
    ],
    "nodes": [
     "J35838",
     "J35839",
     "J36057",
     "J36415",
     "J36416",
     "J36423",
     "J36500",
     "J36501",
     "J36717",
     "J36903"
    ]
   },
   {
    "junctions": 19,
    "demand_Lps": 0.861395,
    "fed_by": [
     "PRV_00375081"
    ],
    "nodes": [
     "J24478",
     "J24479",
     "J24532",
     "J24533",
     "J24725",
     "J24789",
     "J24790",
     "J24817",
     "J24818",
     "J24869"
    ]
   },
   {
    "junctions": 19,
    "demand_Lps": 1.188432,
    "fed_by": [
     "PRV_00607674"
    ],
    "nodes": [
     "J33053",
     "J33054",
     "J35455",
     "J35456",
     "J36650",
     "J39480",
     "J40222",
     "J40223",
     "J40273",
     "J40276"
    ]
   },
   {
    "junctions": 18,
    "demand_Lps": 0.086134,
    "fed_by": [
     "PRV_00679445"
    ],
    "nodes": [
     "J25244",
     "J25245",
     "J25246",
     "J25247",
     "J25297",
     "J25298",
     "J25523",
     "J25525",
     "J25706",
     "J25707"
    ]
   },
   {
    "junctions": 16,
    "demand_Lps": 0.604314,
    "fed_by": [
     "PRV_00430214"
    ],
    "nodes": [
     "J25347",
     "J25348",
     "J25451",
     "J25452",
     "J25498",
     "J25499",
     "J25503",
     "J25504",
     "J25777",
     "J26051"
    ]
   },
   {
    "junctions": 14,
    "demand_Lps": 0.51869,
    "fed_by": [
     "PRV_00428283"
    ],
    "nodes": [
     "J25324",
     "J25325",
     "J25419",
     "J25420",
     "J25866",
     "J25867",
     "J25966",
     "J25967",
     "J26245",
     "J26246"
    ]
   },
   {
    "junctions": 14,
    "demand_Lps": 0.513667,
    "fed_by": [
     "PRV_00428684"
    ],
    "nodes": [
     "J25713",
     "J25714",
     "J25729",
     "J25730",
     "J25748",
     "J25940",
     "J25953",
     "J26101",
     "J26186",
     "J26187"
    ]
   },
   {
    "junctions": 13,
    "demand_Lps": 0.641867,
    "fed_by": [
     "PRV_00086604",
     "PRV_00408693"
    ],
    "nodes": [
     "J49327",
     "J49328",
     "J49387",
     "J49478",
     "J49690",
     "J50224",
     "J50225",
     "J50340",
     "J50348",
     "J50500"
    ]
   },
   {
    "junctions": 12,
    "demand_Lps": 0.005964,
    "fed_by": [
     "PRV_00772771"
    ],
    "nodes": [
     "J41009",
     "J41010",
     "J90952",
     "J90953",
     "J90954",
     "J90955",
     "J90986",
     "J90987",
     "J90988",
     "J90996"
    ]
   },
   {
    "junctions": 12,
    "demand_Lps": 0.548676,
    "fed_by": [
     "PRV_00132914"
    ],
    "nodes": [
     "J64891",
     "J64892",
     "J65035",
     "J65036",
     "J65094",
     "J65095",
     "J65099",
     "J66910",
     "J66973",
     "J84663"
    ]
   },
   {
    "junctions": 11,
    "demand_Lps": 0.000651,
    "fed_by": [
     "PU_MU4"
    ],
    "nodes": [
     "J41718",
     "J41719",
     "J41722",
     "J41723",
     "J42015",
     "J44618",
     "J45254",
     "J45255",
     "J45852",
     "J46830"
    ]
   },
   {
    "junctions": 11,
    "demand_Lps": 0.40559,
    "fed_by": [
     "PRV_00433323",
     "PRV_00433332"
    ],
    "nodes": [
     "J5048",
     "J5086",
     "J5087",
     "J5099",
     "J7333",
     "J77603",
     "J77604",
     "J807",
     "J808",
     "J94378"
    ]
   },
   {
    "junctions": 11,
    "demand_Lps": 0.478794,
    "fed_by": [
     "PRV_00153211"
    ],
    "nodes": [
     "J52700",
     "J52701",
     "J52853",
     "J52854",
     "J52855",
     "J53078",
     "J53853",
     "J53950",
     "J54555",
     "J54787"
    ]
   },
   {
    "junctions": 11,
    "demand_Lps": 0.509858,
    "fed_by": [
     "PRV_00418504"
    ],
    "nodes": [
     "J58089",
     "J58090",
     "J58694",
     "J58695",
     "J63781",
     "J63782",
     "J63783",
     "J64657",
     "J69250",
     "J71094"
    ]
   },
   {
    "junctions": 10,
    "demand_Lps": 0.539851,
    "fed_by": [
     "PRV_00628597"
    ],
    "nodes": [
     "J35988",
     "J35989",
     "J36921",
     "J37292",
     "J37339",
     "J39545",
     "J79271",
     "J79272",
     "J88406",
     "J94413"
    ]
   },
   {
    "junctions": 9,
    "demand_Lps": 0.145188,
    "fed_by": [
     "PRV_00408197"
    ],
    "nodes": [
     "J41734",
     "J41735",
     "J46782",
     "J46792",
     "J50522",
     "J51662",
     "J51663",
     "J78516",
     "J94363"
    ]
   },
   {
    "junctions": 9,
    "demand_Lps": 0.000339,
    "fed_by": [
     "PRV_00775865"
    ],
    "nodes": [
     "J78401",
     "J78402",
     "J78403",
     "J78404",
     "J78405",
     "J78406",
     "J78407",
     "J78671",
     "J78672"
    ]
   },
   {
    "junctions": 8,
    "demand_Lps": 0.323823,
    "fed_by": [
     "PRV_00392379"
    ],
    "nodes": [
     "J11916",
     "J11917",
     "J12203",
     "J14776",
     "J14777",
     "J18184",
     "J22494",
     "J94359"
    ]
   },
   {
    "junctions": 8,
    "demand_Lps": 0.000285,
    "fed_by": [
     "PU_C1"
    ],
    "nodes": [
     "J35762",
     "J35763",
     "J35984",
     "J35985",
     "J36009",
     "J36329",
     "J38275",
     "J38336"
    ]
   },
   {
    "junctions": 7,
    "demand_Lps": 0.122388,
    "fed_by": [
     "PRV_00570925"
    ],
    "nodes": [
     "J25480",
     "J25481",
     "J25489",
     "J25490",
     "J25874",
     "J25875",
     "J26087"
    ]
   },
   {
    "junctions": 7,
    "demand_Lps": 0.201409,
    "fed_by": [
     "PRV_00426229"
    ],
    "nodes": [
     "J25563",
     "J26049",
     "J26050",
     "J26118",
     "J26154",
     "J77296",
     "J94369"
    ]
   },
   {
    "junctions": 6,
    "demand_Lps": 0.097075,
    "fed_by": [
     "PU_MU7"
    ],
    "nodes": [
     "J25084",
     "J25096",
     "J25097",
     "J26435",
     "J26436",
     "J94210"
    ]
   },
   {
    "junctions": 6,
    "demand_Lps": 0.31181,
    "fed_by": [
     "PRV_00316582"
    ],
    "nodes": [
     "J35410",
     "J35411",
     "J36747",
     "J37010",
     "J37011",
     "J94329"
    ]
   },
   {
    "junctions": 5,
    "demand_Lps": 0.000294,
    "fed_by": [
     "PU_OX6"
    ],
    "nodes": [
     "J53889",
     "J53890",
     "J60409",
     "J85370",
     "J94240"
    ]
   },
   {
    "junctions": 5,
    "demand_Lps": 0.000626,
    "fed_by": [
     "PU_N3"
    ],
    "nodes": [
     "J68492",
     "J68493",
     "J69030",
     "J85396",
     "J94222"
    ]
   },
   {
    "junctions": 3,
    "demand_Lps": 5.7e-05,
    "fed_by": [
     "PU_MU14"
    ],
    "nodes": [
     "J84852",
     "J84853",
     "J85391"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 3.4e-05,
    "fed_by": [
     "PU_CU2"
    ],
    "nodes": [
     "J81872",
     "J81873"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.009885,
    "fed_by": [
     "PU_DA5"
    ],
    "nodes": [
     "J90885",
     "J90886"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 8.8e-05,
    "fed_by": [
     "PU_MU8"
    ],
    "nodes": [
     "J93153",
     "J93154"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_T4"
    ],
    "nodes": [
     "J26192"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 9e-06,
    "fed_by": [
     "PU_SS4"
    ],
    "nodes": [
     "J32703"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_C3"
    ],
    "nodes": [
     "J40939"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_MO2"
    ],
    "nodes": [
     "J89771"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_MO1"
    ],
    "nodes": [
     "J92568"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_DA3"
    ],
    "nodes": [
     "J93440"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 7e-05,
    "fed_by": [
     "PU_MO4"
    ],
    "nodes": [
     "J94246"
    ]
   }
  ]
 },
 "static": {
  "customer_p05_m": 16.5,
  "customer_p50_m": 68.6,
  "customer_p95_m": 135.3,
  "share_customer_demand_below_22m": 0.0664,
  "share_customer_demand_below_0m": 0.0191,
  "share_customer_demand_above_80m": 0.3231,
  "share_customer_demand_above_target_max": 0.6624,
  "share_pipe_length_v_above_2.0": 0.0,
  "share_pipe_length_v_above_2.5": 0.0,
  "share_trunk_length_headloss_above_5m_per_km": 0.0,
  "reservoir_net_supply_Lps": 27.9,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 85,
  "prv_active": 36,
  "pumps_open": 54
 },
 "avg_day_night": {
  "customer_p05_m": 13.2,
  "customer_p50_m": 65.8,
  "customer_p95_m": 133.6,
  "share_customer_demand_below_22m": 0.0702,
  "share_customer_demand_below_0m": 0.022,
  "share_customer_demand_above_80m": 0.2982,
  "share_customer_demand_above_target_max": 0.6277,
  "share_pipe_length_v_above_2.0": 0.0002,
  "share_pipe_length_v_above_2.5": 0.0002,
  "share_trunk_length_headloss_above_5m_per_km": 0.0,
  "reservoir_net_supply_Lps": 558.7,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 83,
  "prv_active": 32,
  "pumps_open": 54
 },
 "avg_day_peak_hour": {
  "customer_p05_m": 6.5,
  "customer_p50_m": 57.8,
  "customer_p95_m": 124.6,
  "share_customer_demand_below_22m": 0.097,
  "share_customer_demand_below_0m": 0.0383,
  "share_customer_demand_above_80m": 0.1432,
  "share_customer_demand_above_target_max": 0.5111,
  "share_pipe_length_v_above_2.0": 0.0015,
  "share_pipe_length_v_above_2.5": 0.0008,
  "share_trunk_length_headloss_above_5m_per_km": 0.0105,
  "reservoir_net_supply_Lps": 4106.7,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 72,
  "prv_active": 35,
  "pumps_open": 54
 },
 "peak_day_peak_hour": {
  "customer_p05_m": -7.9,
  "customer_p50_m": 47.2,
  "customer_p95_m": 115.3,
  "share_customer_demand_below_22m": 0.192,
  "share_customer_demand_below_0m": 0.0811,
  "share_customer_demand_above_80m": 0.1015,
  "share_customer_demand_above_target_max": 0.3338,
  "share_pipe_length_v_above_2.0": 0.006,
  "share_pipe_length_v_above_2.5": 0.0027,
  "share_trunk_length_headloss_above_5m_per_km": 0.033,
  "reservoir_net_supply_Lps": 7474.3,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 64,
  "prv_active": 32,
  "pumps_open": 54
 },
 "fire_flow": {
  "samples": 20,
  "passing_12m": 16,
  "residuals_m": [
   -12.7,
   -0.1,
   11.3,
   11.7,
   12.4,
   19.9,
   20.5,
   23.8,
   24.8,
   28.5,
   40.4,
   56.4,
   56.8,
   56.8,
   59.1,
   60.7,
   73.6,
   80.5,
   81.6,
   95.2
  ]
 },
 "design_peak_hour": {
  "customer_p05_m": -34.7,
  "customer_p50_m": 39.2,
  "customer_p95_m": 107.5,
  "share_customer_demand_below_22m": 0.2498,
  "share_customer_demand_below_0m": 0.1448,
  "share_customer_demand_above_80m": 0.0914,
  "share_customer_demand_above_target_max": 0.2589,
  "share_pipe_length_v_above_2.0": 0.0052,
  "share_pipe_length_v_above_2.5": 0.0026,
  "share_trunk_length_headloss_above_5m_per_km": 0.0577,
  "reservoir_net_supply_Lps": 7824.8,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 57,
  "prv_active": 26,
  "pumps_open": 54
 },
 "design_fire_flow": {
  "samples": 20,
  "passing": 8,
  "residuals_m": [
   -198.9,
   -191.0,
   -147.6,
   -121.7,
   -101.9,
   -97.8,
   -75.8,
   -70.0,
   -55.1,
   -38.8,
   -8.5,
   4.4,
   23.6,
   24.4,
   29.6,
   31.0,
   36.4,
   40.3,
   49.6,
   105.0
  ],
  "hydrants_used": {
   "1": 20
  }
 },
 "epanet_24h": {
  "ok": true,
  "timesteps": 25,
  "customer_junctions_below_0m_by_hour": [
   889,
   885,
   884,
   887,
   892,
   933,
   1470,
   1534,
   1538,
   1504,
   1471,
   1456,
   1438,
   1422,
   1265,
   1429,
   1456,
   1468,
   1455,
   1332,
   1108,
   941,
   917,
   892,
   889
  ],
  "share_customer_demand_ever_below_0m": 0.0393,
  "median_customer_p_by_hour": [
   65.3,
   65.4,
   65.4,
   65.3,
   65.3,
   64.8,
   57.9,
   55.6,
   55.6,
   56.3,
   57.1,
   58.0,
   59.1,
   59.9,
   61.2,
   59.8,
   58.1,
   57.3,
   58.6,
   61.2,
   63.9,
   64.7,
   65.0,
   65.3,
   65.3
  ],
  "share_customer_demand_below_22m_peak": 0.1064,
  "warnings": {
   "WARNING: Negative pressures": 25,
   "WARNING: Pump X closed because cannot deliver head": 112
  }
 },
 "low_pressure_diagnosis": {
  "share_of_customer_demand_below": {
   "0m": {
    "source_too_low": 0.002,
    "prv_setting": 0.0057,
    "head_loss": 0.0316
   },
   "22m": {
    "source_too_low": 0.0323,
    "prv_setting": 0.0113,
    "head_loss": 0.0639
   }
  },
  "zones_with_low_pressure": 63,
  "zones": [
   {
    "sources": [
     "RES_B762542"
    ],
    "node": "J57163",
    "customer_demand_Lps": 89.34,
    "lowest_pressure_m": -66.6,
    "below_0m_Lps": {
     "prv_setting": 0.73,
     "head_loss": 28.0
    },
    "below_22m_Lps": {
     "prv_setting": 2.94,
     "head_loss": 42.47
    }
   },
   {
    "sources": [
     "RES_B762535"
    ],
    "node": "J93355",
    "customer_demand_Lps": 32.8,
    "lowest_pressure_m": -83.1,
    "below_0m_Lps": {
     "prv_setting": 9.45,
     "head_loss": 5.8
    },
    "below_22m_Lps": {
     "prv_setting": 14.45,
     "head_loss": 3.62
    }
   },
   {
    "sources": [
     "RES_MOLELLZ",
     "RES_B762539"
    ],
    "node": "J77505",
    "customer_demand_Lps": 165.0,
    "lowest_pressure_m": -260.2,
    "below_0m_Lps": {
     "head_loss": 11.34
    },
    "below_22m_Lps": {
     "prv_setting": 0.02,
     "head_loss": 11.55
    }
   },
   {
    "sources": [
     "RES_B762536"
    ],
    "node": "J29359",
    "customer_demand_Lps": 63.67,
    "lowest_pressure_m": -174.0,
    "below_0m_Lps": {
     "source_too_low": 0.37,
     "head_loss": 5.04
    },
    "below_22m_Lps": {
     "source_too_low": 0.49,
     "head_loss": 10.16
    }
   },
   {
    "sources": [
     "ZS_TALLLLZ"
    ],
    "node": "J40409",
    "customer_demand_Lps": 54.43,
    "lowest_pressure_m": -68.6,
    "below_0m_Lps": {
     "head_loss": 3.57
    },
    "below_22m_Lps": {
     "head_loss": 4.15
    }
   },
   {
    "sources": [
     "ZS_ELANLLZ_3"
    ],
    "node": "J93064",
    "customer_demand_Lps": 29.32,
    "lowest_pressure_m": -11.3,
    "below_0m_Lps": {
     "source_too_low": 0.74,
     "head_loss": 0.83
    },
    "below_22m_Lps": {
     "source_too_low": 29.32
    }
   },
   {
    "sources": [
     "ZS_NESHLLZ"
    ],
    "node": "J85378",
    "customer_demand_Lps": 50.69,
    "lowest_pressure_m": -30.3,
    "below_0m_Lps": {
     "head_loss": 1.14
    },
    "below_22m_Lps": {
     "head_loss": 17.62
    }
   },
   {
    "sources": [
     "ZS_MUDGLLZ"
    ],
    "node": "J47642",
    "customer_demand_Lps": 43.83,
    "lowest_pressure_m": -70.3,
    "below_0m_Lps": {
     "source_too_low": 0.15,
     "head_loss": 0.73
    },
    "below_22m_Lps": {
     "source_too_low": 0.65,
     "head_loss": 1.14
    }
   },
   {
    "sources": [
     "ZS_GAVNHLZ"
    ],
    "node": "J21179",
    "customer_demand_Lps": 31.99,
    "lowest_pressure_m": -13.6,
    "below_0m_Lps": {
     "head_loss": 0.62
    },
    "below_22m_Lps": {
     "head_loss": 5.09
    }
   },
   {
    "sources": [
     "ZS_ELANLLZ_2"
    ],
    "node": "J35121",
    "customer_demand_Lps": 1.38,
    "lowest_pressure_m": -47.7,
    "below_0m_Lps": {
     "source_too_low": 0.49
    },
    "below_22m_Lps": {
     "source_too_low": 1.38
    }
   },
   {
    "sources": [
     "ZS_ELANLLZ_5"
    ],
    "node": "J92614",
    "customer_demand_Lps": 0.88,
    "lowest_pressure_m": -58.3,
    "below_0m_Lps": {
     "source_too_low": 0.49
    },
    "below_22m_Lps": {
     "source_too_low": 0.88
    }
   },
   {
    "sources": [],
    "node": "J32858",
    "customer_demand_Lps": 0.75,
    "lowest_pressure_m": -23.0,
    "below_0m_Lps": {
     "head_loss": 0.48
    },
    "below_22m_Lps": {
     "prv_setting": 0.19,
     "head_loss": 0.49
    }
   },
   {
    "sources": [
     "ZS_STRDHLZ"
    ],
    "node": "J93158",
    "customer_demand_Lps": 0.47,
    "lowest_pressure_m": -110.1,
    "below_0m_Lps": {
     "source_too_low": 0.47
    },
    "below_22m_Lps": {
     "source_too_low": 0.47
    }
   },
   {
    "sources": [
     "ZS_PKLKHLZ"
    ],
    "node": "J84619",
    "customer_demand_Lps": 3.99,
    "lowest_pressure_m": -6.4,
    "below_0m_Lps": {
     "prv_setting": 0.42
    },
    "below_22m_Lps": {
     "prv_setting": 1.66,
     "head_loss": 0.03
    }
   },
   {
    "sources": [
     "RES_RUC3",
     "RES_B762543"
    ],
    "node": "J81297",
    "customer_demand_Lps": 209.19,
    "lowest_pressure_m": -40.3,
    "below_0m_Lps": {
     "head_loss": 0.41
    },
    "below_22m_Lps": {
     "head_loss": 7.27
    }
   },
   {
    "sources": [
     "ZS_DUCTILZ"
    ],
    "node": "J94209",
    "customer_demand_Lps": 1.9,
    "lowest_pressure_m": -124.9,
    "below_0m_Lps": {
     "source_too_low": 0.21,
     "head_loss": 0.19
    },
    "below_22m_Lps": {
     "source_too_low": 0.28,
     "head_loss": 0.7
    }
   },
   {
    "sources": [],
    "node": "J41943",
    "customer_demand_Lps": 0.34,
    "lowest_pressure_m": -93.5,
    "below_0m_Lps": {
     "source_too_low": 0.09,
     "head_loss": 0.25
    },
    "below_22m_Lps": {
     "source_too_low": 0.21,
     "head_loss": 0.14
    }
   },
   {
    "sources": [],
    "node": "J90107",
    "customer_demand_Lps": 0.34,
    "lowest_pressure_m": -11.7,
    "below_0m_Lps": {
     "source_too_low": 0.22
    },
    "below_22m_Lps": {
     "source_too_low": 0.34
    }
   },
   {
    "sources": [
     "ZS_HIPKHLZ"
    ],
    "node": "J49547",
    "customer_demand_Lps": 1.42,
    "lowest_pressure_m": -9.7,
    "below_0m_Lps": {
     "prv_setting": 0.17
    },
    "below_22m_Lps": {
     "prv_setting": 0.99,
     "head_loss": 0.31
    }
   },
   {
    "sources": [
     "ZS_ELANLLZ_4"
    ],
    "node": "J93373",
    "customer_demand_Lps": 13.18,
    "lowest_pressure_m": -10.5,
    "below_0m_Lps": {
     "source_too_low": 0.17
    },
    "below_22m_Lps": {
     "source_too_low": 13.18
    }
   }
  ],
  "bottleneck_count": 112,
  "bottlenecks": [
   {
    "score": 3089.4,
    "low_demand_behind_Lps": 11.44,
    "head_loss_m": 279.0,
    "peak_flow_Lps": 32.4,
    "v_max": 13.1,
    "length_m": 1787.3,
    "diameters_mm": [
     50.0,
     80.0,
     100.0,
     150.0,
     180.0,
     200.0
    ],
    "pipe_count": 85,
    "pipes": [
     "P85978",
     "P97863",
     "P97943",
     "P97843",
     "P97833"
    ]
   },
   {
    "score": 1227.9,
    "low_demand_behind_Lps": 11.8,
    "head_loss_m": 104.3,
    "peak_flow_Lps": 65.7,
    "v_max": 33.4,
    "length_m": 59.5,
    "diameters_mm": [
     50.0,
     225.0
    ],
    "pipe_count": 16,
    "pipes": [
     "P99401",
     "P99399",
     "P99400",
     "P99402",
     "P47737"
    ]
   },
   {
    "score": 461.6,
    "low_demand_behind_Lps": 19.16,
    "head_loss_m": 35.2,
    "peak_flow_Lps": 78.7,
    "v_max": 2.0,
    "length_m": 4305.1,
    "diameters_mm": [
     100.0,
     225.0,
     300.0
    ],
    "pipe_count": 53,
    "pipes": [
     "P97850",
     "P76302",
     "P92088",
     "P5000",
     "P98225"
    ]
   },
   {
    "score": 309.6,
    "low_demand_behind_Lps": 24.96,
    "head_loss_m": 16.7,
    "peak_flow_Lps": 35.5,
    "v_max": 2.0,
    "length_m": 863.2,
    "diameters_mm": [
     150.0
    ],
    "pipe_count": 14,
    "pipes": [
     "P49423",
     "P57732",
     "P52895",
     "P85166",
     "P52968"
    ]
   },
   {
    "score": 307.8,
    "low_demand_behind_Lps": 19.12,
    "head_loss_m": 27.8,
    "peak_flow_Lps": 62.9,
    "v_max": 1.6,
    "length_m": 3925.2,
    "diameters_mm": [
     150.0,
     225.0
    ],
    "pipe_count": 45,
    "pipes": [
     "P81479",
     "P97952",
     "P949",
     "P692",
     "P14739"
    ]
   },
   {
    "score": 215.6,
    "low_demand_behind_Lps": 5.15,
    "head_loss_m": 54.4,
    "peak_flow_Lps": 90.5,
    "v_max": 6.2,
    "length_m": 4800.7,
    "diameters_mm": [
     100.0,
     150.0,
     200.0,
     225.0
    ],
    "pipe_count": 150,
    "pipes": [
     "P76045",
     "P21051",
     "P76044",
     "P467",
     "P19552"
    ]
   },
   {
    "score": 174.2,
    "low_demand_behind_Lps": 19.97,
    "head_loss_m": 17.8,
    "peak_flow_Lps": 176.7,
    "v_max": 2.0,
    "length_m": 3030.4,
    "diameters_mm": [
     300.0,
     355.0,
     375.0
    ],
    "pipe_count": 36,
    "pipes": [
     "P34156",
     "P38230",
     "P37162",
     "P34111",
     "P94317"
    ]
   },
   {
    "score": 147.9,
    "low_demand_behind_Lps": 5.75,
    "head_loss_m": 28.4,
    "peak_flow_Lps": 77.0,
    "v_max": 4.3,
    "length_m": 650.1,
    "diameters_mm": [
     150.0,
     225.0,
     250.0
    ],
    "pipe_count": 16,
    "pipes": [
     "P76383",
     "P54498",
     "P53754",
     "P87463",
     "P59446"
    ]
   },
   {
    "score": 98.3,
    "low_demand_behind_Lps": 2.63,
    "head_loss_m": 41.0,
    "peak_flow_Lps": 31.1,
    "v_max": 4.0,
    "length_m": 1056.2,
    "diameters_mm": [
     100.0,
     200.0
    ],
    "pipe_count": 12,
    "pipes": [
     "P34055",
     "P78004",
     "P33343",
     "P33796",
     "P36586"
    ]
   },
   {
    "score": 89.8,
    "low_demand_behind_Lps": 2.63,
    "head_loss_m": 35.1,
    "peak_flow_Lps": 32.5,
    "v_max": 4.0,
    "length_m": 184.9,
    "diameters_mm": [
     100.0,
     150.0
    ],
    "pipe_count": 3,
    "pipes": [
     "P94345",
     "P94346",
     "L_ZS_SIMPHLZ"
    ]
   },
   {
    "score": 70.8,
    "low_demand_behind_Lps": 5.3,
    "head_loss_m": 16.2,
    "peak_flow_Lps": 23.5,
    "v_max": 2.9,
    "length_m": 572.0,
    "diameters_mm": [
     100.0,
     150.0
    ],
    "pipe_count": 19,
    "pipes": [
     "P58407",
     "P60339",
     "P60505",
     "P60342",
     "P60516"
    ]
   },
   {
    "score": 19.8,
    "low_demand_behind_Lps": 5.15,
    "head_loss_m": 4.6,
    "peak_flow_Lps": 277.6,
    "v_max": 3.9,
    "length_m": 241.8,
    "diameters_mm": [
     300.0
    ],
    "pipe_count": 17,
    "pipes": [
     "P19186",
     "P19343",
     "P13195",
     "P98157",
     "P98151"
    ]
   },
   {
    "score": 18.7,
    "low_demand_behind_Lps": 1.15,
    "head_loss_m": 18.2,
    "peak_flow_Lps": 19.8,
    "v_max": 2.5,
    "length_m": 395.9,
    "diameters_mm": [
     100.0,
     150.0
    ],
    "pipe_count": 21,
    "pipes": [
     "P57513",
     "P57107",
     "P87440",
     "P50754",
     "P57583"
    ]
   },
   {
    "score": 17.9,
    "low_demand_behind_Lps": 11.8,
    "head_loss_m": 2.4,
    "peak_flow_Lps": 65.7,
    "v_max": 1.7,
    "length_m": 277.7,
    "diameters_mm": [
     225.0,
     300.0
    ],
    "pipe_count": 6,
    "pipes": [
     "P45941",
     "P47482",
     "P46229",
     "P47799",
     "P47800"
    ]
   },
   {
    "score": 16.8,
    "low_demand_behind_Lps": 0.49,
    "head_loss_m": 34.7,
    "peak_flow_Lps": 14.2,
    "v_max": 17.7,
    "length_m": 8.9,
    "diameters_mm": [
     32.0,
     100.0
    ],
    "pipe_count": 6,
    "pipes": [
     "P97044",
     "P97045",
     "B837",
     "P99637",
     "P99639"
    ]
   },
   {
    "score": 7.5,
    "low_demand_behind_Lps": 1.3,
    "head_loss_m": 9.0,
    "peak_flow_Lps": 33.9,
    "v_max": 1.9,
    "length_m": 635.6,
    "diameters_mm": [
     150.0
    ],
    "pipe_count": 16,
    "pipes": [
     "P46920",
     "P47698",
     "P48067",
     "P46015",
     "P47373"
    ]
   },
   {
    "score": 6.9,
    "low_demand_behind_Lps": 1.88,
    "head_loss_m": 4.8,
    "peak_flow_Lps": 91.7,
    "v_max": 5.2,
    "length_m": 376.7,
    "diameters_mm": [
     150.0,
     200.0,
     225.0,
     300.0
    ],
    "pipe_count": 23,
    "pipes": [
     "P72951",
     "P16505",
     "P15475",
     "P72950",
     "P15476"
    ]
   },
   {
    "score": 2.6,
    "low_demand_behind_Lps": 4.13,
    "head_loss_m": 0.7,
    "peak_flow_Lps": 19.5,
    "v_max": 3.9,
    "length_m": 3.8,
    "diameters_mm": [
     80.0,
     100.0
    ],
    "pipe_count": 5,
    "pipes": [
     "P66666",
     "P66664",
     "P66667",
     "P66665",
     "P66668"
    ]
   },
   {
    "score": 2.3,
    "low_demand_behind_Lps": 4.25,
    "head_loss_m": 0.6,
    "peak_flow_Lps": 32.1,
    "v_max": 4.1,
    "length_m": 13.9,
    "diameters_mm": [
     100.0,
     225.0
    ],
    "pipe_count": 8,
    "pipes": [
     "P15276",
     "P15691",
     "P99173",
     "P99189",
     "P5462"
    ]
   },
   {
    "score": 1.7,
    "low_demand_behind_Lps": 9.68,
    "head_loss_m": 1.0,
    "peak_flow_Lps": 38.3,
    "v_max": 1.0,
    "length_m": 288.0,
    "diameters_mm": [
     225.0
    ],
    "pipe_count": 4,
    "pipes": [
     "P47595",
     "P47404",
     "P46018",
     "P47788"
    ]
   }
  ]
 }
}
```
