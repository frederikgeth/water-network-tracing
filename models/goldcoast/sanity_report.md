# Gold Coast model - sanity report

Smell tests, not validation. Criteria and sources: see README.md and cities/goldcoast/city.toml.

| Check | Model | Verdict |
|---|---|---|
| Mains length vs KPI (3,593 km) | 3434.5 km | PASS |
| Main length per customer (KPI ~13 m/property; range 10-30) | 20.6 m | PASS |
| Average-day demand vs sourced (2,090 L/s) | 2090.3 L/s | PASS |
| Demand per capita (KPI 261 L/p/d) | 261 L/p/d | PASS |
| Share of length < DN100 (rider mains) | 0.6% | PASS |
| Dead-end junction share | 10.8% | PASS |
| Demand that no reservoir can feed | 0 L/s, 0 unreachable pockets | PASS |
| Zones without reservoir or demand, over 2 nodes (head undetermined) | 0 | PASS |
| Zones fed only through pumps or PRVs (head undetermined if these close) | 54 of 173, 975 nodes, 18.7 L/s | INFO |
| Devices bypassed by open pipes | 29 of 54 pumps, 12 of 144 PRVs | INFO |
| Pumps whose static lift exceeds their shutoff head (assessed: pumps between two zones with reservoirs) | 3 of 8 assessed, 54 open (PU_W7, PU_MU1, PU_SS6) | INFO |
| Pipes under 1 m; node pairs joined by parallel pipes | 22039 of 98594; 228 | INFO |
| Near-static pressure > 80 m (share of customer demand) | 32.3% | FAIL |
| Avg-day peak hour: demand below 22 m | 16.2% | FAIL |
| Avg-day peak hour: median customer pressure | 56.6 m | PASS |
| Avg-day peak hour: pipe length with v > 2.5 m/s | 0.13% | PASS |
| Avg-day peak hour: trunk length with > 5 m/km | 2.3% | PASS |
| Avg-day peak hour: reservoir gross inflow (circulation artefact) | 0.0 L/s vs net 4106.7 | PASS |
| Design peak day x peak hour: demand below 22 m | 25.3% | FAIL |
| GC design: PH = 4.65x AD, reservoirs -30% of depth, design C: demand below 22 m | 30.3% | FAIL |
| Near-static pressure > 55 m (target maximum) | 66.2% | WARN |
| GC design: fire flow 15 L/s from up to 1 hydrants, 2/3 PH background, residual >= 12 m | 6/20 hydrants | FAIL |
| EPANET 2.2 runs 24 h extended period | 25 steps, warnings 140 | PASS |
| EPANET: hydraulically balanced at every step | 0 unbalanced steps | PASS |
| EPANET: peak-hour demand below 22 m | 17.2% | FAIL |
| EPANET vs WNTR: peak-hour demand below 22 m | 17.2% vs 16.2% | PASS |
| Fire flow 15 L/s at peak hour, residual >= 12 m | 16/20 hydrants | PASS |

## Raw metrics

