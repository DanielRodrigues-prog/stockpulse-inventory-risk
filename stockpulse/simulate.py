from collections import defaultdict
from math import ceil,sqrt
import numpy as np
import pandas as pd
from .config import Config

POLICIES=('fixed_rop','adaptive_fefo')


def consume(lots, qty):
    """FEFO allocation: mutate sorted [expiry, qty] lots, return units issued."""
    remaining=qty
    lots.sort()
    for lot in lots:
        take=min(lot[1],remaining)
        lot[1]-=take
        remaining-=take
        if remaining==0: break
    lots[:]=[lot for lot in lots if lot[1]>0]
    return qty-remaining


def forecast_position(lots, mean, day, backlog=0):
    """Discount predicted expiry surplus using causal average demand and FEFO.
    A live lot which expires in 5 days can only satisfy at most 5 days of demand.
    """
    used=0.0
    stranded=0
    for expiry, qty in sorted(lots):
        capacity=max(0, (expiry-day-1)*mean + backlog - used)
        likely_use=min(qty, int(capacity))
        used+=likely_use
        stranded+=qty-likely_use
    return stranded


def choose_order(policy, lots, due, backlog, day, means, fixed_mean, fixed_std, lead_base, shelf_days, review_days):
    horizon=lead_base+2+review_days  # assumed lead plus review cycle, not realized future lead
    if policy=='fixed_rop':
        mean,sd=fixed_mean,fixed_std
        discount=0
        z=1.28
    else:
        hist=means[max(0,day-27):day+1]
        mean,sd=float(hist.mean()),float(hist.std(ddof=1))
        discount=forecast_position(lots,mean,day,backlog)
        z=1.28
    target=ceil(horizon*mean+z*sd*sqrt(horizon))
    position=sum(q for _,q in lots)+sum(q for v in due.values() for _,q in v)-backlog-discount
    quantity=max(0,target-position)
    if policy=='adaptive_fefo':
        # Limit new receipt to plausible consumption over lifetime; backlog is due immediately.
        quantity=min(quantity,ceil(shelf_days*mean+z*sd*sqrt(shelf_days)+backlog))
    return int(quantity), int(target), int(discount)


