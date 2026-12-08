"""Integration checks against the distributed public seed and independent totals."""
import gzip
import json
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from app import olist

ROOT=Path(__file__).resolve().parents[2]

class OlistTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.db=Path(cls.temp.name)/'olist.sqlite'
        with gzip.open(ROOT/'deploy/olist_dw.sqlite.gz','rb') as src,cls.db.open('wb') as dst:shutil.copyfileobj(src,dst)
        cls.db_patch=patch.object(olist,'DB',cls.db);cls.db_patch.start()
        olist._summary.cache_clear();olist.investigation.cache_clear()
    @classmethod
    def tearDownClass(cls):
        olist._summary.cache_clear();cls.db_patch.stop();cls.temp.cleanup()
    def test_source_counts_and_grain(self):
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM fact_pedido_olist').fetchone()[0],99441)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM fact_item_olist').fetchone()[0],112650)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM fact_pago_olist').fetchone()[0],103886)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM fact_resena_olist').fetchone()[0],98673)
        s=olist.summary({});k=s['kpis']
        self.assertEqual((k['orders'],k['units'],k['customers']),(96478,110197,93358))
        self.assertAlmostEqual(k['revenue'],13221498.11,places=2)
        self.assertIsNone(k['gross_margin'])
        self.assertEqual(k['delivery_denominator'],96470)
        self.assertAlmostEqual(k['late_rate'],6534/96470*100,places=8)
        self.assertEqual(k['review_denominator'],95832)
        self.assertAlmostEqual(sum(c['revenue'] for c in s['categories']),k['revenue'],places=2)
        self.assertEqual(sum(c['units'] for c in s['categories']),110197)
        self.assertEqual(s['products'],[])
        exported=olist.summary({},include_products=True)
        self.assertEqual(len(exported['products']),32216)
        self.assertAlmostEqual(sum(p['revenue'] for p in exported['products']),k['revenue'],places=2)
    def test_filters_and_empty_universe(self):
        s=olist.summary(dict(start='2018-07-01',end='2018-08-31',region='SP'))
        self.assertEqual(s['kpis']['orders'],5879)
        self.assertEqual(s['kpis']['delivery_denominator'],5876)
        with closing(sqlite3.connect(self.db)) as db:
            expected=db.execute("SELECT SUM(i.price) FROM fact_item_olist i JOIN fact_pedido_olist o ON o.order_id=i.order_id WHERE o.order_status='delivered' AND o.customer_state='SP' AND o.date BETWEEN '2018-07-01' AND '2018-08-31'").fetchone()[0]
        self.assertAlmostEqual(s['kpis']['revenue'],expected,places=2)
        empty=olist.summary(dict(start='2026-01-01'))
        self.assertEqual(empty['kpis']['orders'],0)
        self.assertIsNone(empty['kpis']['late_rate'])
        self.assertEqual(empty['categories'],[])
    def test_rank_is_product_scoped_and_reconciles(self):
        s=olist.summary(dict(top=100))
        self.assertEqual(s['kpis']['product_count'],100)
        self.assertAlmostEqual(sum(p['revenue'] for p in s['products']),s['kpis']['revenue'],places=2)
    def test_review_comparison_uses_order_denominator(self):
        r=olist.investigation();a=r['association']
        self.assertEqual(a['n_exposed']+a['n_reference'],95824)
        self.assertEqual(a['events_exposed'],3980)
        self.assertEqual(a['events_reference'],8282)
        self.assertAlmostEqual(a['risk_ratio'],(3980/6381)/(8282/89443),places=8)
    def test_source_evidence_mismatch_is_rejected(self):
        with patch.object(olist,'investigation',return_value={'source_sha256':'different-source'}):
            with self.assertRaisesRegex(RuntimeError,'no coincide'):olist.connect()
    def test_binary_optimizer_and_resource_constraints(self):
        r=olist.optimize();self.assertEqual(len(r['alternatives']),8)
        self.assertEqual(r['best']['code'],'A1+A3')
        self.assertEqual(r['best']['hours'],70)
        self.assertAlmostEqual(r['best']['cost'],5902.2)
        self.assertAlmostEqual(r['best']['avoided_late'],20.45)
        for kw in [dict(budget=0),dict(hours=0),dict(effectiveness=0)]:self.assertEqual(olist.optimize(**kw)['best']['code'],'Sin piloto')
        r=olist.optimize(budget=10000,hours=80)
        self.assertFalse(next(a for a in r['alternatives'] if a['code']=='A1+A2')['feasible'])
        self.assertEqual(olist.optimize(budget=10000,hours=120)['best']['code'],'A1+A2')

if __name__=='__main__':unittest.main()
