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
| Near-static pressure > 80 m (share of customer demand) | 21.8% | FAIL |
| Avg-day peak hour: demand below 22 m | 5.3% | FAIL |
| Avg-day peak hour: median customer pressure | 62.7 m | PASS |
| Avg-day peak hour: pipe length with v > 2.5 m/s | 0.02% | PASS |
| Avg-day peak hour: trunk length with > 5 m/km | 0.2% | PASS |
| Avg-day peak hour: reservoir gross inflow (circulation artefact) | 0.0 L/s vs net 2409.1 | PASS |
| Design peak day x peak hour: demand below 22 m | 7.6% | WARN |
| EPANET 2.2 runs 24 h extended period | 25 steps, warnings 247 | PASS |
| EPANET: hydraulically balanced at every step | 0 unbalanced steps | PASS |
| EPANET: peak-hour demand below 22 m | 5.3% | FAIL |
| EPANET vs WNTR: peak-hour demand below 22 m | 5.3% vs 5.3% | PASS |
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
  "prv_active": 18,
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
  "prv_active": 18,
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
  "prv_active": 20,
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
  "prv_active": 20,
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
   "WARNING: PRV X open but cannot deliver pressure": 25,
   "WARNING: Pump X closed because cannot deliver head": 122,
   "WARNING: Node X disconnected": 50,
   "WARNING: System disconnected because of Link X": 25
  }
 }
}
```
