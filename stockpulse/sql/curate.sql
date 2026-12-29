-- Stable deduplication and explicit rejected-record reason lineage.
CREATE TABLE rejected_demand AS
WITH classified AS (
  SELECT d.*, CASE
    WHEN p.sku IS NULL THEN 'unknown_sku'
    WHEN s.site_id IS NULL THEN 'unknown_site'
    WHEN d.qty < 0 OR d.qty IS NULL OR CAST(d.qty AS INTEGER) != d.qty THEN 'invalid_quantity'
    WHEN d.day < 0 OR d.day IS NULL OR CAST(d.day AS INTEGER) != d.day THEN 'invalid_day'
    WHEN d.date != date('2025-01-01', '+' || d.day || ' days') THEN 'invalid_date'
    ELSE NULL END AS reason
  FROM raw_demand d LEFT JOIN products p ON p.sku=d.sku
  LEFT JOIN sites s ON s.site_id=d.site_id
), ranked AS (
 SELECT *, ROW_NUMBER() OVER (PARTITION BY sku,site_id,day ORDER BY source_row) AS rn
 FROM classified WHERE reason IS NULL
)
SELECT record_id,sku,site_id,day,date,qty,reason,source_row FROM classified WHERE reason IS NOT NULL
UNION ALL SELECT record_id,sku,site_id,day,date,qty,'duplicate_key',source_row FROM ranked WHERE rn>1;
CREATE TABLE demand AS SELECT d.record_id,d.sku,d.site_id,d.day,d.date,d.qty
FROM raw_demand d WHERE NOT EXISTS (SELECT 1 FROM rejected_demand r WHERE r.source_row=d.source_row);
CREATE UNIQUE INDEX demand_grain ON demand(sku,site_id,day);
CREATE UNIQUE INDEX lead_grain ON lead_times(sku,site_id,day);
