# Logan model - sanity report

Smell tests, not validation. Criteria and sources: see README.md and cities/logan/city.toml.

| Check | Model | Verdict |
|---|---|---|
| Mains length vs KPI (2,695 km) | 2666.8 km | PASS |
| Main length per customer (KPI ~19 m/property; range 10-30) | 19.5 m | PASS |
| Average-day demand vs sourced (853 L/s) | 866.9 L/s | PASS |
| Demand per capita (KPI 196 L/p/d) | 200 L/p/d | PASS |
| Share of length < DN100 (rider mains) | 3.7% | PASS |
| Dead-end junction share | 5.2% | PASS |
| Near-static pressure > 80 m (share of customer demand) | 40.6% | FAIL |
| Avg-day peak hour: demand below 22 m | 14.3% | FAIL |
| Avg-day peak hour: median customer pressure | 53.7 m | PASS |
| Avg-day peak hour: pipe length with v > 2.5 m/s | 0.13% | PASS |
| Avg-day peak hour: trunk length with > 5 m/km | 0.5% | PASS |
| Avg-day peak hour: reservoir gross inflow (circulation artefact) | 0.0 L/s vs net 1476.7 | PASS |
| Design peak day x peak hour: demand below 22 m | 32.0% | FAIL |
| EPANET 2.2 runs 24 h extended period | 25 steps, warnings 36 | PASS |
| EPANET: hydraulically balanced at every step | 0 unbalanced steps | PASS |
| EPANET: peak-hour demand below 22 m | 14.3% | FAIL |
| EPANET vs WNTR: peak-hour demand below 22 m | 14.3% vs 14.3% | PASS |
| Fire flow 15 L/s at peak hour, residual >= 12 m | 16/20 hydrants | PASS |

## Raw metrics

```json
{
 "structure": {
  "pipe_km": 2666.8,
  "length_share_by_diameter": {
   "<DN100": 0.037,
   "DN100": 0.44,
   "DN101-299": 0.399,
   "DN300-599": 0.073,
   ">=DN600": 0.05
  },
  "junction_mean_degree": 2.07,
  "dead_end_share": 0.052,
  "independent_loops": 3577,
  "components": 2,
  "junction_elev_min_p50_max_m": [
   -0.2,
   34.4,
   172.7
  ],
  "meters_allocated": 136820,
  "m_main_per_meter": 19.5,
  "avg_day_demand_Lps": 866.9,
  "avg_day_demand_L_per_person_day": 200.0,
  "peak_hour_of_avg_day": 8,
  "avg_day_peak_hour_factor": 1.7
 },
 "static": {
  "customer_p05_m": 38.5,
  "customer_p50_m": 73.0,
  "customer_p95_m": 95.4,
  "share_customer_demand_below_22m": 0.0038,
  "share_customer_demand_below_0m": 0.0,
  "share_customer_demand_above_80m": 0.4056,
  "share_pipe_length_v_above_2.0": 0.0,
  "share_pipe_length_v_above_2.5": 0.0,
  "share_trunk_length_headloss_above_5m_per_km": 0.0,
  "reservoir_net_supply_Lps": 13.2,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 102,
  "prv_active": 42,
  "pumps_open": 22
 },
 "avg_day_night": {
  "customer_p05_m": 32.5,
  "customer_p50_m": 67.2,
  "customer_p95_m": 87.9,
  "share_customer_demand_below_22m": 0.0072,
  "share_customer_demand_below_0m": 0.0001,
  "share_customer_demand_above_80m": 0.193,
  "share_pipe_length_v_above_2.0": 0.0,
  "share_pipe_length_v_above_2.5": 0.0,
  "share_trunk_length_headloss_above_5m_per_km": 0.0,
  "reservoir_net_supply_Lps": 264.2,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 97,
  "prv_active": 40,
  "pumps_open": 22
 },
 "avg_day_peak_hour": {
  "customer_p05_m": -154.0,
  "customer_p50_m": 53.7,
  "customer_p95_m": 78.1,
  "share_customer_demand_below_22m": 0.143,
  "share_customer_demand_below_0m": 0.1067,
  "share_customer_demand_above_80m": 0.0347,
  "share_pipe_length_v_above_2.0": 0.003,
  "share_pipe_length_v_above_2.5": 0.0013,
  "share_trunk_length_headloss_above_5m_per_km": 0.0052,
  "reservoir_net_supply_Lps": 1476.7,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 95,
  "prv_active": 30,
  "pumps_open": 22
 },
 "peak_day_peak_hour": {
  "customer_p05_m": -635.7,
  "customer_p50_m": 41.7,
  "customer_p95_m": 69.9,
  "share_customer_demand_below_22m": 0.3199,
  "share_customer_demand_below_0m": 0.2964,
  "share_customer_demand_above_80m": 0.007,
  "share_pipe_length_v_above_2.0": 0.0093,
  "share_pipe_length_v_above_2.5": 0.0052,
  "share_trunk_length_headloss_above_5m_per_km": 0.0194,
  "reservoir_net_supply_Lps": 2768.9,
  "reservoir_gross_inflow_Lps": 0.0,
  "prv_closed": 84,
  "prv_active": 25,
  "pumps_open": 22
 },
 "fire_flow": {
  "samples": 20,
  "passing_12m": 16,
  "residuals_m": [
   -87.2,
   -59.9,
   0.9,
   9.4,
   16.5,
   23.1,
   24.8,
   28.8,
   33.0,
   38.9,
   41.4,
   43.6,
   52.4,
   53.2,
   55.4,
   56.7,
   57.1,
   65.5,
   65.9,
   66.3
  ]
 },
 "epanet_24h": {
  "ok": true,
  "timesteps": 25,
  "median_customer_p_by_hour": [
   66.4,
   66.4,
   67.0,
   67.2,
   66.5,
   63.7,
   60.4,
   54.7,
   53.7,
   54.6,
   58.0,
   59.4,
   61.6,
   62.7,
   62.0,
   61.9,
   59.1,
   55.8,
   59.0,
   58.1,
   61.4,
   63.5,
   65.0,
   66.1,
   66.4
  ],
  "share_customer_demand_below_22m_peak": 0.143,
  "warnings": {
   "WARNING: Negative pressures": 25,
   "WARNING: Pump X closed because cannot deliver head": 11
  }
 }
}
```
