-- Long-form BI marts. Every measure has a documented grain.
CREATE VIEW mart_daily AS
SELECT date('2025-01-01','+' || day || ' days') AS date,
       day, policy, family, site_id,
       SUM(demand_units) demand_units, SUM(immediate_units) immediate_units,
       SUM(expired_units) expired_units, SUM(delayed_units) delayed_units,
       SUM(closing_backlog) closing_backlog, SUM(closing_onhand) closing_onhand,
       SUM(aging_units_14d) aging_units_14d, SUM(order_units) order_units,
       SUM(expiry_cost_brl) expiry_cost_brl, SUM(holding_cost_brl) holding_cost_brl,
       SUM(delay_cost_proxy_brl+setup_cost_brl+expiry_cost_brl+holding_cost_brl) cost_proxy_brl,
       CASE WHEN SUM(demand_units)>0 THEN 1.0*SUM(immediate_units)/SUM(demand_units) ELSE NULL END AS fill_rate
FROM inventory_daily GROUP BY day,policy,family,site_id;

CREATE VIEW mart_policy AS
SELECT policy, SUM(demand_units) demand_units, SUM(immediate_units) immediate_units,
  1.0*SUM(immediate_units)/NULLIF(SUM(demand_units),0) AS fill_rate,
  SUM(expired_units) expired_units, SUM(expiry_cost_brl) expiry_cost_brl,
  SUM(holding_cost_brl) holding_cost_brl, SUM(delay_cost_proxy_brl) delay_cost_proxy_brl,
  SUM(setup_cost_brl) setup_cost_brl,
  SUM(expiry_cost_brl+holding_cost_brl+delay_cost_proxy_brl+setup_cost_brl) AS cost_proxy_brl
FROM inventory_daily GROUP BY policy;

CREATE VIEW mart_risk_snapshot AS
WITH last_day AS (SELECT MAX(day) AS day FROM inventory_daily)
SELECT d.policy,d.sku,d.site_id,d.family, d.closing_onhand, d.closing_backlog,
       d.aging_units_14d, d.outstanding_order_units, d.coverage_risk,
       d.rolling_daily_demand, ROUND(d.closing_onhand / MAX(0.1,d.rolling_daily_demand),3) AS stock_days,
       ROUND(d.aging_units_14d * d.unit_cost_brl,2) aging_value_brl
FROM inventory_daily d JOIN last_day l ON d.day=l.day
ORDER BY coverage_risk DESC, aging_value_brl DESC;

-- Reconciliation assertion: the expected result is an empty set.
CREATE VIEW audit_mass_balance AS
SELECT * FROM inventory_daily
WHERE opening_onhand + receipts - expired_units - issued_units != closing_onhand
OR opening_backlog + demand_units - issued_units != closing_backlog
OR closing_onhand < 0 OR closing_backlog < 0;
