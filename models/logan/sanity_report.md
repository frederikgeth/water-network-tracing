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
 }
}
```
