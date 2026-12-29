from pathlib import Path
import sqlite3
import pandas as pd
from .config import Config

TABLES = ('products','sites','opening_lots','demand','lead_times')
SQL_DIR = Path(__file__).resolve().parent / 'sql'


def ingest(frames: dict, conn: sqlite3.Connection, config: Config):
    for name in TABLES:
        f=frames[name].copy()
        if name=='demand':
            f['source_row']=range(1,len(f)+1)
        f.to_sql('raw_demand' if name=='demand' else name,conn,index=False,if_exists='replace')
    conn.executescript((SQL_DIR/'curate.sql').read_text())
    expected=config.skus*config.sites*config.days
    raw=conn.execute('SELECT COUNT(*) FROM raw_demand').fetchone()[0]
    accepted=conn.execute('SELECT COUNT(*) FROM demand').fetchone()[0]
    rejected=conn.execute('SELECT COUNT(*) FROM rejected_demand').fetchone()[0]
    checks = {
        'row_reconciliation': raw == accepted+rejected,
        'grain_completeness': accepted==expected,
        'lead_grain_completeness': conn.execute('SELECT COUNT(*) FROM lead_times').fetchone()[0]==expected,
        'day_bounds': conn.execute('SELECT COUNT(*) FROM demand WHERE day < 0 OR day >= ?', (config.days,)).fetchone()[0]==0,
        'lead_bounds': conn.execute('SELECT COUNT(*) FROM lead_times WHERE lead_days < 1 OR day < 0 OR day >= ?', (config.days,)).fetchone()[0]==0,
        'lead_reference_integrity': conn.execute('SELECT COUNT(*) FROM lead_times l LEFT JOIN products p ON l.sku=p.sku LEFT JOIN sites s ON l.site_id=s.site_id WHERE p.sku IS NULL OR s.site_id IS NULL').fetchone()[0]==0,
        'opening_lot_integrity': conn.execute('SELECT COUNT(*) FROM opening_lots l LEFT JOIN products p ON l.sku=p.sku LEFT JOIN sites s ON l.site_id=s.site_id WHERE p.sku IS NULL OR s.site_id IS NULL OR l.qty < 0 OR l.expiry_day < 0').fetchone()[0]==0 and conn.execute('SELECT COUNT(*)-COUNT(DISTINCT lot_id) FROM opening_lots').fetchone()[0]==0,
        'valid_product_master': conn.execute('SELECT COUNT(*) FROM products WHERE shelf_days < 1 OR base_lead < 1 OR standard_cost_brl < 0').fetchone()[0]==0,
    }
    if not all(checks.values()):
        raise ValueError(f'Data quality failed: {checks}')
    summary={'raw_rows':raw,'accepted_rows':accepted,'rejected_rows':rejected,'checks':checks,
             'rejection_reasons':dict(conn.execute('SELECT reason,COUNT(*) FROM rejected_demand GROUP BY reason').fetchall())}
    pd.DataFrame([{'check':k,'passed':v} for k,v in checks.items()]).to_sql('dq_checks', conn,index=False,if_exists='replace')
    return summary


def load_inputs(conn):
    return {name:pd.read_sql_query(f'SELECT * FROM {name}',conn) for name in TABLES}
