"""Deterministic synthetic inputs. There is no real supplier or employer data."""
from pathlib import Path
import numpy as np
import pandas as pd
from .config import Config

FAMILIES = [
    # family, shelf life in days, mean daily demand, lead time, average unit price
    ('Sealants', 45, 3.0, 9, 190),
    ('Elastomers', 90, 4.0, 15, 135),
    ('Lubricants', 70, 2.2, 12, 310),
    ('Adhesives', 35, 3.5, 10, 215),
    ('Standard hardware', 365, 6.2, 17, 25),
    ('Electrical consumables', 180, 4.2, 13, 80),
]


def generate(config: Config, seed: int, dest: Path | None = None):
    rng = np.random.default_rng(seed)
    products, locations, plans, demands, lots = [], [], [], [], []
    dates = pd.date_range('2025-01-01', periods=config.days, freq='D')
    for j in range(config.sites):
        locations.append({'site_id': f'WH-{j+1:02}', 'site_name': f'Distribution center {j+1}', 'scale': round(float(rng.uniform(.8, 1.3)), 3)})
    for i in range(config.skus):
        family, life, mean, lead, price = FAMILIES[i % len(FAMILIES)]
        products.append({'sku': f'PT-{i+1:03}', 'family': family, 'shelf_days': life,
                         'base_lead': lead, 'standard_cost_brl': round(price * float(rng.lognormal(0,.18)), 2),
                         'supplier_id': f'SUP-{i%12+1:02}', 'base_daily_demand': round(mean*float(rng.lognormal(0,.28)),3)})
    for i, p in enumerate(products):
        for site in locations:
            sid, sku = site['site_id'], p['sku']
            mean = p['base_daily_demand'] * site['scale']
            base = p['base_lead']
            initial_qty = int(round(mean * (base + 18)))
            # Common opening inventory for every policy, with two physically plausible age bands.
            lots.extend([{'lot_id':f'{sku}-{sid}-OPEN-A','sku':sku,'site_id':sid,'qty':int(initial_qty*.45), 'expiry_day': max(config.training_days+3, config.training_days+int(p['shelf_days']*.18))},
                         {'lot_id':f'{sku}-{sid}-OPEN-B','sku':sku,'site_id':sid,'qty':initial_qty-int(initial_qty*.45), 'expiry_day': config.training_days+int(p['shelf_days']*.65)}])
            for day, date in enumerate(dates):
                weekday = .45 if date.dayofweek >= 5 else 1.18
                seasonal = 1+.23*np.sin(2*np.pi*day/85+0.12*i)
                regime = 1.22 if day >= config.training_days+112 and (i%5==0) else (.68 if day >= config.training_days+84 and i%7==0 else 1)
                burst = 2.5 if rng.random()<.025 else 1
                lam = max(.05,mean*weekday*seasonal*regime*burst)
                qty = int(rng.poisson(lam))
                key=f'{sku}-{sid}-{day:04}'
                demands.append({'record_id':key, 'sku':sku,'site_id':sid,'day':day,'date':date.strftime('%Y-%m-%d'),'qty':qty})
                # Fixed potential lead realization by SKU/site/order-date. Shared by policies.
                delay = int(rng.choice([0,0,0,1,2,4,7],p=[.25,.17,.14,.16,.12,.10,.06]))
                plans.append({'sku':sku,'site_id':sid,'day':day,'lead_days':base+delay})
    frames={'products':pd.DataFrame(products),'sites':pd.DataFrame(locations), 'opening_lots':pd.DataFrame(lots),
            'demand':pd.DataFrame(demands),'lead_times':pd.DataFrame(plans)}
    # Deliberate, controlled ingestion defects; valid event is preserved for the duplicate key.
    valid=frames['demand']; anomaly=valid.iloc[[0]].copy(); anomaly['record_id']='BAD-NEGATIVE'; anomaly['qty']=-4
    dupe=valid.iloc[[1]].copy(); dupe['record_id']='BAD-DUPLICATE'
    unknown=valid.iloc[[2]].copy(); unknown['record_id']='BAD-UNKNOWN-SKU'; unknown['sku']='UNKNOWN'
    frames['demand']=pd.concat([valid,anomaly,dupe,unknown],ignore_index=True)
    if dest:
        if dest.exists() and any(dest.iterdir()):
            raise ValueError('Choose a new empty source directory; no existing CSV is overwritten.')
        dest.mkdir(parents=True,exist_ok=True)
        for name, frame in frames.items(): frame.to_csv(dest/f'{name}.csv', index=False,mode='x')
    return frames
