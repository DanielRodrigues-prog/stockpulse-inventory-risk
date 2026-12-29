"""QA regressions for source integrity, output safety and unbiased risk labels."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import pandas as pd
from pandas.testing import assert_frame_equal
from stockpulse.config import Config
from stockpulse.generate import generate
from stockpulse.pipeline import ingest, load_inputs, load_source_csv
from stockpulse.risk import validate_risk
from stockpulse.simulate import run_simulation
from stockpulse.__main__ import run
from stockpulse.report import build_report

class TestStockPulseQA(unittest.TestCase):
    def setUp(self):
        self.c=Config(seed=21,skus=2,sites=2,days=56,training_days=28,replications=2)

    def test_existing_output_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            db=out/'warehouse.sqlite'
            db.write_bytes(b'previous warehouse')
            notes=out/'notes.txt'
            notes.write_text('existing notes')
            with self.assertRaisesRegex(ValueError,'empty output directory'):
                run(self.c,out)
            self.assertEqual(db.read_bytes(),b'previous warehouse')
            self.assertEqual(notes.read_text(),'existing notes')

    def test_existing_source_csv_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)
            csv=source/'products.csv'
            csv.write_text('previous catalog')
            with self.assertRaisesRegex(ValueError,'empty source directory'):
                generate(self.c,21,source)
            self.assertEqual(csv.read_text(),'previous catalog')

    def test_reingestion_does_not_touch_existing_warehouse(self):
        with sqlite3.connect(':memory:') as conn:
            ingest(generate(self.c,21),conn,self.c)
            before=load_inputs(conn)
            with self.assertRaisesRegex(ValueError,'fresh empty SQLite warehouse'):
                ingest(generate(self.c,22),conn,self.c)
            after=load_inputs(conn)
            for name in before: assert_frame_equal(before[name],after[name])

    def test_actual_csv_ingestion_matches_generated_business_inputs(self):
        with tempfile.TemporaryDirectory() as temp,sqlite3.connect(':memory:') as a,sqlite3.connect(':memory:') as b:
            raw=generate(self.c,21,Path(temp))
            qa=ingest(raw,a,self.c)
            qb=ingest(load_source_csv(Path(temp)),b,self.c)
            self.assertEqual(qa,qb)
            for name,frame in load_inputs(a).items():
                assert_frame_equal(frame,load_inputs(b)[name],check_dtype=False)

    def test_invalid_source_tokens_quarantined_without_losing_valid_grain(self):
        raw=generate(self.c,21)
        sample=raw['demand'].iloc[3].to_dict()
        defects=[dict(sample,record_id='missing-date',date=None),dict(sample,record_id='bad-day',day=self.c.days+1),
                 dict(sample,record_id='bad-qty',qty='not-a-number'),dict(sample,record_id='fractional-qty',qty=1.5),
                 dict(sample,record_id=None)]
        raw['demand']=pd.concat([raw['demand'],pd.DataFrame(defects)],ignore_index=True)
        with sqlite3.connect(':memory:') as conn:
            result=ingest(raw,conn,self.c)
            self.assertEqual(result['accepted_rows'],self.c.skus*self.c.sites*self.c.days)
            self.assertEqual(result['rejected_rows'],8)
            self.assertEqual(result['rejection_reasons']['invalid_date'],1)
            self.assertEqual(result['rejection_reasons']['invalid_day'],1)
            self.assertEqual(result['rejection_reasons']['invalid_quantity'],3)
            self.assertEqual(result['rejection_reasons']['invalid_record_id'],1)
            self.assertEqual(conn.execute("SELECT raw_qty FROM rejected_demand WHERE record_id='bad-qty'").fetchone()[0],'not-a-number')

    def test_master_and_reference_types_fail_before_loading(self):
        defects=[('lead_times','lead_days',1.5),('opening_lots','qty',None),
                 ('opening_lots','expiry_day',2.4),('products','shelf_days',0),
                 ('products','standard_cost_brl',float('inf'))]
        for table,col,value in defects:
            with self.subTest(table=table,col=col),sqlite3.connect(':memory:') as conn:
                f=generate(self.c,21)
                f[table][col]=f[table][col].astype(object)
                f[table].loc[0,col]=value
                with self.assertRaisesRegex(ValueError,f'invalid {table}.{col}'):
                    ingest(f,conn,self.c)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0],0)

    def test_missing_opening_pair_is_flagged_at_quality_gate(self):
        f=generate(self.c,21)
        l=f['opening_lots']
        sku,site=l.iloc[0][['sku','site_id']]
        f['opening_lots']=l[~((l.sku==sku)&(l.site_id==site))]
        with sqlite3.connect(':memory:') as conn:
            with self.assertRaisesRegex(ValueError,'opening_lot_integrity'):
                ingest(f,conn,self.c)
            self.assertEqual(conn.execute("SELECT passed FROM dq_checks WHERE [check]='opening_lot_integrity'").fetchone()[0],0)

    def test_dashboard_embedded_json_cannot_escape_script(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)
            summary=run(self.c,path)
            payload='</script><img src=x onerror=alert(1)>'
            with sqlite3.connect(path/'warehouse.sqlite') as conn:
                conn.execute('UPDATE inventory_daily SET family=?',(payload,))
                build_report(conn,summary,path/'fixture.html')
            html=(path/'fixture.html').read_text()
            self.assertEqual(html.count('</script>'),1)
            self.assertNotIn(payload,html)
            self.assertIn('\\u003c/script>',html)

    def test_risk_label_isolation_across_scenarios_and_no_horizon(self):
        simulations=[]
        for seed in (21,22):
            with sqlite3.connect(':memory:') as conn:
                ingest(generate(self.c,seed),conn,self.c)
                simulations.append(run_simulation(load_inputs(conn),self.c,seed))
        expected=pd.concat([validate_risk(s) for s in simulations],ignore_index=True)
        mixed=validate_risk(pd.concat(simulations,ignore_index=True))
        assert_frame_equal(expected,mixed)
        blank=validate_risk(simulations[0],horizon=self.c.days+1)
        self.assertEqual(len(blank),6)
        self.assertTrue((blank.observations==0).all())
        self.assertTrue(blank.average_precision.isna().all())
        with self.assertRaisesRegex(ValueError,'positive'):
            validate_risk(simulations[0],horizon=0)

if __name__=='__main__': unittest.main()
