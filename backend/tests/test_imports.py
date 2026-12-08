import csv
import io
import unittest
import zipfile
from app.data import parse_olist, parse_elite
from app.analytics import analyze

def archive(tables):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for name,rows in tables.items():
            csvbuf=io.StringIO();writer=csv.DictWriter(csvbuf,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
            z.writestr(name,csvbuf.getvalue())
    return buf.getvalue()

class ImportTests(unittest.TestCase):
    def source(self):
        return {
            'olist_orders_dataset.csv':[dict(order_id='order1',customer_id='c1',order_status='delivered',order_purchase_timestamp='2025-01-01',order_delivered_customer_date='2025-01-10',order_estimated_delivery_date='2025-01-09')],
            'olist_order_items_dataset.csv':[dict(order_id='order1',order_item_id=str(i),product_id='p1',price='100') for i in (1,2)],
            'olist_customers_dataset.csv':[dict(customer_id='c1',customer_unique_id='unique1',customer_state='SP')],
            'olist_products_dataset.csv':[dict(product_id='p1',product_category_name='casa')],
            'olist_order_payments_dataset.csv':[dict(order_id='order1',payment_type='credit_card'),dict(order_id='order1',payment_type='voucher')],
            'olist_order_reviews_dataset.csv':[dict(order_id='order1',review_score='2',review_creation_date='2025-01-12'),dict(order_id='order1',review_score='5',review_creation_date='2025-01-13')],
        }
    def test_many_payments_and_reviews_do_not_multiply_items(self):
        rows,meta=parse_olist(archive(self.source()))
        result=analyze(rows,meta,'olist',dict(start='',end='',category='',region=''))
        self.assertEqual(result['kpis']['revenue'],200)
        self.assertEqual(result['kpis']['orders'],1)
        self.assertEqual(result['kpis']['review'],2)
        self.assertEqual(result['kpis']['review_denominator'],1)
        self.assertEqual(result['kpis']['delivery_denominator'],1)
        self.assertEqual(result['kpis']['late_rate'],100)
        self.assertEqual(rows[0]['payment'],'credit_card, voucher')
    def test_missing_schema_has_explanatory_error(self):
        source=self.source();source['olist_customers_dataset.csv']=[{'bad':'value'}]
        with self.assertRaisesRegex(ValueError,'Columnas faltantes'):parse_olist(archive(source))
    def test_unrelated_items_are_excluded(self):
        source=self.source();source['olist_order_items_dataset.csv'].append(dict(order_id='unknown',order_item_id='1',product_id='p1',price='50'))
        rows,meta=parse_olist(archive(source))
        self.assertEqual(len(rows),2)
        self.assertEqual(meta['exclusions'][0]['count'],1)
    def test_missing_elite_ids_not_silently_grouped(self):
        raw=b'sale_detail_id,sale_id,date,customer_id,product_name,category_name,region,store_name,quantity,unit_price,unit_cost\n1,,2025-01-01,,P,C,R,S,1,100,60'
        with self.assertRaisesRegex(ValueError,'No hay líneas válidas'):parse_elite(raw)
