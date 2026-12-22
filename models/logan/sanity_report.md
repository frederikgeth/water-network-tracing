# Logan model - sanity report

Smell tests, not validation. Criteria and sources: see README.md and cities/logan/city.toml.

| Check | Model | Verdict |
|---|---|---|
| Mains length vs KPI (2,695 km) | 2668.8 km | PASS |
| Main length per customer (KPI ~19 m/property; range 10-30) | 19.5 m | PASS |
| Average-day demand vs sourced (853 L/s) | 866.9 L/s | PASS |
| Demand per capita (KPI 196 L/p/d) | 200 L/p/d | PASS |
| Share of length < DN100 (rider mains) | 3.7% | PASS |
| Dead-end junction share | 5.2% | PASS |
| Demand that no reservoir can feed | 0 L/s, 0 unreachable pockets | PASS |
| Zones without reservoir or demand, over 2 nodes (head undetermined) | 0 | PASS |
| Zones fed only through pumps or PRVs (head undetermined if these close) | 69 of 88, 8687 nodes, 88.3 L/s | INFO |
| Devices bypassed by open pipes | 0 of 21 pumps, 0 of 49 PRVs | INFO |
| Pumps whose static lift exceeds their shutoff head (assessed: pumps between two zones with reservoirs) | 0 of 0 assessed, 21 open | INFO |
| Pipes under 1 m; node pairs joined by parallel pipes | 15361 of 105759; 82 | INFO |
| Near-static pressure > 80 m (share of customer demand) | 24.9% | FAIL |
| Avg-day peak hour: demand below 22 m | 0.5% | PASS |
| Avg-day peak hour: median customer pressure | 65.6 m | PASS |
| Avg-day peak hour: pipe length with v > 2.5 m/s | 0.00% | PASS |
| Avg-day peak hour: trunk length with > 5 m/km | 0.0% | PASS |
| Avg-day peak hour: reservoir gross inflow (circulation artefact) | 0.0 L/s vs net 1476.7 | PASS |
| Design peak day x peak hour: demand below 22 m | 3.6% | PASS |
| EPANET 2.2 runs 24 h extended period | 25 steps, warnings 30 | PASS |
| EPANET: hydraulically balanced at every step | 0 unbalanced steps | PASS |
| EPANET: peak-hour demand below 22 m | 0.5% | PASS |
| EPANET vs WNTR: peak-hour demand below 22 m | 0.5% vs 0.5% | PASS |
| EPANET 24 h: demand ever below 0 m, by cause | 0.0%: source too low 0.0%, PRV setting 0.0%, head loss 0.0% | INFO |
| EPANET 24 h: demand ever below 22 m, by cause | 0.5%: source too low 0.3%, PRV setting 0.1%, head loss 0.1% | INFO |
| Worst bottleneck (pipes over the head loss or velocity limit that supply low-pressure demand) | P28709: DN200, 4115 m, 34 L/s, loses 20 m before 0.08 L/s of low-pressure demand; 8 in all | INFO |
| Fire flow 15 L/s at peak hour, residual >= 12 m | 16/20 hydrants | PASS |

## Raw metrics

