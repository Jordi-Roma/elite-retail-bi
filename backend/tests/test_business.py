import csv,io,unittest
from app.analytics import analyze
from app.data import parse_elite,demo
from app.main import scenario,Scenario

class BusinessTests(unittest.TestCase):
    def test_order_not_lines_and_weighted_ticket(self):
        rows=demo('elite')['rows'][:2]
        for r in rows:r.update(order='same',customer='customer',revenue=100,cost=60)
        a=analyze(rows,{},'elite',dict(start='',end='',category='',region=''))
        self.assertEqual(a['kpis']['orders'],1)
        self.assertEqual(a['kpis']['average_order'],200)
        self.assertEqual(a['kpis']['gross_margin'],80)
        self.assertEqual(a['kpis']['repeat_rate'],0)
    def test_missing_cost_is_not_zero(self):
        a=demo('olist');r=analyze(a['rows'],a['metadata'],'olist',dict(start='',end='',category='',region=''))
        self.assertIsNone(r['kpis']['gross_margin'])
    def test_duplicate_ids_and_invalid_rows(self):
        headers=['sale_detail_id','sale_id','date','customer_id','product_name','category_name','region','store_name','quantity','unit_price','unit_cost']
        b=io.StringIO();w=csv.writer(b);w.writerow(headers)
        row=['1','2','2025-01-01','99','P','C','R','S','2','10','6'];w.writerow(row);w.writerow(row)
        w.writerow(['3','3','bad','99','P','C','R','S','2','10','6'])
        rows,meta=parse_elite(b.getvalue().encode())
        self.assertEqual(len(rows),1);self.assertEqual(meta['duplicates'],1);self.assertEqual(meta['rejected_rows'],1)
        self.assertEqual(rows[0]['revenue'],20);self.assertNotEqual(rows[0]['customer'],'99')
    def test_discount_does_not_automatically_increase_volume(self):
        result=scenario(Scenario(case='elite',discount=10))
        self.assertAlmostEqual(result['scenario_revenue'],result['base_revenue']*.9,places=2)
    def test_olist_scenario_has_no_fabricated_profit(self):
        self.assertIsNone(scenario(Scenario(case='olist',discount=5,campaign_cost=100))['scenario_contribution'])

if __name__=='__main__':unittest.main()
