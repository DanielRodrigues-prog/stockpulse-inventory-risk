import json
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from stockpulse.config import Config
from stockpulse.generate import generate
from stockpulse.pipeline import ingest,load_inputs
from stockpulse.simulate import consume,forecast_position,run_simulation,summarize,paired_ci,choose_order
from stockpulse.__main__ import run
from stockpulse.risk import ranking_metrics,validate_risk

class TestStockPulse(unittest.TestCase):
    def setUp(self):
        self.cfg=Config(seed=18,skus=2,sites=2,days=56,training_days=28,replications=2)

    def make_curated(self):
        with sqlite3.connect(':memory:') as conn:
            result=ingest(generate(self.cfg,self.cfg.seed),conn,self.cfg)
            return load_inputs(conn), result

    def test_input_generator_reproducible(self):
        a,b=generate(self.cfg,18), generate(self.cfg,18)
        for key in a: assert_frame_equal(a[key],b[key])
        self.assertFalse(a['demand'].equals(generate(self.cfg,19)['demand']))

    def test_quarantine_and_clean_grain(self):
        with sqlite3.connect(':memory:') as conn:
            frame=generate(self.cfg,18)
            audit=ingest(frame,conn,self.cfg)
            self.assertEqual(audit['raw_rows'], self.cfg.skus*self.cfg.sites*self.cfg.days+3)
            self.assertEqual(audit['rejected_rows'],3)
            self.assertEqual(audit['rejection_reasons'],{'duplicate_key':1,'invalid_quantity':1,'unknown_sku':1})
            self.assertTrue(all(audit['checks'].values()))
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM demand WHERE qty<0').fetchone()[0],0)

    def test_missing_demand_fails(self):
        with sqlite3.connect(':memory:') as conn:
            raw=generate(self.cfg,18)
            # Remove one otherwise valid record, not a duplicate.
            raw['demand']=raw['demand'].drop(index=8)
            with self.assertRaisesRegex(ValueError,'grain_completeness'):
                ingest(raw,conn,self.cfg)

    def test_fefo_consumes_earliest_first(self):
        lots=[[90,10],[30,9],[50,3]]
        self.assertEqual(consume(lots,11),11)
        self.assertEqual(lots,[[50,1],[90,10]])
        self.assertEqual(consume(lots,30),11)
        self.assertEqual(lots,[])

    def test_lot_risk_estimate(self):
        self.assertEqual(forecast_position([[12,20],[20,6]],2,10),18)
        self.assertEqual(forecast_position([[12,20],[20,6]],2,10,backlog=20),0)

    def test_inventory_and_backlog_conservation(self):
        inputs,_=self.make_curated()
        frame=run_simulation(inputs,self.cfg,18)
        expected=2*self.cfg.skus*self.cfg.sites*(self.cfg.days-self.cfg.training_days)
        self.assertEqual(len(frame),expected)
        self.assertTrue((frame.opening_onhand+frame.receipts-frame.expired_units-frame.issued_units == frame.closing_onhand).all())
        self.assertTrue((frame.opening_backlog+frame.demand_units-frame.issued_units == frame.closing_backlog).all())
        self.assertTrue((frame.immediate_units<=frame.demand_units).all())
        self.assertTrue((frame.closing_onhand>=0).all())
        a=frame[frame.policy=='adaptive_fefo'].demand_units.sum()
        b=frame[frame.policy=='fixed_rop'].demand_units.sum()
        self.assertEqual(a,b)

    def test_temporal_no_lookahead(self):
        inputs,_=self.make_curated()
        cutoff=self.cfg.training_days+12
        scenario=run_simulation(inputs,self.cfg,18)
        changed={key:value.copy() for key,value in inputs.items()}
        changed['demand'].loc[changed['demand'].day>cutoff,'qty']+=1000
        changed['lead_times'].loc[changed['lead_times'].day>cutoff,'lead_days']+=30
        alternative=run_simulation(changed,self.cfg,18)
        assert_frame_equal(scenario[scenario.day<=cutoff],alternative[alternative.day<=cutoff])

    def test_pairing_uses_scenarios_not_rows(self):
        inputs,_=self.make_curated()
        a=summarize(run_simulation(inputs,self.cfg,18))
        b=a.copy(); b['seed']=19
        ci=paired_ci(pd.concat([a,b],ignore_index=True),iterations=100)
        for v in ci.values():
            self.assertEqual(v['pairs'],2)
            self.assertAlmostEqual(v['ci_low'],v['mean_delta'])
            self.assertAlmostEqual(v['ci_high'],v['mean_delta'])

    def test_ranking_metrics_ties(self):
        perfect=ranking_metrics([0,1,0,1],[0,1,0,1])
        self.assertEqual(perfect["average_precision"],1)
        self.assertEqual(perfect["roc_auc"],1)
        tied=ranking_metrics([0,1,0,1],[0,0,0,0])
        self.assertEqual(tied["average_precision"],.5)
        self.assertEqual(tied["roc_auc"],.5)
        self.assertEqual(tied["top_decile_precision"],.5)

    def test_future_label_drops_incomplete_horizon(self):
        inputs,_=self.make_curated()
        test=validate_risk(run_simulation(inputs,self.cfg,18))
        self.assertEqual(len(test),6)
        expected=self.cfg.skus*self.cfg.sites*(self.cfg.days-self.cfg.training_days-7)
        self.assertTrue((test.observations==expected).all())

    def test_cli_pipeline_generates_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)
            summary=run(self.cfg,dest)
            self.assertEqual(summary['mass_balance_violations'],0)
            for fn in ('dashboard.html','dashboard_preview.png','warehouse.sqlite','summary.json','scenario_metrics.csv','risk_validation.csv','bi_exports/mart_policy.csv'):
                self.assertGreater((dest/fn).stat().st_size,0)
            self.assertIn('SYNTHETIC DATA', (dest/'dashboard.html').read_text())
            with sqlite3.connect(dest/'warehouse.sqlite') as conn:
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM audit_mass_balance').fetchone()[0],0)
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM mart_policy').fetchone()[0],2)

if __name__=='__main__': unittest.main()