```json
{
 "structure": {
  "pipe_km": 2668.8,
  "length_share_by_diameter": {
   "<DN100": 0.037,
   "DN100": 0.44,
   "DN101-299": 0.399,
   "DN300-599": 0.074,
   ">=DN600": 0.05
  },
  "junction_mean_degree": 2.07,
  "dead_end_share": 0.052,
  "independent_loops": 3590,
  "components": 2,
  "junction_elev_min_p50_max_m": [
   -0.2,
   34.4,
   172.7
  ],
  "meters_allocated": 136984,
  "m_main_per_meter": 19.5,
  "avg_day_demand_Lps": 866.9,
  "avg_day_demand_L_per_person_day": 200.0,
  "peak_hour_of_avg_day": 8,
  "avg_day_peak_hour_factor": 1.7
 },
 "structural_checks": {
  "unfeedable_demand_Lps": 0,
  "unfeedable_pockets": [],
  "zones": 88,
  "zones_without_reservoir": 69,
  "zones_without_reservoir_junctions": 8687,
  "zones_without_reservoir_demand_Lps": 88.3,
  "zones_without_reservoir_stubs": 11,
  "zones_without_reservoir_or_demand": 5,
  "zones_without_reservoir_or_demand_above_stub": 0,
  "open_pumps": 21,
  "bypassed_pumps": [],
  "open_valves": 49,
  "bypassed_valves": [],
  "pumps_lift_assessed": 0,
  "pumps_below_static_lift": [],
  "pipes": 105759,
  "pipes_under_1m": 15361,
  "parallel_pipe_pairs": 82,
  "floating_zones": [
   {
    "junctions": 2514,
    "demand_Lps": 28.409944,
    "fed_by": [
     "PRV_257960"
    ],
    "nodes": [
     "J101561",
     "J101562",
     "J102150",
     "J105153",
     "J105159",
     "J105160",
     "J105399",
     "J105589",
     "J34299",
     "J34300"
    ]
   },
   {
    "junctions": 1092,
    "demand_Lps": 7.785694,
    "fed_by": [
     "PRV_253617",
     "PU_283456"
    ],
    "nodes": [
     "J103654",
     "J103655",
     "J103656",
     "J103657",
     "J103658",
     "J103659",
     "J103660",
     "J103661",
     "J103662",
     "J103663"
    ]
   },
   {
    "junctions": 751,
    "demand_Lps": 5.393001,
    "fed_by": [
     "PRV_253359"
    ],
    "nodes": [
     "J100590",
     "J100591",
     "J100592",
     "J100593",
     "J100594",
     "J100595",
     "J100596",
     "J100597",
     "J100599",
     "J100600"
    ]
   },
   {
    "junctions": 396,
    "demand_Lps": 3.652796,
    "fed_by": [
     "PRV_253195"
    ],
    "nodes": [
     "J100837",
     "J100838",
     "J102022",
     "J102023",
     "J102064",
     "J102065",
     "J102066",
     "J102067",
     "J104971",
     "J104972"
    ]
   },
   {
    "junctions": 394,
    "demand_Lps": 1.608721,
    "fed_by": [
     "PRV_258658"
    ],
    "nodes": [
     "J162",
     "J163",
     "J166",
     "J169",
     "J170",
     "J174",
     "J175",
     "J177",
     "J178",
     "J510"
    ]
   },
   {
    "junctions": 340,
    "demand_Lps": 1.990939,
    "fed_by": [
     "PRV_253194"
    ],
    "nodes": [
     "J106992",
     "J12564",
     "J12565",
     "J12566",
     "J12567",
     "J12568",
     "J12569",
     "J15032",
     "J15033",
     "J15034"
    ]
   },
   {
    "junctions": 325,
    "demand_Lps": 3.584923,
    "fed_by": [
     "PRV_253208"
    ],
    "nodes": [
     "J105563",
     "J105865",
     "J106915",
     "J106995",
     "J15623",
     "J15624",
     "J15625",
     "J15647",
     "J15648",
     "J15649"
    ]
   },
   {
    "junctions": 308,
    "demand_Lps": 8.993541,
    "fed_by": [
     "PRV_253579"
    ],
    "nodes": [
     "J104453",
     "J104484",
     "J12781",
     "J12782",
     "J12783",
     "J12784",
     "J12785",
     "J12786",
     "J12787",
     "J12788"
    ]
   },
   {
    "junctions": 264,
    "demand_Lps": 2.899207,
    "fed_by": [
     "PRV_246982"
    ],
    "nodes": [
     "J101900",
     "J101926",
     "J104288",
     "J104357",
     "J104358",
     "J104359",
     "J104360",
     "J104361",
     "J104362",
     "J104363"
    ]
   },
   {
    "junctions": 202,
    "demand_Lps": 5.35988,
    "fed_by": [
     "PRV_253809"
    ],
    "nodes": [
     "J12700",
     "J12701",
     "J16415",
     "J16416",
     "J16452",
     "J16453",
     "J16454",
     "J16455",
     "J16456",
     "J16457"
    ]
   },
   {
    "junctions": 193,
    "demand_Lps": 0.984608,
    "fed_by": [
     "PRV_252619"
    ],
    "nodes": [
     "J104693",
     "J29434",
     "J29435",
     "J29436",
     "J29437",
     "J29438",
     "J29439",
     "J29440",
     "J29441",
     "J29442"
    ]
   },
   {
    "junctions": 179,
    "demand_Lps": 1.608708,
    "fed_by": [
     "PRV_246920"
    ],
    "nodes": [
     "J105956",
     "J13374",
     "J13375",
     "J13405",
     "J13406",
     "J13407",
     "J13408",
     "J13409",
     "J13410",
     "J13411"
    ]
   },
   {
    "junctions": 145,
    "demand_Lps": 3.273427,
    "fed_by": [
     "PRV_253837"
    ],
    "nodes": [
     "J10686",
     "J10865",
     "J10866",
     "J10867",
     "J10868",
     "J10869",
     "J10870",
     "J10871",
     "J10872",
     "J10873"
    ]
   },
   {
    "junctions": 133,
    "demand_Lps": 1.374954,
    "fed_by": [
     "PRV_254073"
    ],
    "nodes": [
     "J10",
     "J14291",
     "J14292",
     "J14293",
     "J14392",
     "J14393",
     "J14394",
     "J14395",
     "J14396",
     "J14397"
    ]
   },
   {
    "junctions": 116,
    "demand_Lps": 1.922119,
    "fed_by": [
     "PRV_476770"
    ],
    "nodes": [
     "J14718",
     "J14719",
     "J14721",
     "J14722",
     "J14723",
     "J14724",
     "J14725",
     "J14726",
     "J14727",
     "J14728"
    ]
   },
   {
    "junctions": 107,
    "demand_Lps": 0.564089,
    "fed_by": [
     "PRV_272820"
    ],
    "nodes": [
     "J65777",
     "J65779",
     "J65780",
     "J65781",
     "J65787",
     "J65788",
     "J65789",
     "J65790",
     "J65791",
     "J68505"
    ]
   },
   {
    "junctions": 96,
    "demand_Lps": 1.576291,
    "fed_by": [
     "PRV_252324"
    ],
    "nodes": [
     "J106986",
     "J30722",
     "J30723",
     "J30724",
     "J30725",
     "J30726",
     "J30727",
     "J30728",
     "J30729",
     "J30730"
    ]
   },
   {
    "junctions": 90,
    "demand_Lps": 0.446374,
    "fed_by": [
     "PRV_256654"
    ],
    "nodes": [
     "J102015",
     "J32096",
     "J32097",
     "J32107",
     "J32108",
     "J32649",
     "J32650",
     "J32651",
     "J33324",
     "J33325"
    ]
   },
   {
    "junctions": 89,
    "demand_Lps": 0.228544,
    "fed_by": [
     "PC_169552"
    ],
    "nodes": [
     "J40780",
     "J40781",
     "J40782",
     "J40783",
     "J40784",
     "J40785",
     "J40786",
     "J40787",
     "J40788",
     "J40789"
    ]
   },
   {
    "junctions": 83,
    "demand_Lps": 0.329944,
    "fed_by": [
     "PC_286098"
    ],
    "nodes": [
     "J72749",
     "J72778",
     "J72787",
     "J72788",
     "J72789",
     "J72790",
     "J72791",
     "J72792",
     "J75746",
     "J75747"
    ]
   },
   {
    "junctions": 78,
    "demand_Lps": 1.154839,
    "fed_by": [
     "PRV_251949"
    ],
    "nodes": [
     "J106985",
     "J36759",
     "J36760",
     "J36763",
     "J36764",
     "J58094",
     "J58095",
     "J58096",
     "J58097",
     "J59874"
    ]
   },
   {
    "junctions": 73,
    "demand_Lps": 0.770301,
    "fed_by": [
     "PRV_246921"
    ],
    "nodes": [
     "J12473",
     "J12474",
     "J12960",
     "J12961",
     "J12962",
     "J12963",
     "J13372",
     "J13373",
     "J13391",
     "J13392"
    ]
   },
   {
    "junctions": 60,
    "demand_Lps": 0.274263,
    "fed_by": [
     "PRV_259222"
    ],
    "nodes": [
     "J107089",
     "J65742",
     "J65743",
     "J65744",
     "J65745",
     "J65746",
     "J65747",
     "J65748",
     "J65749",
     "J65750"
    ]
   },
   {
    "junctions": 52,
    "demand_Lps": 0.232777,
    "fed_by": [
     "PRV_254336"
    ],
    "nodes": [
     "J11650",
     "J11651",
     "J20791",
     "J46297",
     "J46298",
     "J46299",
     "J73910",
     "J73933",
     "J85113",
     "J85114"
    ]
   },
   {
    "junctions": 46,
    "demand_Lps": 0.442968,
    "fed_by": [
     "PRV_252651"
    ],
    "nodes": [
     "J106989",
     "J13508",
     "J13509",
     "J13510",
     "J23099",
     "J23688",
     "J23689",
     "J23690",
     "J23691",
     "J23692"
    ]
   },
   {
    "junctions": 44,
    "demand_Lps": 0.209562,
    "fed_by": [
     "PRV_253201"
    ],
    "nodes": [
     "J103984",
     "J103985",
     "J103986",
     "J20081",
     "J20083",
     "J20084",
     "J24068",
     "J24069",
     "J24070",
     "J24071"
    ]
   },
   {
    "junctions": 42,
    "demand_Lps": 0.206528,
    "fed_by": [
     "PRV_247705"
    ],
    "nodes": [
     "J10046",
     "J10047",
     "J10048",
     "J10049",
     "J10050",
     "J10051",
     "J19416",
     "J19417",
     "J19418",
     "J19419"
    ]
   },
   {
    "junctions": 42,
    "demand_Lps": 0.899864,
    "fed_by": [
     "PRV_476769"
    ],
    "nodes": [
     "J14836",
     "J14838",
     "J19985",
     "J22136",
     "J22137",
     "J27278",
     "J27279",
     "J28053",
     "J28054",
     "J28055"
    ]
   },
   {
    "junctions": 35,
    "demand_Lps": 0.550762,
    "fed_by": [
     "PRV_254344"
    ],
    "nodes": [
     "J14059",
     "J14060",
     "J14061",
     "J14063",
     "J14064",
     "J14066",
     "J14135",
     "J14136",
     "J14137",
     "J2898"
    ]
   },
   {
    "junctions": 31,
    "demand_Lps": 0.21898,
    "fed_by": [
     "PRV_253924"
    ],
    "nodes": [
     "J45393",
     "J45394",
     "J45395",
     "J45396",
     "J45397",
     "J45398",
     "J45399",
     "J45405",
     "J45406",
     "J45407"
    ]
   },
   {
    "junctions": 31,
    "demand_Lps": 0.132809,
    "fed_by": [
     "PRV_255729"
    ],
    "nodes": [
     "J52553",
     "J52554",
     "J52555",
     "J52556",
     "J52557",
     "J52558",
     "J52559",
     "J52560",
     "J52561",
     "J52562"
    ]
   },
   {
    "junctions": 30,
    "demand_Lps": 0.56316,
    "fed_by": [
     "PRV_255203"
    ],
    "nodes": [
     "J107059",
     "J31679",
     "J31680",
     "J31681",
     "J31682",
     "J31683",
     "J31684",
     "J31685",
     "J31686",
     "J31687"
    ]
   },
   {
    "junctions": 26,
    "demand_Lps": 0.0349,
    "fed_by": [
     "PRV_633903"
    ],
    "nodes": [
     "J88006",
     "J88007",
     "J88008",
     "J88009",
     "J88010",
     "J88011",
     "J88017",
     "J88018",
     "J88019",
     "J88020"
    ]
   },
   {
    "junctions": 23,
    "demand_Lps": 0.036355,
    "fed_by": [
     "PC_169524"
    ],
    "nodes": [
     "J19347",
     "J19348",
     "J20737",
     "J20738",
     "J20743",
     "J20748",
     "J26328",
     "J26331",
     "J77695",
     "J77702"
    ]
   },
   {
    "junctions": 20,
    "demand_Lps": 0.042859,
    "fed_by": [
     "PU_283457"
    ],
    "nodes": [
     "J37693",
     "J37694",
     "J37695",
     "J37696",
     "J37697",
     "J37698",
     "J37699",
     "J37700",
     "J37701",
     "J37702"
    ]
   },
   {
    "junctions": 17,
    "demand_Lps": 0.010301,
    "fed_by": [
     "PRV_633214"
    ],
    "nodes": [
     "J102929",
     "J87952",
     "J87953",
     "J87954",
     "J87957",
     "J87958",
     "J87959",
     "J87960",
     "J87961",
     "J87962"
    ]
   },
   {
    "junctions": 17,
    "demand_Lps": 0.01818,
    "fed_by": [
     "PRV_254257"
    ],
    "nodes": [
     "J14243",
     "J14244",
     "J14245",
     "J20616",
     "J20617",
     "J20618",
     "J20619",
     "J20620",
     "J22757",
     "J22768"
    ]
   },
   {
    "junctions": 15,
    "demand_Lps": 0.001288,
    "fed_by": [
     "PRV_259335"
    ],
    "nodes": [
     "J107092",
     "J49234",
     "J49235",
     "J49236",
     "J49237",
     "J49238",
     "J50996",
     "J66051",
     "J66052",
     "J66053"
    ]
   },
   {
    "junctions": 14,
    "demand_Lps": 0.006864,
    "fed_by": [
     "PRV_254375"
    ],
    "nodes": [
     "J107056",
     "J44558",
     "J44561",
     "J78513",
     "J78514",
     "J78515",
     "J78516",
     "J78517",
     "J78518",
     "J78525"
    ]
   },
   {
    "junctions": 14,
    "demand_Lps": 0.064753,
    "fed_by": [
     "PU_169530"
    ],
    "nodes": [
     "J20351",
     "J20352",
     "J20353",
     "J20354",
     "J20355",
     "J20778",
     "J20779",
     "J20884",
     "J20885",
     "J26180"
    ]
   },
   {
    "junctions": 14,
    "demand_Lps": 0.09558,
    "fed_by": [
     "PU_593714"
    ],
    "nodes": [
     "J34557",
     "J34558",
     "J37643",
     "J37644",
     "J37645",
     "J37646",
     "J37647",
     "J37648",
     "J39747",
     "J39748"
    ]
   },
   {
    "junctions": 11,
    "demand_Lps": 0.000846,
    "fed_by": [
     "PRV_253233"
    ],
    "nodes": [
     "J106958",
     "J106996",
     "J19745",
     "J43162",
     "J43167",
     "J43180",
     "J43181",
     "J43182",
     "J43185",
     "J43186"
    ]
   },
   {
    "junctions": 11,
    "demand_Lps": 0.067131,
    "fed_by": [
     "PRV_254261"
    ],
    "nodes": [
     "J107044",
     "J14211",
     "J14212",
     "J14213",
     "J20606",
     "J20607",
     "J20608",
     "J20609",
     "J20610",
     "J20613"
    ]
   },
   {
    "junctions": 11,
    "demand_Lps": 0.000897,
    "fed_by": [
     "PRV_256212"
    ],
    "nodes": [
     "J54252",
     "J54253",
     "J54254",
     "J54255",
     "J54256",
     "J54257",
     "J54258",
     "J54259",
     "J54260",
     "J54261"
    ]
   },
   {
    "junctions": 10,
    "demand_Lps": 0.000231,
    "fed_by": [
     "PRV_735043"
    ],
    "nodes": [
     "J96050",
     "J96051",
     "J96053",
     "J96054",
     "J96055",
     "J96056",
     "J96057",
     "J96058",
     "J96067",
     "J96069"
    ]
   },
   {
    "junctions": 9,
    "demand_Lps": 0.005303,
    "fed_by": [
     "PRV_253358"
    ],
    "nodes": [
     "J102835",
     "J102836",
     "J106999",
     "J107107",
     "J43586",
     "J43587",
     "J43588",
     "J78014",
     "J78015"
    ]
   },
   {
    "junctions": 9,
    "demand_Lps": 0.000886,
    "fed_by": [
     "PRV_253652"
    ],
    "nodes": [
     "J21026",
     "J44778",
     "J44780",
     "J44785",
     "J44786",
     "J44787",
     "J44788",
     "J44789",
     "J44790"
    ]
   },
   {
    "junctions": 8,
    "demand_Lps": 0.004156,
    "fed_by": [
     "PC_169544"
    ],
    "nodes": [
     "J106963",
     "J37604",
     "J37614",
     "J37615",
     "J37616",
     "J61587",
     "J97910",
     "J97911"
    ]
   },
   {
    "junctions": 7,
    "demand_Lps": 0.000823,
    "fed_by": [
     "PU_169547"
    ],
    "nodes": [
     "J100164",
     "J106964",
     "J38277",
     "J38278",
     "J38279",
     "J38280",
     "J38283"
    ]
   },
   {
    "junctions": 7,
    "demand_Lps": 0.000747,
    "fed_by": [
     "PRV_253918"
    ],
    "nodes": [
     "J45378",
     "J45379",
     "J45380",
     "J45381",
     "J45382",
     "J45387",
     "J45388"
    ]
   },
   {
    "junctions": 7,
    "demand_Lps": 0.000378,
    "fed_by": [
     "PRV_256186"
    ],
    "nodes": [
     "J54165",
     "J54166",
     "J54167",
     "J54168",
     "J54172",
     "J54173",
     "J54174"
    ]
   },
   {
    "junctions": 6,
    "demand_Lps": 0.174411,
    "fed_by": [
     "PU_169522"
    ],
    "nodes": [
     "J106954",
     "J107138",
     "J21533",
     "J21534",
     "J21548",
     "J21549"
    ]
   },
   {
    "junctions": 6,
    "demand_Lps": 0.000711,
    "fed_by": [
     "PU_169553"
    ],
    "nodes": [
     "J106969",
     "J44419",
     "J44420",
     "J44421",
     "J44422",
     "J93987"
    ]
   },
   {
    "junctions": 6,
    "demand_Lps": 0.000316,
    "fed_by": [
     "PRV_257958"
    ],
    "nodes": [
     "J107072",
     "J61382",
     "J61383",
     "J61386",
     "J61387",
     "J61388"
    ]
   },
   {
    "junctions": 6,
    "demand_Lps": 0.000326,
    "fed_by": [
     "PRV_257970"
    ],
    "nodes": [
     "J107074",
     "J61418",
     "J61423",
     "J61424",
     "J61425",
     "J61426"
    ]
   },
   {
    "junctions": 5,
    "demand_Lps": 0.001186,
    "fed_by": [
     "PU_169541"
    ],
    "nodes": [
     "J107142",
     "J21152",
     "J21154",
     "J26674",
     "J26692"
    ]
   },
   {
    "junctions": 5,
    "demand_Lps": 0.040643,
    "fed_by": [
     "PU_169564"
    ],
    "nodes": [
     "J107147",
     "J12579",
     "J12580",
     "J12581",
     "J52416"
    ]
   },
   {
    "junctions": 5,
    "demand_Lps": 0.062884,
    "fed_by": [
     "PU_498986"
    ],
    "nodes": [
     "J61148",
     "J61149",
     "J74343",
     "J74344",
     "J78210"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.000235,
    "fed_by": [
     "PU_169527"
    ],
    "nodes": [
     "J103603",
     "J107141"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.000176,
    "fed_by": [
     "PU_169514"
    ],
    "nodes": [
     "J107137",
     "J21347"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.000484,
    "fed_by": [
     "PU_169523"
    ],
    "nodes": [
     "J107139",
     "J20537"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.000222,
    "fed_by": [
     "PU_169550"
    ],
    "nodes": [
     "J107144",
     "J40233"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.000366,
    "fed_by": [
     "PU_169558"
    ],
    "nodes": [
     "J107146",
     "J54797"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.025685,
    "fed_by": [
     "PU_169517"
    ],
    "nodes": [
     "J26187",
     "J40717"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_169524"
    ],
    "nodes": [
     "J107140"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_169544"
    ],
    "nodes": [
     "J107143"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_169552"
    ],
    "nodes": [
     "J107145"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_286098"
    ],
    "nodes": [
     "J107148"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_169529"
    ],
    "nodes": [
     "J21084"
    ]
   }
  ]
 },
 "static": {
  "customer_p05_m": 35.6,
  "customer_p50_m": 69.9,
  "customer_p95_m": 95.3,
  "share_customer_demand_below_22m": 0.0038,
  "share_customer_demand_below_0m": 0.0,
  "share_customer_demand_above_80m": 0.2485,
  "share_pipe_length_v_above_2.0": 0.0,
  "share_pipe_length_v_above_2.5": 0.0,
  "share_trunk_length_headloss_above_5m_per_km": 0.0,
  "reservoir_net_supply_Lps": 13.2,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 86,
  "prv_active": 48,
  "pumps_open": 21
 },
 "avg_day_night": {
  "customer_p05_m": 35.5,
  "customer_p50_m": 69.7,
  "customer_p95_m": 94.9,
  "share_customer_demand_below_22m": 0.0039,
  "share_customer_demand_below_0m": 0.0,
  "share_customer_demand_above_80m": 0.2453,
  "share_pipe_length_v_above_2.0": 0.0,
  "share_pipe_length_v_above_2.5": 0.0,
  "share_trunk_length_headloss_above_5m_per_km": 0.0,
  "reservoir_net_supply_Lps": 264.2,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 86,
  "prv_active": 48,
  "pumps_open": 21
 },
 "avg_day_peak_hour": {
  "customer_p05_m": 33.2,
  "customer_p50_m": 65.6,
  "customer_p95_m": 90.6,
  "share_customer_demand_below_22m": 0.0051,
  "share_customer_demand_below_0m": 0.0,
  "share_customer_demand_above_80m": 0.1817,
  "share_pipe_length_v_above_2.0": 0.0,
  "share_pipe_length_v_above_2.5": 0.0,
  "share_trunk_length_headloss_above_5m_per_km": 0.0,
  "reservoir_net_supply_Lps": 1476.7,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 86,
  "prv_active": 48,
  "pumps_open": 21
 },
 "peak_day_peak_hour": {
  "customer_p05_m": 16.9,
  "customer_p50_m": 58.5,
  "customer_p95_m": 84.8,
  "share_customer_demand_below_22m": 0.0362,
  "share_customer_demand_below_0m": 0.0047,
  "share_customer_demand_above_80m": 0.0952,
  "share_pipe_length_v_above_2.0": 0.0005,
  "share_pipe_length_v_above_2.5": 0.0001,
  "share_trunk_length_headloss_above_5m_per_km": 0.01,
  "reservoir_net_supply_Lps": 2768.9,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 85,
  "prv_active": 43,
  "pumps_open": 21
 },
 "fire_flow": {
  "samples": 20,
  "passing_12m": 16,
  "residuals_m": [
   -43.9,
   -25.8,
   -8.5,
   -0.7,
   29.4,
   32.4,
   33.5,
   35.2,
   44.5,
   50.5,
   50.8,
   56.2,
   57.9,
   59.2,
   59.3,
   60.1,
   62.0,
   63.9,
   65.4,
   77.2
  ]
 },
 "epanet_24h": {
  "ok": true,
  "timesteps": 25,
  "customer_junctions_below_0m_by_hour": [
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4,
   4
  ],
  "share_customer_demand_ever_below_0m": 0.0,
  "median_customer_p_by_hour": [
   69.5,
   69.5,
   69.7,
   69.7,
   69.6,
   68.7,
   67.6,
   66.1,
   65.6,
   66.2,
   67.2,
   67.6,
   68.1,
   68.6,
   68.3,
   68.3,
   67.4,
   66.5,
   67.3,
   67.0,
   67.9,
   68.6,
   69.1,
   69.5,
   69.5
  ],
  "share_customer_demand_below_22m_peak": 0.0051,
  "warnings": {
   "WARNING: Negative pressures": 25,
   "WARNING: Pump X closed because cannot deliver head": 5
  }
 },
 "low_pressure_diagnosis": {
  "share_of_customer_demand_below": {
   "0m": {
    "source_too_low": 0.0,
    "prv_setting": 0.0,
    "head_loss": 0.0
   },
   "22m": {
    "source_too_low": 0.0033,
    "prv_setting": 0.0006,
    "head_loss": 0.0013
   }
  },
  "zones_with_low_pressure": 19,
  "zones": [
   {
    "sources": [],
    "node": "J51087",
    "customer_demand_Lps": 1.66,
    "lowest_pressure_m": -20.6,
    "below_0m_Lps": {
     "prv_setting": 0.02
    },
    "below_22m_Lps": {
     "prv_setting": 0.12
    }
   },
   {
    "sources": [
     "RES_259586"
    ],
    "node": "J105218",
    "customer_demand_Lps": 24.13,
    "lowest_pressure_m": -1.6,
    "below_0m_Lps": {
     "source_too_low": 0.0
    },
    "below_22m_Lps": {
     "source_too_low": 0.0
    }
   },
   {
    "sources": [
     "RES_259580"
    ],
    "node": "J38698",
    "customer_demand_Lps": 110.83,
    "lowest_pressure_m": 1.3,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.97,
     "head_loss": 0.71
    }
   },
   {
    "sources": [
     "RES_259570"
    ],
    "node": "J87732",
    "customer_demand_Lps": 50.56,
    "lowest_pressure_m": 9.9,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.71
    }
   },
   {
    "sources": [
     "RES_259548"
    ],
    "node": "J43077",
    "customer_demand_Lps": 13.4,
    "lowest_pressure_m": 5.1,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.42
    }
   },
   {
    "sources": [],
    "node": "J73990",
    "customer_demand_Lps": 0.9,
    "lowest_pressure_m": 13.8,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "prv_setting": 0.21
    }
   },
   {
    "sources": [],
    "node": "J43609",
    "customer_demand_Lps": 4.71,
    "lowest_pressure_m": 20.7,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "head_loss": 0.12
    }
   },
   {
    "sources": [],
    "node": "J15069",
    "customer_demand_Lps": 6.56,
    "lowest_pressure_m": 11.0,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "prv_setting": 0.07,
     "head_loss": 0.04
    }
   },
   {
    "sources": [
     "RES_259576"
    ],
    "node": "J106184",
    "customer_demand_Lps": 12.38,
    "lowest_pressure_m": 5.7,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.1
    }
   },
   {
    "sources": [
     "RES_259574"
    ],
    "node": "J107110",
    "customer_demand_Lps": 13.67,
    "lowest_pressure_m": 6.2,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.01,
     "head_loss": 0.08
    }
   },
   {
    "sources": [
     "RES_259585"
    ],
    "node": "J97108",
    "customer_demand_Lps": 1.76,
    "lowest_pressure_m": 7.8,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.07
    }
   },
   {
    "sources": [
     "RES_259583"
    ],
    "node": "J8048",
    "customer_demand_Lps": 0.12,
    "lowest_pressure_m": 5.9,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.06
    }
   },
   {
    "sources": [
     "RES_259587"
    ],
    "node": "J90100",
    "customer_demand_Lps": 2.68,
    "lowest_pressure_m": 3.3,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.05
    }
   },
   {
    "sources": [
     "RES_259591"
    ],
    "node": "J107085",
    "customer_demand_Lps": 1.29,
    "lowest_pressure_m": 16.0,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.01
    }
   },
   {
    "sources": [],
    "node": "J37648",
    "customer_demand_Lps": 0.07,
    "lowest_pressure_m": 16.0,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.01
    }
   },
   {
    "sources": [],
    "node": "J96882",
    "customer_demand_Lps": 1.19,
    "lowest_pressure_m": 18.9,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "prv_setting": 0.01
    }
   },
   {
    "sources": [
     "RES_259578"
    ],
    "node": "J93930",
    "customer_demand_Lps": 32.57,
    "lowest_pressure_m": 13.1,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.01
    }
   },
   {
    "sources": [
     "RES_259568"
    ],
    "node": "J45101",
    "customer_demand_Lps": 160.89,
    "lowest_pressure_m": 6.5,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.01
    }
   },
   {
    "sources": [
     "RES_259566"
    ],
    "node": "J45585",
    "customer_demand_Lps": 110.82,
    "lowest_pressure_m": 14.4,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.0
    }
   }
  ],
  "bottleneck_count": 8,
  "bottlenecks": [
   {
    "score": 0.6,
    "low_demand_behind_Lps": 0.08,
    "head_loss_m": 20.1,
    "peak_flow_Lps": 34.3,
    "v_max": 1.1,
    "length_m": 4114.8,
    "diameters_mm": [
     200.0
    ],
    "pipe_count": 66,
    "pipes": [
     "P28709",
     "P51169",
     "P31988",
     "P31715",
     "P28346"
    ]
   },
   {
    "score": 0.4,
    "low_demand_behind_Lps": 0.12,
    "head_loss_m": 5.0,
    "peak_flow_Lps": 9.1,
    "v_max": 1.2,
    "length_m": 261.8,
    "diameters_mm": [
     100.0
    ],
    "pipe_count": 12,
    "pipes": [
     "P8351",
     "P8350",
     "P103602",
     "P103641",
     "P103619"
    ]
   },
   {
    "score": 0.2,
    "low_demand_behind_Lps": 0.12,
    "head_loss_m": 3.7,
    "peak_flow_Lps": 13.2,
    "v_max": 1.6,
    "length_m": 354.8,
    "diameters_mm": [
     100.0,
     150.0
    ],
    "pipe_count": 10,
    "pipes": [
     "P12731",
     "P4599",
     "P4600",
     "P4598",
     "P12729"
    ]
   },
   {
    "score": 0.0,
    "low_demand_behind_Lps": 0.0,
    "head_loss_m": 0.0,
    "peak_flow_Lps": 222.1,
    "v_max": 1.4,
    "length_m": 1.0,
    "diameters_mm": [
     450.0
    ],
    "pipe_count": 1,
    "pipes": [
     "L_RES_259566"
    ]
   },
   {
    "score": 0.0,
    "low_demand_behind_Lps": 0.01,
    "head_loss_m": 0.0,
    "peak_flow_Lps": 66.6,
    "v_max": 0.9,
    "length_m": 1.0,
    "diameters_mm": [
     300.0
    ],
    "pipe_count": 1,
    "pipes": [
     "L_RES_259578"
    ]
   },
   {
    "score": 0.0,
    "low_demand_behind_Lps": 0.24,
    "head_loss_m": 0.0,
    "peak_flow_Lps": 23.0,
    "v_max": 0.7,
    "length_m": 4.7,
    "diameters_mm": [
     200.0
    ],
    "pipe_count": 2,
    "pipes": [
     "P16476",
     "P16475"
    ]
   },
   {
    "score": 0.0,
    "low_demand_behind_Lps": 0.12,
    "head_loss_m": 0.1,
    "peak_flow_Lps": 13.4,
    "v_max": 0.8,
    "length_m": 21.1,
    "diameters_mm": [
     150.0
    ],
    "pipe_count": 3,
    "pipes": [
     "P87484",
     "P52500",
     "P70160"
    ]
   },
   {
    "score": 0.0,
    "low_demand_behind_Lps": 0.17,
    "head_loss_m": 0.1,
    "peak_flow_Lps": 105.5,
    "v_max": 1.0,
    "length_m": 21.0,
    "diameters_mm": [
     375.0
    ],
    "pipe_count": 3,
    "pipes": [
     "P93243",
     "P93242",
     "P93244"
    ]
   }
  ]
 }
}
```
