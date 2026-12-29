from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
from .config import Config

TABLES = ('products','sites','opening_lots','demand','lead_times')
SQL_DIR = Path(__file__).resolve().parent / 'sql'
CONTRACTS={
    'products':('sku','family','shelf_days','base_lead','standard_cost_brl','supplier_id','base_daily_demand'),
    'sites':('site_id','site_name','scale'),
    'opening_lots':('lot_id','sku','site_id','qty','expiry_day'),
    'demand':('record_id','sku','site_id','day','date','qty'),
    'lead_times':('sku','site_id','day','lead_days'),
}
NUMERIC={
    'products':{'shelf_days':(1,True),'base_lead':(1,True),'standard_cost_brl':(0,False),'base_daily_demand':(0,False)},
    'sites':{'scale':(0,False)},
    'opening_lots':{'qty':(0,True),'expiry_day':(0,True)},
    'lead_times':{'day':(0,True),'lead_days':(1,True)},
}


def load_source_csv(path):
    """Read staged CSVs as text to preserve identifiers, exact raw tokens and order."""
    base=Path(path)
    return {name:pd.read_csv(base/f'{name}.csv',dtype=str,keep_default_na=False)
            for name in TABLES}


def _prepare(name, frame, config):
    required=CONTRACTS[name]
    if set(frame.columns)!=set(required) or frame.columns.duplicated().any():
        raise ValueError(f'Data quality failed: invalid schema for {name}')
    f=frame.loc[:,list(required)].copy()
    if name=='demand':
        # Keep the source-row location and original tokens for forensic review.
        # Invalid conversions are stored as NULL and explicitly quarantined by SQL,
        # not imputed into a valid zero quantity.
        for col in ('day','qty'):
            f[f'raw_{col}']=f[col].map(lambda x: None if pd.isna(x) else str(x))
            values=pd.to_numeric(f[col],errors='coerce')
            f[col]=values.where(np.isfinite(values),np.nan)
        f['source_row']=range(1,len(f)+1)
        return f
    for col in (c for c in required if c not in NUMERIC[name]):
        if f[col].isna().any() or f[col].astype(str).str.strip().eq('').any():
            raise ValueError(f'Data quality failed: missing {name}.{col}')
    for col,(minimum,integer) in NUMERIC[name].items():
        values=pd.to_numeric(f[col],errors='coerce')
        valid=values.notna() & np.isfinite(values) & (values>=minimum)
        if integer:
            # SQLite INTEGER and the simulator require exact whole units.
            valid &= (values%1==0) & (values < 2**63)
        if not valid.all():
            raise ValueError(f'Data quality failed: invalid {name}.{col}')
        f[col]=values.astype('int64' if integer else 'float64')
    if name in ('products','sites'):
        key='sku' if name=='products' else 'site_id'
        size=config.skus if name=='products' else config.sites
        if len(f)!=size or f[key].duplicated().any():
            raise ValueError(f'Data quality failed: {name} master grain')
    if name=='opening_lots' and f.lot_id.duplicated().any():
        raise ValueError('Data quality failed: duplicate opening_lots.lot_id')
    if name=='lead_times' and (f.day.ge(config.days).any() or f.duplicated(['sku','site_id','day']).any()):
        raise ValueError('Data quality failed: lead_times grain/day bounds')
    return f


def ingest(frames: dict, conn: sqlite3.Connection, config: Config):
    # Ingestion builds a fresh warehouse; never overwrite one and then fail
    # halfway through recreation of derived marts.
    existing=conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' LIMIT 1").fetchone()
    if existing:
        raise ValueError('Data quality failed: ingest requires a fresh empty SQLite warehouse')
    # Validate every master/reference input before writing any table.
    prepared={name:_prepare(name,frames[name],config) for name in TABLES}
    for name,f in prepared.items():
        f.to_sql('raw_demand' if name=='demand' else name,conn,index=False,if_exists='replace')
    # Bounds are part of the SQL contract and reject bad source rows before dedup.
    conn.executescript((SQL_DIR/'curate.sql').read_text().replace('__DAYS__',str(config.days)))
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
        'opening_lot_integrity': conn.execute('SELECT COUNT(*) FROM opening_lots l LEFT JOIN products p ON l.sku=p.sku LEFT JOIN sites s ON l.site_id=s.site_id WHERE p.sku IS NULL OR s.site_id IS NULL OR l.qty < 0 OR l.expiry_day < 0').fetchone()[0]==0 and conn.execute('SELECT COUNT(*)-COUNT(DISTINCT lot_id) FROM opening_lots').fetchone()[0]==0 and conn.execute('SELECT COUNT(*) FROM (SELECT DISTINCT sku,site_id FROM opening_lots)').fetchone()[0]==config.skus*config.sites,
        'valid_product_master': conn.execute('SELECT COUNT(*) FROM products WHERE shelf_days < 1 OR base_lead < 1 OR standard_cost_brl < 0').fetchone()[0]==0,
    }
    pd.DataFrame([{'check':k,'passed':v} for k,v in checks.items()]).to_sql('dq_checks', conn,index=False,if_exists='replace')
    if not all(checks.values()):
        raise ValueError(f'Data quality failed: {checks}')
    summary={'raw_rows':raw,'accepted_rows':accepted,'rejected_rows':rejected,'checks':checks,
             'rejection_reasons':dict(conn.execute('SELECT reason,COUNT(*) FROM rejected_demand GROUP BY reason').fetchall())}
    return summary


def load_inputs(conn):
    return {name:pd.read_sql_query(f'SELECT * FROM {name}',conn) for name in TABLES}
