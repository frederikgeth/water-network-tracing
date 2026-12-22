# Townsville model - sanity report

Smell tests, not validation. Criteria and sources: see README.md and cities/townsville/city.toml.

| Check | Model | Verdict |
|---|---|---|
| Mains length vs KPI (2,641 km) | 2765.4 km | PASS |
| Customers vs connections (79.6k connections / 89.8k properties) | 76590 | PASS |
| Main length per customer (KPI ~29 m/property; range 20-45) | 36.1 m | PASS |
| Average-day demand vs sourced (1,559 L/s) | 1558.7 L/s | PASS |
| Demand per capita (KPI 660 L/p/d; design AD 600-660) | 660 L/p/d | PASS |
| Share of length < DN100 (rider mains) | 17.8% | PASS |
| Dead-end junction share | 10.3% | PASS |
| Demand that no reservoir can feed | 0 L/s, 0 unreachable pockets | PASS |
| Zones without reservoir or demand, over 2 nodes (head undetermined) | 0 | PASS |
| Zones fed only through pumps or PRVs (head undetermined if these close) | 29 of 51, 412 nodes, 26.4 L/s | INFO |
| Devices bypassed by open pipes | 13 of 21 pumps, 27 of 55 PRVs | INFO |
| Pumps whose static lift exceeds their shutoff head (assessed: pumps between two zones with reservoirs) | 0 of 4 assessed, 21 open | INFO |
| Pipes under 1 m; node pairs joined by parallel pipes | 890 of 30513; 442 | INFO |
| Near-static pressure > 80 m (share of customer demand) | 21.8% | FAIL |
| Avg-day peak hour: demand below 22 m | 5.3% | FAIL |
| Avg-day peak hour: median customer pressure | 62.7 m | PASS |
| Avg-day peak hour: pipe length with v > 2.5 m/s | 0.02% | PASS |
| Avg-day peak hour: trunk length with > 5 m/km | 0.2% | PASS |
| Avg-day peak hour: reservoir gross inflow (circulation artefact) | 0.0 L/s vs net 2409.1 | PASS |
| Design peak day x peak hour: demand below 22 m | 7.6% | WARN |
| EPANET 2.2 runs 24 h extended period | 25 steps, warnings 120 | PASS |
| EPANET: hydraulically balanced at every step | 0 unbalanced steps | PASS |
| EPANET: peak-hour demand below 22 m | 5.3% | FAIL |
| EPANET vs WNTR: peak-hour demand below 22 m | 5.3% vs 5.3% | PASS |
| EPANET 24 h: demand ever below 0 m, by cause | 0.3%: source too low 0.0%, PRV setting 0.0%, head loss 0.3% | INFO |
| EPANET 24 h: demand ever below 22 m, by cause | 5.4%: source too low 0.5%, PRV setting 0.1%, head loss 4.7% | INFO |
| Worst bottleneck (pipes over the head loss or velocity limit that supply low-pressure demand) | P16955: DN100-300, 2598 m, 85 L/s, loses 38 m before 49 L/s of low-pressure demand; 23 in all | INFO |
| Fire flow 15 L/s at peak hour, residual >= 12 m | 17/20 hydrants | PASS |

## Raw metrics

