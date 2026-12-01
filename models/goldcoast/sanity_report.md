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
| Near-static pressure > 80 m (share of customer demand) | 32.3% | FAIL |
| Avg-day peak hour: demand below 22 m | 13.9% | FAIL |
| Avg-day peak hour: median customer pressure | 58.2 m | PASS |
| Avg-day peak hour: pipe length with v > 2.5 m/s | 0.09% | PASS |
| Avg-day peak hour: trunk length with > 5 m/km | 0.8% | PASS |
| Avg-day peak hour: reservoir gross inflow (circulation artefact) | 0.0 L/s vs net 3241.2 | PASS |
| Design peak day x peak hour: demand below 22 m | 22.1% | FAIL |
| EPANET 2.2 runs 24 h extended period | 25 steps, warnings 523 | PASS |
| EPANET: hydraulically balanced at every step | 2 unbalanced steps | FAIL |
| EPANET: peak-hour demand below 22 m | 16.0% | FAIL |
| EPANET vs WNTR: peak-hour demand below 22 m | 16.0% vs 13.9% | FAIL |
| Fire flow 15 L/s at peak hour, residual >= 12 m | 18/20 hydrants | PASS |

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
  "avg_day_peak_hour_factor": 1.55
 },
 "static": {
  "customer_p05_m": 16.0,
  "customer_p50_m": 68.5,
  "customer_p95_m": 135.2,
  "share_customer_demand_below_22m": 0.0669,
  "share_customer_demand_below_0m": 0.0193,
  "share_customer_demand_above_80m": 0.3227,
  "share_pipe_length_v_above_2.0": 0.0001,
  "share_pipe_length_v_above_2.5": 0.0,
  "share_trunk_length_headloss_above_5m_per_km": 0.0,
  "reservoir_net_supply_Lps": 45.6,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 86,
  "prv_active": 49,
  "pumps_open": 54
 },
 "avg_day_night": {
  "customer_p05_m": 9.0,
  "customer_p50_m": 64.7,
  "customer_p95_m": 130.9,
  "share_customer_demand_below_22m": 0.0834,
  "share_customer_demand_below_0m": 0.0307,
  "share_customer_demand_above_80m": 0.279,
  "share_pipe_length_v_above_2.0": 0.0002,
  "share_pipe_length_v_above_2.5": 0.0002,
  "share_trunk_length_headloss_above_5m_per_km": 0.0,
  "reservoir_net_supply_Lps": 912.8,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 79,
  "prv_active": 45,
  "pumps_open": 54
 },
 "avg_day_peak_hour": {
  "customer_p05_m": -1.6,
  "customer_p50_m": 58.2,
  "customer_p95_m": 125.9,
  "share_customer_demand_below_22m": 0.1391,
  "share_customer_demand_below_0m": 0.0576,
  "share_customer_demand_above_80m": 0.1669,
  "share_pipe_length_v_above_2.0": 0.0014,
  "share_pipe_length_v_above_2.5": 0.0009,
  "share_trunk_length_headloss_above_5m_per_km": 0.0075,
  "reservoir_net_supply_Lps": 3241.2,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 80,
  "prv_active": 41,
  "pumps_open": 54
 },
 "peak_day_peak_hour": {
  "customer_p05_m": -70.1,
  "customer_p50_m": 51.3,
  "customer_p95_m": 119.9,
  "share_customer_demand_below_22m": 0.221,
  "share_customer_demand_below_0m": 0.1271,
  "share_customer_demand_above_80m": 0.114,
  "share_pipe_length_v_above_2.0": 0.0064,
  "share_pipe_length_v_above_2.5": 0.0026,
  "share_trunk_length_headloss_above_5m_per_km": 0.0396,
  "reservoir_net_supply_Lps": 6077.3,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 73,
  "prv_active": 41,
  "pumps_open": 54
 },
 "fire_flow": {
  "samples": 20,
  "passing_12m": 18,
  "residuals_m": [
   -37.2,
   4.2,
   27.5,
   29.0,
   31.8,
   37.5,
   39.2,
   42.0,
   47.6,
   49.1,
   49.7,
   59.1,
   61.3,
   66.8,
   70.6,
   80.7,
   84.6,
   87.4,
   87.5,
   112.0
  ]
 },
 "epanet_24h": {
  "ok": true,
  "timesteps": 25,
  "median_customer_p_by_hour": [
   65.2,
   63.7,
   64.6,
   64.6,
   64.5,
   63.1,
   57.1,
   55.6,
   55.6,
   55.9,
   56.4,
   56.9,
   58.2,
   58.5,
   58.5,
   58.2,
   57.2,
   56.3,
   56.3,
   58.5,
   61.2,
   62.8,
   63.5,
   64.1,
   64.4
  ],
  "share_customer_demand_below_22m_peak": 0.1596,
  "warnings": {
   "WARNING: Negative pressures": 25,
   "WARNING: PRV X open but cannot deliver pressure": 50,
   "WARNING: Pump X closed because cannot deliver head": 146,
   "WARNING: System unbalanced": 2,
   "WARNING: Node X disconnected": 250,
   "WARNING: 4 additional nodes disconnected": 5,
   "WARNING: System disconnected because of Link X": 25,
   "WARNING: 10 additional nodes disconnected": 20
  }
 }
}
```
