import csv,io,json,tempfile,unittest,zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from app import publicado as p

def fixture(broken=False):
    tables={
      'customers_master.csv':[dict(customer_id='1',loyalty_tier='Gold')],
      'products_catalog.csv':[dict(product_id='1',product_name='A',category_id='1',supplier_id='1',retail_price='100',unit_cost='60',is_active='1'),dict(product_id='2',product_name='B',category_id='2',supplier_id='1',retail_price='50',unit_cost='30',is_active='0')],
      'product_categories.csv':[dict(category_id='1',category_name='Electronics'),dict(category_id='2',category_name='Toys')],
      'store_locations.csv':[dict(store_id='1',store_name='Central',store_type='Express',region='North')],
      'staff_records.csv':[dict(staff_id='1',store_id='2')],
      'supplier_directory.csv':[dict(supplier_id='1',country='United Kingdom')],
      'sales_raw_oltp.csv':[dict(txn_id='1',customer_id='1',product_id='1',store_id='1',staff_id='1',quantity='2',payment_method='Card',event_time='2025-01-01'),dict(txn_id='2',customer_id='1',product_id='2',store_id='1',staff_id='1',quantity='1',payment_method='Card',event_time='2025-01-02')],
    }
    if broken:tables.pop('products_catalog.csv')
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        for name,rows in tables.items():
            buf=io.StringIO();writer=csv.DictWriter(buf,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows);z.writestr(name,buf.getvalue())
    return out.getvalue()

class PublishedTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.patches=[patch.object(p,'DATA_DIR',self.root),patch.object(p,'DB',self.root/'elite_original.sqlite'),patch.object(p,'EVIDENCE',self.root/'evidence.json')]
        for item in self.patches:item.start()
        p.summarize_cached.cache_clear()
    def tearDown(self):
        p.summarize_cached.cache_clear()
        for item in reversed(self.patches):item.stop()
        self.temp.cleanup()
    def test_original_join_totals_and_quality(self):
        meta=p.import_archive(fixture());s=p.summary({})
        self.assertEqual(s['kpis']['revenue'],250)
        self.assertEqual(s['kpis']['gross_margin'],100)
        self.assertEqual(s['kpis']['orders'],2)
        self.assertEqual(s['kpis']['customers'],1)
        self.assertEqual(meta['quality']['employee_store_mismatch'],2)
        self.assertEqual(meta['quality']['inactive_product_events'],1)
        self.assertEqual(meta['currency'],'XXX')
        with closing(p.connect()) as db:self.assertNotEqual(db.execute('SELECT customer FROM ventas LIMIT 1').fetchone()[0],'1')
    def test_filters_and_product_scope(self):
        p.import_archive(fixture())
        s=p.summary(dict(category='Toys',store_type='Express'))
        self.assertEqual(s['kpis']['revenue'],50)
        self.assertEqual(s['quality']['total_loaded'],2)
        self.assertEqual(p.summary(dict(product='1'))['kpis']['units'],2)
        self.assertEqual(p.summary(dict(region='Other'))['kpis']['orders'],0)
    def test_failed_import_preserves_previous_source(self):
        meta=p.import_archive(fixture())
        with self.assertRaises(ValueError):p.import_archive(fixture(True))
        self.assertEqual(p.metadata()['snapshot_id'],meta['snapshot_id'])
    def test_evidence_is_bound_to_source_hash(self):
        meta=p.import_archive(fixture())
        p.EVIDENCE.write_text(json.dumps(dict(source_sha256='other')),encoding='utf8')
        self.assertFalse(p.validation()['available'])
        p.EVIDENCE.write_text(json.dumps(dict(source_sha256=meta['source_sha256'])),encoding='utf8')
        self.assertTrue(p.validation()['available'])