```json
{
 "structure": {
  "pipe_km": 2765.4,
  "length_share_by_diameter": {
   "<DN100": 0.178,
   "DN100": 0.409,
   "DN101-299": 0.238,
   "DN300-599": 0.12,
   ">=DN600": 0.056
  },
  "junction_mean_degree": 2.53,
  "dead_end_share": 0.103,
  "independent_loops": 6340,
  "components": 4,
  "junction_elev_min_p50_max_m": [
   -4.3,
   12.9,
   900.3
  ],
  "meters_allocated": 76590,
  "m_main_per_meter": 36.1,
  "avg_day_demand_Lps": 1558.7,
  "avg_day_demand_L_per_person_day": 660.0,
  "peak_hour_of_avg_day": 7,
  "avg_day_peak_hour_factor": 1.55
 },
 "structural_checks": {
  "unfeedable_demand_Lps": 0,
  "unfeedable_pockets": [],
  "zones": 51,
  "zones_without_reservoir": 29,
  "zones_without_reservoir_junctions": 412,
  "zones_without_reservoir_demand_Lps": 26.4,
  "zones_without_reservoir_stubs": 17,
  "zones_without_reservoir_or_demand": 3,
  "zones_without_reservoir_or_demand_above_stub": 0,
  "open_pumps": 21,
  "bypassed_pumps": [
   "PU_01452",
   "PU_0398",
   "PU_14129",
   "PU_30689",
   "PU_30695",
   "PU_30696",
   "PU_33499",
   "PU_33540",
   "PU_65278",
   "PU_COT423",
   "PU_KulburnBooster",
   "PU_RRDWPS",
   "PU_W118775"
  ],
  "open_valves": 55,
  "bypassed_valves": [
   "PRV_238597V1",
   "PRV_30733",
   "PRV_30746",
   "PRV_30747",
   "PRV_30750",
   "PRV_30755",
   "PRV_30756",
   "PRV_V10750",
   "PRV_V1323",
   "PRV_V16479",
   "PRV_V16634",
   "PRV_V16708",
   "PRV_V18086",
   "PRV_V18550",
   "PRV_V18551",
   "PRV_V18557",
   "PRV_V18560",
   "PRV_V18584",
   "PRV_V19047",
   "PRV_V19447",
   "PRV_V19448",
   "PRV_V19963",
   "PRV_V21269",
   "PRV_V21270",
   "PRV_V21453",
   "PRV_V21454",
   "PRV_W117933"
  ],
  "pumps_lift_assessed": 4,
  "pumps_below_static_lift": [],
  "pipes": 30513,
  "pipes_under_1m": 890,
  "parallel_pipe_pairs": 442,
  "floating_zones": [
   {
    "junctions": 131,
    "demand_Lps": 8.417447,
    "fed_by": [
     "PRV_V17353"
    ],
    "nodes": [
     "J13235",
     "J13236",
     "J13237",
     "J13238",
     "J13265",
     "J13266",
     "J13267",
     "J13268",
     "J13298",
     "J13299"
    ]
   },
   {
    "junctions": 59,
    "demand_Lps": 7.412332,
    "fed_by": [
     "PRV_V8174"
    ],
    "nodes": [
     "J13492",
     "J13493",
     "J13496",
     "J13499",
     "J13514",
     "J13520",
     "J13528",
     "J13529",
     "J13541",
     "J13542"
    ]
   },
   {
    "junctions": 53,
    "demand_Lps": 3.185038,
    "fed_by": [
     "PRV_V16923"
    ],
    "nodes": [
     "J17511",
     "J17512",
     "J17543",
     "J17544",
     "J17545",
     "J17546",
     "J17547",
     "J17548",
     "J17549",
     "J17550"
    ]
   },
   {
    "junctions": 42,
    "demand_Lps": 1.807684,
    "fed_by": [
     "PRV_30737"
    ],
    "nodes": [
     "J13855",
     "J13856",
     "J13857",
     "J13870",
     "J13871",
     "J13872",
     "J13873",
     "J13874",
     "J13875",
     "J13876"
    ]
   },
   {
    "junctions": 36,
    "demand_Lps": 1.529699,
    "fed_by": [
     "PRV_V16105",
     "PRV_V25058"
    ],
    "nodes": [
     "J21790",
     "J24417",
     "J24463",
     "J4213",
     "J4214",
     "J4215",
     "J4216",
     "J4219",
     "J4220",
     "J4239"
    ]
   },
   {
    "junctions": 27,
    "demand_Lps": 1.140981,
    "fed_by": [
     "PRV_30734"
    ],
    "nodes": [
     "J18046",
     "J24435",
     "J24436",
     "J8099",
     "J8101",
     "J8102",
     "J8106",
     "J8107",
     "J8108",
     "J8109"
    ]
   },
   {
    "junctions": 12,
    "demand_Lps": 0.735072,
    "fed_by": [
     "PRV_V5210"
    ],
    "nodes": [
     "J13858",
     "J13859",
     "J13860",
     "J13861",
     "J13862",
     "J13863",
     "J13864",
     "J13865",
     "J13866",
     "J13867"
    ]
   },
   {
    "junctions": 9,
    "demand_Lps": 0.000531,
    "fed_by": [
     "PRV_V20753"
    ],
    "nodes": [
     "J20306",
     "J20307",
     "J20308",
     "J20309",
     "J20391",
     "J21801",
     "J22029",
     "J24396",
     "J5693"
    ]
   },
   {
    "junctions": 5,
    "demand_Lps": 0.80338,
    "fed_by": [
     "PRV_30748"
    ],
    "nodes": [
     "J13508",
     "J13512",
     "J13513",
     "J13516",
     "J24449"
    ]
   },
   {
    "junctions": 4,
    "demand_Lps": 0.001466,
    "fed_by": [
     "PRV_30739"
    ],
    "nodes": [
     "J15893",
     "J24440",
     "J8216",
     "J8217"
    ]
   },
   {
    "junctions": 4,
    "demand_Lps": 0.460825,
    "fed_by": [
     "PRV_V13494"
    ],
    "nodes": [
     "J24410",
     "J7766",
     "J7767",
     "J7768"
    ]
   },
   {
    "junctions": 3,
    "demand_Lps": 0.471411,
    "fed_by": [
     "PRV_30738"
    ],
    "nodes": [
     "J10656",
     "J24439",
     "J8248"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.000264,
    "fed_by": [
     "PU_W1321"
    ],
    "nodes": [
     "J14020",
     "J22017"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.195499,
    "fed_by": [
     "PRV_V15196"
    ],
    "nodes": [
     "J16419",
     "J16420"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 2.2e-05,
    "fed_by": [
     "PRV_30752"
    ],
    "nodes": [
     "J18939",
     "J24453"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 6e-06,
    "fed_by": [
     "PRV_30751"
    ],
    "nodes": [
     "J18940",
     "J24452"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 8e-06,
    "fed_by": [
     "PRV_30736"
    ],
    "nodes": [
     "J24437",
     "J8122"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.000254,
    "fed_by": [
     "PRV_30740"
    ],
    "nodes": [
     "J24441",
     "J8219"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 1e-05,
    "fed_by": [
     "PRV_30742"
    ],
    "nodes": [
     "J24442",
     "J8999"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.011986,
    "fed_by": [
     "PU_3384"
    ],
    "nodes": [
     "J6631",
     "J6632"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.004986,
    "fed_by": [
     "PRV_30754"
    ],
    "nodes": [
     "J7165",
     "J7166"
    ]
   },
   {
    "junctions": 2,
    "demand_Lps": 0.000857,
    "fed_by": [
     "PRV_30735"
    ],
    "nodes": [
     "J8282",
     "J8285"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PRV_30731"
    ],
    "nodes": [
     "J18874"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.084553,
    "fed_by": [
     "PRV_V15195"
    ],
    "nodes": [
     "J21803"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_TempPS"
    ],
    "nodes": [
     "J23370"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.001098,
    "fed_by": [
     "PRV_202259V2"
    ],
    "nodes": [
     "J24423"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 7.4e-05,
    "fed_by": [
     "PRV_V23626"
    ],
    "nodes": [
     "J24462"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.0,
    "fed_by": [
     "PU_2655"
    ],
    "nodes": [
     "J4870"
    ]
   },
   {
    "junctions": 1,
    "demand_Lps": 0.125374,
    "fed_by": [
     "PRV_30741"
    ],
    "nodes": [
     "J8998"
    ]
   }
  ]
 },
 "static": {
  "customer_p05_m": 47.0,
  "customer_p50_m": 74.5,
  "customer_p95_m": 83.1,
  "share_customer_demand_below_22m": 0.0092,
  "share_customer_demand_below_0m": 0.0011,
  "share_customer_demand_above_80m": 0.2177,
  "share_pipe_length_v_above_2.0": 0.0003,
  "share_pipe_length_v_above_2.5": 0.0001,
  "share_trunk_length_headloss_above_5m_per_km": 0.0001,
  "reservoir_net_supply_Lps": 33.0,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 27,
  "prv_active": 19,
  "pumps_open": 21
 },
 "avg_day_night": {
  "customer_p05_m": 44.4,
  "customer_p50_m": 68.9,
  "customer_p95_m": 78.2,
  "share_customer_demand_below_22m": 0.0097,
  "share_customer_demand_below_0m": 0.0012,
  "share_customer_demand_above_80m": 0.0245,
  "share_pipe_length_v_above_2.0": 0.0003,
  "share_pipe_length_v_above_2.5": 0.0001,
  "share_trunk_length_headloss_above_5m_per_km": 0.0001,
  "reservoir_net_supply_Lps": 660.4,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 24,
  "prv_active": 19,
  "pumps_open": 21
 },
 "avg_day_peak_hour": {
  "customer_p05_m": 8.3,
  "customer_p50_m": 62.7,
  "customer_p95_m": 71.2,
  "share_customer_demand_below_22m": 0.0527,
  "share_customer_demand_below_0m": 0.003,
  "share_customer_demand_above_80m": 0.0103,
  "share_pipe_length_v_above_2.0": 0.001,
  "share_pipe_length_v_above_2.5": 0.0002,
  "share_trunk_length_headloss_above_5m_per_km": 0.0018,
  "reservoir_net_supply_Lps": 2409.1,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 18,
  "prv_active": 21,
  "pumps_open": 21
 },
 "peak_day_peak_hour": {
  "customer_p05_m": -26.2,
  "customer_p50_m": 54.3,
  "customer_p95_m": 65.4,
  "share_customer_demand_below_22m": 0.0756,
  "share_customer_demand_below_0m": 0.0386,
  "share_customer_demand_above_80m": 0.0077,
  "share_pipe_length_v_above_2.0": 0.002,
  "share_pipe_length_v_above_2.5": 0.0012,
  "share_trunk_length_headloss_above_5m_per_km": 0.0069,
  "reservoir_net_supply_Lps": 4517.1,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 16,
  "prv_active": 21,
  "pumps_open": 21
 },
 "fire_flow": {
  "samples": 20,
  "passing_12m": 17,
  "residuals_m": [
   6.2,
   6.5,
   8.8,
   25.1,
   44.1,
   45.0,
   45.5,
   46.8,
   50.1,
   51.5,
   52.4,
   54.2,
   57.5,
   59.3,
   60.5,
   61.3,
   63.0,
   65.2,
   66.5,
   67.8
  ]
 },
 "epanet_24h": {
  "ok": true,
  "timesteps": 25,
  "customer_junctions_below_0m_by_hour": [
   43,
   43,
   43,
   43,
   43,
   46,
   58,
   84,
   64,
   62,
   60,
   60,
   59,
   58,
   58,
   59,
   59,
   60,
   60,
   54,
   49,
   47,
   44,
   43,
   43
  ],
  "share_customer_demand_ever_below_0m": 0.003,
  "median_customer_p_by_hour": [
   68.6,
   68.8,
   68.9,
   68.9,
   68.7,
   67.6,
   64.7,
   62.4,
   62.7,
   63.9,
   64.7,
   65.0,
   65.5,
   65.6,
   65.6,
   65.5,
   65.0,
   64.2,
   64.1,
   65.3,
   66.5,
   67.3,
   67.9,
   68.3,
   68.6
  ],
  "share_customer_demand_below_22m_peak": 0.0533,
  "warnings": {
   "WARNING: Negative pressures": 25,
   "WARNING: Pump X closed because cannot deliver head": 95
  }
 },
 "low_pressure_diagnosis": {
  "share_of_customer_demand_below": {
   "0m": {
    "source_too_low": 0.0,
    "prv_setting": 0.0,
    "head_loss": 0.003
   },
   "22m": {
    "source_too_low": 0.0055,
    "prv_setting": 0.0014,
    "head_loss": 0.0467
   }
  },
  "zones_with_low_pressure": 10,
  "zones": [
   {
    "sources": [
     "RES_2",
     "RES_ElliotSprR",
     "RES_0",
     "RES_12106",
     "RES_DR1A"
    ],
    "node": "J24300",
    "customer_demand_Lps": 1333.04,
    "lowest_pressure_m": -46.1,
    "below_0m_Lps": {
     "head_loss": 4.31
    },
    "below_22m_Lps": {
     "head_loss": 65.91
    }
   },
   {
    "sources": [
     "RES_62121",
     "RES_RES56",
     "WTP_GWTP"
    ],
    "node": "J22031",
    "customer_demand_Lps": 3.9,
    "lowest_pressure_m": 4.6,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 3.9
    }
   },
   {
    "sources": [
     "RES_W1382"
    ],
    "node": "J17391",
    "customer_demand_Lps": 3.2,
    "lowest_pressure_m": 4.7,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 3.2
    }
   },
   {
    "sources": [],
    "node": "J22846",
    "customer_demand_Lps": 6.56,
    "lowest_pressure_m": 11.9,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "prv_setting": 1.94,
     "head_loss": 0.17
    }
   },
   {
    "sources": [
     "RES_PalR",
     "WTP_PWTP"
    ],
    "node": "J18806",
    "customer_demand_Lps": 1.23,
    "lowest_pressure_m": 4.9,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.72
    }
   },
   {
    "sources": [
     "RES_RsRdgR"
    ],
    "node": "J24415",
    "customer_demand_Lps": 0.83,
    "lowest_pressure_m": 16.6,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "head_loss": 0.08
    }
   },
   {
    "sources": [],
    "node": "J24410",
    "customer_demand_Lps": 0.45,
    "lowest_pressure_m": 16.6,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "head_loss": 0.04
    }
   },
   {
    "sources": [
     "RES_CastleHillRes"
    ],
    "node": "J18894",
    "customer_demand_Lps": 0.05,
    "lowest_pressure_m": 5.6,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.03
    }
   },
   {
    "sources": [
     "RES_03275",
     "RES_TCR"
    ],
    "node": "J4923",
    "customer_demand_Lps": 2.63,
    "lowest_pressure_m": 14.9,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "head_loss": 0.01
    }
   },
   {
    "sources": [
     "RES_6570"
    ],
    "node": "J17599",
    "customer_demand_Lps": 1.69,
    "lowest_pressure_m": 6.3,
    "below_0m_Lps": {},
    "below_22m_Lps": {
     "source_too_low": 0.0
    }
   }
  ],
  "bottleneck_count": 23,
  "bottlenecks": [
   {
    "score": 1493.4,
    "low_demand_behind_Lps": 49.03,
    "head_loss_m": 38.0,
    "peak_flow_Lps": 85.2,
    "v_max": 4.1,
    "length_m": 2598.3,
    "diameters_mm": [
     100.0,
     150.0,
     200.0,
     250.0,
     300.0
    ],
    "pipe_count": 37,
    "pipes": [
     "P16955",
     "P16872",
     "P16932",
     "P17082",
     "P16916"
    ]
   },
   {
    "score": 45.4,
    "low_demand_behind_Lps": 4.32,
    "head_loss_m": 10.8,
    "peak_flow_Lps": 6.1,
    "v_max": 3.1,
    "length_m": 59.1,
    "diameters_mm": [
     50.0
    ],
    "pipe_count": 1,
    "pipes": [
     "P23281"
    ]
   },
   {
    "score": 41.8,
    "low_demand_behind_Lps": 67.46,
    "head_loss_m": 0.7,
    "peak_flow_Lps": 1994.1,
    "v_max": 7.1,
    "length_m": 148.8,
    "diameters_mm": [
     450.0,
     500.0,
     600.0
    ],
    "pipe_count": 8,
    "pipes": [
     "P11009",
     "P21167",
     "P21170",
     "P21166",
     "P11020"
    ]
   },
   {
    "score": 21.1,
    "low_demand_behind_Lps": 49.03,
    "head_loss_m": 0.5,
    "peak_flow_Lps": 72.6,
    "v_max": 4.1,
    "length_m": 4.4,
    "diameters_mm": [
     150.0
    ],
    "pipe_count": 3,
    "pipes": [
     "P24826",
     "P29676",
     "P25057"
    ]
   },
   {
    "score": 10.1,
    "low_demand_behind_Lps": 0.62,
    "head_loss_m": 19.3,
    "peak_flow_Lps": 36.4,
    "v_max": 7.2,
    "length_m": 827.7,
    "diameters_mm": [
     80.0,
     100.0,
     150.0,
     200.0
    ],
    "pipe_count": 13,
    "pipes": [
     "P20430",
     "P20416",
     "P16822",
     "P20420",
     "P20417"
    ]
   },
   {
    "score": 4.1,
    "low_demand_behind_Lps": 51.69,
    "head_loss_m": 1.8,
    "peak_flow_Lps": 258.0,
    "v_max": 1.2,
    "length_m": 589.5,
    "diameters_mm": [
     525.0
    ],
    "pipe_count": 3,
    "pipes": [
     "P13909",
     "P5271",
     "P13908"
    ]
   },
   {
    "score": 2.5,
    "low_demand_behind_Lps": 2.94,
    "head_loss_m": 2.0,
    "peak_flow_Lps": 6.0,
    "v_max": 0.8,
    "length_m": 225.6,
    "diameters_mm": [
     100.0
    ],
    "pipe_count": 4,
    "pipes": [
     "P13948",
     "P13947",
     "P29169",
     "P22851"
    ]
   },
   {
    "score": 1.7,
    "low_demand_behind_Lps": 11.85,
    "head_loss_m": 0.2,
    "peak_flow_Lps": 17.6,
    "v_max": 2.2,
    "length_m": 3.6,
    "diameters_mm": [
     100.0
    ],
    "pipe_count": 2,
    "pipes": [
     "P20740",
     "P20739"
    ]
   },
   {
    "score": 0.5,
    "low_demand_behind_Lps": 0.43,
    "head_loss_m": 1.9,
    "peak_flow_Lps": 1.6,
    "v_max": 0.8,
    "length_m": 118.1,
    "diameters_mm": [
     50.0
    ],
    "pipe_count": 1,
    "pipes": [
     "P24045"
    ]
   },
   {
    "score": 0.5,
    "low_demand_behind_Lps": 0.16,
    "head_loss_m": 7.1,
    "peak_flow_Lps": 17.1,
    "v_max": 1.0,
    "length_m": 785.1,
    "diameters_mm": [
     100.0,
     150.0
    ],
    "pipe_count": 19,
    "pipes": [
     "P8801",
     "P8822",
     "P5083",
     "P5711",
     "P5085"
    ]
   },
   {
    "score": 0.4,
    "low_demand_behind_Lps": 3.0,
    "head_loss_m": 0.7,
    "peak_flow_Lps": 6.9,
    "v_max": 0.9,
    "length_m": 119.7,
    "diameters_mm": [
     100.0
    ],
    "pipe_count": 2,
    "pipes": [
     "P3044",
     "P21515"
    ]
   },
   {
    "score": 0.2,
    "low_demand_behind_Lps": 2.76,
    "head_loss_m": 0.1,
    "peak_flow_Lps": 269.4,
    "v_max": 1.7,
    "length_m": 23.8,
    "diameters_mm": [
     450.0
    ],
    "pipe_count": 2,
    "pipes": [
     "P10229",
     "P10230"
    ]
   },
   {
    "score": 0.2,
    "low_demand_behind_Lps": 0.99,
    "head_loss_m": 1.3,
    "peak_flow_Lps": 7.2,
    "v_max": 0.9,
    "length_m": 229.8,
    "diameters_mm": [
     100.0
    ],
    "pipe_count": 3,
    "pipes": [
     "P2729",
     "P7976",
     "P22154"
    ]
   },
   {
    "score": 0.2,
    "low_demand_behind_Lps": 0.16,
    "head_loss_m": 2.2,
    "peak_flow_Lps": 0.4,
    "v_max": 0.5,
    "length_m": 220.8,
    "diameters_mm": [
     32.0
    ],
    "pipe_count": 3,
    "pipes": [
     "P9720",
     "P9719",
     "P10981"
    ]
   },
   {
    "score": 0.1,
    "low_demand_behind_Lps": 2.11,
    "head_loss_m": 0.1,
    "peak_flow_Lps": 11.8,
    "v_max": 1.5,
    "length_m": 2.1,
    "diameters_mm": [
     100.0
    ],
    "pipe_count": 1,
    "pipes": [
     "P20324"
    ]
   },
   {
    "score": 0.1,
    "low_demand_behind_Lps": 1.1,
    "head_loss_m": 0.1,
    "peak_flow_Lps": 1.6,
    "v_max": 0.8,
    "length_m": 4.5,
    "diameters_mm": [
     50.0
    ],
    "pipe_count": 1,
    "pipes": [
     "P22078_2"
    ]
   },
   {
    "score": 0.1,
    "low_demand_behind_Lps": 2.94,
    "head_loss_m": 0.2,
    "peak_flow_Lps": 6.0,
    "v_max": 0.8,
    "length_m": 38.6,
    "diameters_mm": [
     100.0
    ],
    "pipe_count": 1,
    "pipes": [
     "P22849"
    ]
   },
   {
    "score": 0.0,
    "low_demand_behind_Lps": 2.14,
    "head_loss_m": 0.0,
    "peak_flow_Lps": 25.0,
    "v_max": 0.6,
    "length_m": 5.0,
    "diameters_mm": [
     225.0
    ],
    "pipe_count": 1,
    "pipes": [
     "P10897"
    ]
   },
   {
    "score": 0.0,
    "low_demand_behind_Lps": 0.55,
    "head_loss_m": 0.0,
    "peak_flow_Lps": 41.2,
    "v_max": 1.3,
    "length_m": 3.8,
    "diameters_mm": [
     200.0
    ],
    "pipe_count": 1,
    "pipes": [
     "P23908"
    ]
   },
   {
    "score": 0.0,
    "low_demand_behind_Lps": 0.01,
    "head_loss_m": 7.9,
    "peak_flow_Lps": 2.2,
    "v_max": 1.1,
    "length_m": 180.8,
    "diameters_mm": [
     50.0
    ],
    "pipe_count": 2,
    "pipes": [
     "P24775",
     "P24783"
    ]
   }
  ]
 }
}
```
