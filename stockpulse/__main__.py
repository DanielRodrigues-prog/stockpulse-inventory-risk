import argparse
import json
import sqlite3
from dataclasses import asdict
from pathlib import Path
import pandas as pd
from .config import Config
from .generate import generate
from .pipeline import ingest,load_inputs,load_source_csv,SQL_DIR
from .simulate import run_simulation,summarize,paired_ci
from .report import build_report,chart_image
from .risk import validate_risk


def run(config:Config,out:Path,*,progress=None):
    def notify(stage, completed=0):
        if progress is not None:
            progress(stage, completed, config.replications)
    if out.exists() and any(out.iterdir()):
        raise ValueError("Choose a new empty output directory; no existing data is overwritten.")
    out.mkdir(parents=True,exist_ok=True)
    db=out/'warehouse.sqlite'
    conn=sqlite3.connect(db)
    metrics=[]
    risk_metrics=[]
    try:
        notify('Generating and validating synthetic inputs')
        generate(config,config.seed,out/'raw')
        quality=ingest(load_source_csv(out/'raw'),conn,config)
        notify('Simulating the primary policy pair')
        primary=run_simulation(load_inputs(conn),config,config.seed)
        primary.to_sql('inventory_daily',conn,index=False,if_exists='replace',chunksize=3000)
        conn.execute('CREATE UNIQUE INDEX inventory_grain ON inventory_daily(policy,sku,site_id,day)')
        conn.executescript((SQL_DIR/'marts.sql').read_text())
        violations=conn.execute('SELECT COUNT(*) FROM audit_mass_balance').fetchone()[0]
        if violations: raise RuntimeError(f'Mass balance violations: {violations}')
        if primary.demand_units.sum()==0:
            raise ValueError('No observed demand in holdout; choose a longer or larger synthetic scenario.')
        metrics.append(summarize(primary))
        risk_metrics.append(validate_risk(primary))
        print(f'Primary scenario: {quality["accepted_rows"]:,} clean demand events, {len(primary):,} daily policy records',flush=True)
        notify('Primary scenario complete',1)
        for i in range(1,config.replications):
            notify(f'Simulating paired scenario {i+1}/{config.replications}',i)
            seed=config.seed+i
            with sqlite3.connect(':memory:') as scenario:
                ingest(generate(config,seed),scenario,config)
                simulation=run_simulation(load_inputs(scenario),config,seed)
                if simulation.demand_units.sum()==0:
                    raise ValueError(f'No observed demand in scenario seed {seed}; choose a longer or larger scenario.')
                metrics.append(summarize(simulation))
                risk_metrics.append(validate_risk(simulation))
            print(f'Completed paired scenario {i+1}/{config.replications}',flush=True)
            notify(f'Paired scenario {i+1}/{config.replications} complete',i+1)
        notify('Writing checked decision evidence',config.replications)
        merged=pd.concat(metrics,ignore_index=True)
        merged.to_sql('scenario_metrics',conn,index=False,if_exists='replace')
        merged.to_csv(out/'scenario_metrics.csv',index=False)
        ranked=pd.concat(risk_metrics,ignore_index=True)
        ranked.to_sql('risk_validation',conn,index=False,if_exists='replace')
        ranked.to_csv(out/'risk_validation.csv',index=False)
        export_dir=out/'bi_exports';export_dir.mkdir(exist_ok=True)
        for name in ('mart_daily','mart_policy','mart_risk_snapshot','dq_checks','rejected_demand'):
            pd.read_sql_query(f'SELECT * FROM {name}',conn).to_csv(export_dir/f'{name}.csv',index=False)
        summary={'config':asdict(config),'data_quality':quality,'mass_balance_violations':violations,
                 'primary_policy_metrics':metrics[0].to_dict('records'),'paired_differences':paired_ci(merged),'risk_validation_primary':risk_metrics[0].astype(object).where(pd.notna(risk_metrics[0]),None).to_dict('records'),'scenario_means':merged.drop(columns='seed').groupby('policy').mean(numeric_only=True).to_dict('index')}
        (out/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False),encoding='utf-8')
        build_report(conn,summary,out/'dashboard.html')
        chart_image(conn,summary,out/'dashboard_preview.png')
        conn.commit()
        print(pd.DataFrame(summary['primary_policy_metrics'])[['policy','fill_rate','expired_units','cost_proxy_brl']].to_string(index=False))
        print(f'Artifacts saved: {out.resolve()}')
        return summary
    finally: conn.close()


def main():
    p=argparse.ArgumentParser(description='StockPulse synthetic industrial inventory lab')
    p.add_argument('--out',type=Path,default=Path('outputs'))
    p.add_argument('--seed',type=int,default=2027);p.add_argument('--skus',type=int,default=60)
    p.add_argument('--sites',type=int,default=3);p.add_argument('--days',type=int,default=365)
    p.add_argument('--training-days',type=int,default=84);p.add_argument('--replications',type=int,default=8)
    a=p.parse_args()
    run(Config(seed=a.seed,skus=a.skus,sites=a.sites,days=a.days,training_days=a.training_days,replications=a.replications),a.out)

if __name__=='__main__': main()
