# Data dictionary and grain contracts

All input values are generated and not derived from a real company. BRL fields use synthetic model costs; all times use integer day indices anchored at 2025-01-01. Calendar dates are labels, not statements about historical outcomes.

## Source / curated tables

| Table | Grain / key | Purpose |
|---|---|---|
| `products` | one per `sku` | family, supplier identifier, shelf life, assumed lead time, unit cost, base demand intensity |
| `sites` | one per `site_id` | anonymous site label and demand scale |
| `opening_lots` | one per `lot_id` | SKU/site, quantity, expiry day at the start of evaluation |
| `raw_demand` | one per `source_row` | incoming demand event; contains deliberately invalid records |
| `rejected_demand` | one per rejected `source_row` | original fields and explicit rejection reason |
| `demand` | SKU/site/day | curated quantity, record ID and synthetic date |
| `lead_times` | SKU/site/day | potential lead time if an order is placed on that date |

Opening inventory is a shared initial condition at holdout start. It is not synthesized by running either policy over the calibration interval. An item may have multiple lots expiring on different dates.

## Data quality

The SQL implementation rejects unknown SKU/site, invalid quantity/day/date, and duplicates at curated grain. The first valid source row wins duplicate ranking. Source row IDs are assigned during ingestion; they make the curated selection reproducible. The ingestion run then asserts:

1. Raw = accepted + rejected.
2. Unique curated demand grain plus expected row count.
3. Unique lead-time grain plus expected row count.
4. Demand day bounds.
5. Lead day and duration bounds.
6. Lead SKU/site referential integrity.
7. Opening lot uniqueness, quantity and reference integrity.
8. Valid product shelf-life, lead and cost fields.

The lab deliberately quarantines 3 defects in a default run. Missing demand events fail the pipeline instead of being silently imputed.

## Fact table: `inventory_daily`

Primary scenario only. Unique grain = policy × SKU × site × evaluation day.

| Column(s) | Meaning |
|---|---|
| `seed, policy, sku, site_id, family, day` | scenario and dimensional keys |
| `opening_onhand` | stock before morning expiry and receipts |
| `opening_backlog` | outstanding past demand before today's allocation |
| `receipts` | lots whose simulated arrival day equals the current day |
| `expired_units` | stock expiring at/before the day's start, removed before allocation |
| `issued_units` | total units issued to past backlog and today's demand |
| `demand_units` | newly requested units on that day |
| `immediate_units` | new demand filled on the same day, after earlier backlog |
| `delayed_units` | new demand not fulfilled on that day |
| `closing_backlog` | opening backlog + new demand − all issues |
| `closing_onhand` | opening stock + receipts − expiry − issues |
| `order_units` | units ordered after today's allocation |
| `order_target` | target inventory position on a review day; 0 otherwise |
| `expiry_discount` | expected stranded inventory deducted by challenger on review days |
| `aging_units_14d` | closing lot inventory expiring within the next 14 days |
| `outstanding_order_units` | all units in pipeline at close |
| `rolling_daily_demand` | causal mean of past 28 demand observations including current day |
| `coverage_risk` | non-negative projected supply coverage gap relative to expected lead-time demand; may exceed 1 |
| `unit_cost_brl` | synthetic fixed price per unit in product master |
| `expiry_cost_brl` | expired units × unit cost |
| `holding_cost_brl` | closing stock value × illustrative 18% annual carrying rate / 365 |
| `delay_cost_proxy_brl` | newly delayed units × illustrative BRL 3 |
| `setup_cost_brl` | BRL 30 if an order occurs, zero otherwise |

## Business marts / exports

| Dataset | Grain | Use |
|---|---|---|
| `mart_daily` | day × policy × family × site | additive demand, receipts/waste/service and cost series |
| `mart_policy` | policy | aggregate primary policy comparison; fill rate = all immediate/all demand |
| `mart_risk_snapshot` | policy × SKU × site on last holdout day | operational review queue containing stock days, estimated coverage gap and aging value |
| `audit_mass_balance` | any erroneous fact row | expected to be empty; checks physical inventory and backlog conservation |
| `scenario_metrics` | seed × policy | replicated scenario-level inference |
| `risk_validation` | seed × policy × score | risk discrimination, precision, recall, prevalence and sample counts |
| `dq_checks` | quality check | explicit pass/fail status |

**Additivity:** inventory and backlog are point-in-time snapshots; sum them across SKU/site on the same date, not over dates. Demand, issues, expiry and costs are additive over time. Fill rate is always a ratio of sums, never a simple mean of individual ratios.