def run_simulation(inputs: dict, config: Config, seed: int):
    demand_groups=inputs['demand'].sort_values('day').groupby(['sku','site_id'],sort=True)
    lead_map={key: frame.sort_values('day')['lead_days'].to_numpy(dtype=int) for key,frame in inputs['lead_times'].groupby(['sku','site_id'],sort=True)}
    master=inputs['products'].set_index('sku').to_dict('index')
    opening_map={key:[[int(row.expiry_day),int(row.qty)] for row in frame.itertuples(index=False) if row.qty>0]
                 for key,frame in inputs['opening_lots'].groupby(['sku','site_id'])}
    result=[]
    for (sku,site),group in demand_groups:
        demand=group['qty'].to_numpy(dtype=int)
        leads=lead_map[(sku,site)]
        p=master[sku]
        pc=float(p['standard_cost_brl']); lead=int(p['base_lead']); life=int(p['shelf_days'])
        calibration=demand[:config.training_days]
        fixed_mean,fixed_std=float(calibration.mean()),float(calibration.std(ddof=1))
        for policy in POLICIES:
            lots=[item.copy() for item in opening_map[(sku,site)]]
            due=defaultdict(list); backlog=0
            for day in range(config.training_days,config.days):
                opening=sum(q for _,q in lots); prior_backlog=backlog
                expiry=sum(q for e,q in lots if e<=day)
                lots=[lot for lot in lots if lot[0]>day]
                receipt=due.pop(day,[])
                receipts=sum(q for _,q in receipt)
                lots.extend(receipt)
                shipped_backlog=consume(lots,prior_backlog)
                shipped_current=consume(lots,int(demand[day]))
                issued=shipped_backlog+shipped_current
                delayed=int(demand[day])-shipped_current
                backlog=prior_backlog-shipped_backlog+delayed
                closing=sum(q for _,q in lots)
                assert opening+receipts-expiry-issued==closing
                assert backlog==prior_backlog+int(demand[day])-issued
                assert closing>=0 and backlog>=0
                order=target=discount=0
                if (day-config.training_days)%config.review_days==0:
                    order,target,discount=choose_order(policy,lots,due,backlog,day,demand,fixed_mean,fixed_std,lead,life,config.review_days)
                    if order:
                        arrival=day+int(leads[day])
                        due[arrival].append([arrival+life,order])
                aged=sum(q for e,q in lots if e<=day+14)
                history=demand[max(0,day-27):day+1]
                rolling=float(history.mean())
                # Forward risk indicator available at decision time; actual future demand is never consulted.
                outstanding=sum(q for v in due.values() for _,q in v)
                due_before_lead=sum(q for arrival,v in due.items() if arrival<=day+lead+2 for _,q in v)
                consumed_before_expiry=forecast_position(lots,rolling,day,backlog)
                supply_available=closing-consumed_before_expiry + due_before_lead - backlog
                risk= max(0.0, (rolling*(lead+2)-supply_available) / max(1,rolling*(lead+2)))
                result.append((seed,policy,sku,site,p['family'],day,opening,prior_backlog,receipts,expiry,issued,int(demand[day]),shipped_current,delayed,backlog,closing,order,target,discount,aged,outstanding,round(rolling,3),round(risk,4),pc,
                               round(expiry*pc,2),round(closing*pc*config.holding_rate/365,2),round(delayed*config.stockout_penalty,2),config.setup_cost if order>0 else 0.0))
    return pd.DataFrame.from_records(result,columns=['seed','policy','sku','site_id','family','day','opening_onhand','opening_backlog','receipts','expired_units','issued_units','demand_units','immediate_units','delayed_units','closing_backlog','closing_onhand','order_units','order_target','expiry_discount','aging_units_14d','outstanding_order_units','rolling_daily_demand','coverage_risk','unit_cost_brl','expiry_cost_brl','holding_cost_brl','delay_cost_proxy_brl','setup_cost_brl'])


def summarize(frame):
    grouped=frame.groupby(['seed','policy'],sort=True)
    agg=grouped.agg(demand_units=('demand_units','sum'), immediate_units=('immediate_units','sum'), expired_units=('expired_units','sum'), delayed_units=('delayed_units','sum'),
       avg_onhand=('closing_onhand','mean'), expiry_cost_brl=('expiry_cost_brl','sum'), holding_cost_brl=('holding_cost_brl','sum'),
       delay_cost_proxy_brl=('delay_cost_proxy_brl','sum'), setup_cost_brl=('setup_cost_brl','sum')).reset_index()
    agg['fill_rate']=agg.immediate_units/agg.demand_units
    agg['cost_proxy_brl']=agg.expiry_cost_brl+agg.holding_cost_brl+agg.delay_cost_proxy_brl+agg.setup_cost_brl
    return agg


def paired_ci(metrics, seed=12345, iterations=10000):
    """Scenario-level paired bootstrap; no pseudo-replication of daily SKU rows."""
    wide=metrics.pivot(index='seed',columns='policy',values=['fill_rate','cost_proxy_brl','expiry_cost_brl','holding_cost_brl','avg_onhand'])
    rng=np.random.default_rng(seed)
    results={}
    for metric in ('fill_rate','cost_proxy_brl','expiry_cost_brl','holding_cost_brl','avg_onhand'):
        paired=(wide[metric]['adaptive_fefo']-wide[metric]['fixed_rop']).to_numpy()
        boot=rng.choice(paired,size=(iterations,len(paired)),replace=True).mean(axis=1)
        results[metric]={'mean_delta':float(paired.mean()),'ci_low':float(np.quantile(boot,.025)), 'ci_high':float(np.quantile(boot,.975)), 'pairs':len(paired)}
    return results