```json
{
 "structure": {
  "pipe_km": 3434.5,
  "length_share_by_diameter": {
   "<DN100": 0.006,
   "DN100": 0.441,
   "DN101-299": 0.419,
   "DN300-599": 0.093,
   ">=DN600": 0.041
  },
  "junction_mean_degree": 2.11,
  "dead_end_share": 0.108,
  "independent_loops": 4933,
  "components": 9,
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
  "zones": 173,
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
    "pump": "PU_W7",
    "static_lift_m": 77.9,
    "shutoff_m": 40.0
   },
   {
    "pump": "PU_MU1",
    "static_lift_m": 73.9,
    "shutoff_m": 40.0
   },
   {
    "pump": "PU_SS6",
    "static_lift_m": 60.2,
    "shutoff_m": 40.0
   }
  ],
  "pipes": 98594,
  "pipes_under_1m": 22039,
  "parallel_pipe_pairs": 228,
  "floating_zones": [
   {
    "junctions": 75,
    "demand_Lps": 0.532168,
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
    "demand_Lps": 0.806809,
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
    "demand_Lps": 0.393713,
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
    "demand_Lps": 0.323613,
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
    "demand_Lps": 0.126389,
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
    "demand_Lps": 1.250948,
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
    "demand_Lps": 1.006347,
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
    "demand_Lps": 1.107485,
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
    "demand_Lps": 0.736329,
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
    "demand_Lps": 0.5721,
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
    "demand_Lps": 0.404265,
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
    "demand_Lps": 0.133528,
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
    "demand_Lps": 0.934271,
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
    "demand_Lps": 0.479951,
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
    "demand_Lps": 0.274653,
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
    "demand_Lps": 0.975625,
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
    "demand_Lps": 0.411019,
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
    "demand_Lps": 0.157085,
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
    "demand_Lps": 0.861411,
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
    "demand_Lps": 1.188444,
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
    "demand_Lps": 0.086136,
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
    "demand_Lps": 0.604324,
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
    "demand_Lps": 0.5187,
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
    "demand_Lps": 0.51368,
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
    "demand_Lps": 0.641882,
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
    "demand_Lps": 0.005965,
    "fed_by": [
     "PRV_00772771"
    ],
    "nodes": [
     "J41009",
     "J41010",
     "J90950",
     "J90951",
     "J90952",
     "J90953",
     "J90984",
     "J90985",
     "J90986",
     "J90994"
    ]
   },
   {
    "junctions": 12,
    "demand_Lps": 0.548691,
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
     "J84662"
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
    "demand_Lps": 0.4056,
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
     "J77602",
     "J77603",
     "J807",
     "J808",
     "J94330"
    ]
   },
   {
    "junctions": 11,
    "demand_Lps": 0.478799,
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
    "demand_Lps": 0.509867,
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
    "demand_Lps": 0.539858,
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
     "J79270",
     "J79271",
     "J88404",
     "J94365"
    ]
   },
   {
    "junctions": 9,
    "demand_Lps": 0.145193,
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
     "J78515",
     "J94315"
    ]
   },
   {
    "junctions": 9,
    "demand_Lps": 0.000339,
    "fed_by": [
     "PRV_00775865"
    ],
    "nodes": [
     "J78400",
     "J78401",
     "J78402",
     "J78403",
     "J78404",
     "J78405",
     "J78406",
     "J78670",
     "J78671"
    ]
   },
   {
    "junctions": 8,
    "demand_Lps": 0.32383,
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
     "J94311"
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
    "demand_Lps": 0.12239,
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
    "demand_Lps": 0.201415,
    "fed_by": [
     "PRV_00426229"
    ],
    "nodes": [
     "J25563",
     "J26049",
     "J26050",
     "J26118",
     "J26154",
     "J77295",
     "J94321"
    ]
   },
   {
    "junctions": 6,
    "demand_Lps": 0.09708,
    "fed_by": [
     "PU_MU7"
    ],
    "nodes": [
     "J25084",
     "J25096",
     "J25097",
     "J26435",
     "J26436",
     "J94162"
    ]
   },
   {
    "junctions": 6,
    "demand_Lps": 0.311813,
    "fed_by": [
     "PRV_00316582"
    ],
    "nodes": [
     "J35410",
     "J35411",
     "J36747",
     "J37010",
     "J37011",
     "J94281"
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
     "J85368",
     "J94192"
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
     "J85394",
     "J94174"
    ]
   },
   {
    "junctions": 3,
    "demand_Lps": 5.7e-05,
    "fed_by": [
     "PU_MU14"
    ],
    "nodes": [
     "J84851",
     "J84852",
     "J85389"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 3.4e-05,
    "fed_by": [
     "PU_CU2"
    ],
    "nodes": [
     "J81871",
     "J81872"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.009885,
    "fed_by": [
     "PU_DA5"
    ],
    "nodes": [
     "J90883",
     "J90884"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 8.8e-05,
    "fed_by": [
     "PU_MU8"
    ],
    "nodes": [
     "J93151",
     "J93152"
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
     "J89769"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_MO1"
    ],
    "nodes": [
     "J92566"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_DA3"
    ],
    "nodes": [
     "J93438"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 7e-05,
    "fed_by": [
     "PU_MO4"
    ],
    "nodes": [
     "J94198"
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
  "share_customer_demand_above_80m": 0.323,
  "share_customer_demand_above_target_max": 0.6623,
  "share_pipe_length_v_above_2.0": 0.0001,
  "share_pipe_length_v_above_2.5": 0.0,
  "share_trunk_length_headloss_above_5m_per_km": 0.0,
  "reservoir_net_supply_Lps": 27.9,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 84,
  "prv_active": 36,
  "pumps_open": 54
 },
 "avg_day_night": {
  "customer_p05_m": 9.4,
  "customer_p50_m": 65.5,
  "customer_p95_m": 133.6,
  "share_customer_demand_below_22m": 0.0791,
  "share_customer_demand_below_0m": 0.0293,
  "share_customer_demand_above_80m": 0.2977,
  "share_customer_demand_above_target_max": 0.6221,
  "share_pipe_length_v_above_2.0": 0.0002,
  "share_pipe_length_v_above_2.5": 0.0002,
  "share_trunk_length_headloss_above_5m_per_km": 0.0,
  "reservoir_net_supply_Lps": 558.7,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 81,
  "prv_active": 35,
  "pumps_open": 54
 },
 "avg_day_peak_hour": {
  "customer_p05_m": -37.9,
  "customer_p50_m": 56.6,
  "customer_p95_m": 124.6,
  "share_customer_demand_below_22m": 0.1624,
  "share_customer_demand_below_0m": 0.1004,
  "share_customer_demand_above_80m": 0.1356,
  "share_customer_demand_above_target_max": 0.4983,
  "share_pipe_length_v_above_2.0": 0.0028,
  "share_pipe_length_v_above_2.5": 0.0013,
  "share_trunk_length_headloss_above_5m_per_km": 0.0227,
  "reservoir_net_supply_Lps": 4106.7,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 80,
  "prv_active": 25,
  "pumps_open": 54
 },
 "peak_day_peak_hour": {
  "customer_p05_m": -163.3,
  "customer_p50_m": 45.9,
  "customer_p95_m": 115.1,
  "share_customer_demand_below_22m": 0.2527,
  "share_customer_demand_below_0m": 0.1511,
  "share_customer_demand_above_80m": 0.1012,
  "share_customer_demand_above_target_max": 0.324,
  "share_pipe_length_v_above_2.0": 0.0086,
  "share_pipe_length_v_above_2.5": 0.0046,
  "share_trunk_length_headloss_above_5m_per_km": 0.0415,
  "reservoir_net_supply_Lps": 7474.3,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 69,
  "prv_active": 31,
  "pumps_open": 54
 },
 "fire_flow": {
  "samples": 20,
  "passing_12m": 16,
  "residuals_m": [
   -92.5,
   -12.7,
   6.0,
   11.3,
   13.9,
   19.9,
   20.5,
   22.4,
   24.8,
   28.5,
   40.4,
   56.4,
   56.8,
   56.8,
   57.4,
   60.7,
   71.8,
   80.5,
   81.6,
   95.2
  ]
 },
 "design_peak_hour": {
  "customer_p05_m": -302.9,
  "customer_p50_m": 38.1,
  "customer_p95_m": 107.4,
  "share_customer_demand_below_22m": 0.3033,
  "share_customer_demand_below_0m": 0.2088,
  "share_customer_demand_above_80m": 0.0909,
  "share_customer_demand_above_target_max": 0.2579,
  "share_pipe_length_v_above_2.0": 0.0088,
  "share_pipe_length_v_above_2.5": 0.0047,
  "share_trunk_length_headloss_above_5m_per_km": 0.0662,
  "reservoir_net_supply_Lps": 7824.8,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 65,
  "prv_active": 26,
  "pumps_open": 54
 },
 "design_fire_flow": {
  "samples": 20,
  "passing": 6,
  "residuals_m": [
   -335.7,
   -323.7,
   -198.9,
   -191.0,
   -168.4,
   -161.0,
   -121.7,
   -101.9,
   -75.8,
   -70.0,
   -55.1,
   -38.8,
   -8.5,
   4.4,
   22.3,
   23.5,
   29.6,
   31.0,
   49.4,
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
   1294,
   1229,
   1200,
   1283,
   2014,
   2838,
   3862,
   4750,
   4778,
   4319,
   3897,
   3624,
   3489,
   3433,
   3185,
   3443,
   3643,
   3938,
   3631,
   3256,
   3030,
   2845,
   2837,
   2674,
   1294
  ],
  "share_customer_demand_ever_below_0m": 0.1024,
  "median_customer_p_by_hour": [
   65.0,
   65.1,
   65.2,
   65.1,
   64.9,
   63.8,
   56.0,
   54.1,
   54.1,
   55.0,
   55.8,
   56.6,
   57.6,
   58.6,
   59.8,
   58.4,
   56.5,
   55.9,
   56.4,
   59.6,
   62.5,
   63.6,
   64.3,
   64.8,
   65.0
  ],
  "share_customer_demand_below_22m_peak": 0.1717,
  "warnings": {
   "WARNING: Negative pressures": 25,
   "WARNING: Pump X closed because cannot deliver head": 115
  }
 }
}
```
