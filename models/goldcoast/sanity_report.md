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
| Avg-day peak hour: demand below 22 m | 16.2% | FAIL |
| Avg-day peak hour: median customer pressure | 56.6 m | PASS |
| Avg-day peak hour: pipe length with v > 2.5 m/s | 0.13% | PASS |
| Avg-day peak hour: trunk length with > 5 m/km | 2.3% | PASS |
| Avg-day peak hour: reservoir gross inflow (circulation artefact) | 0.0 L/s vs net 4106.7 | PASS |
| Design peak day x peak hour: demand below 22 m | 25.3% | FAIL |
| GC design: PH = 4.65x AD, reservoirs -30% of depth, design C: demand below 22 m | 30.3% | FAIL |
| Near-static pressure > 55 m (target maximum) | 66.2% | WARN |
| GC design: fire flow 15 L/s from up to 1 hydrants, 2/3 PH background, residual >= 12 m | 6/20 hydrants | FAIL |
| EPANET 2.2 runs 24 h extended period | 25 steps, warnings 309 | PASS |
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
 "static": {
  "customer_p05_m": 16.4,
  "customer_p50_m": 68.6,
  "customer_p95_m": 135.3,
  "share_customer_demand_below_22m": 0.0665,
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
  "share_customer_demand_below_22m": 0.0792,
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
  "share_customer_demand_below_0m": 0.1005,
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
  "share_customer_demand_below_0m": 0.2089,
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
   "WARNING: Pump X closed because cannot deliver head": 151,
   "WARNING: Node X disconnected": 114,
   "WARNING: System disconnected because of Link X": 19
  }
 }
}
```
