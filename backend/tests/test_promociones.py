import unittest
from app.promociones import evaluate
from app.main import ManualScenario, manual_scenario

class PromotionTests(unittest.TestCase):
    def base(self):return dict(revenue=10000,units=100,gross_margin=4000)
    def test_report_example_requires_150_units(self):
        r=evaluate(self.base(),10,50,500)
        self.assertEqual(r['scenario_units'],150)
        self.assertEqual(r['scenario_contribution'],4000)
        self.assertEqual(r['required_units'],150)
        self.assertEqual(r['break_even_volume'],50)
        self.assertEqual(r['max_discount'],10)
        self.assertTrue(r['conserves_margin'])
    def test_discount_without_more_volume_reduces_contribution(self):
        r=evaluate(self.base(),10,0,500)
        self.assertEqual(r['scenario_contribution'],2500)
        self.assertEqual(r['delta_contribution'],-1500)
        self.assertFalse(r['conserves_margin'])
    def test_rounding_conserves_margin_after_threshold(self):
        r=evaluate(self.base(),10,0,0)
        self.assertEqual(r['required_units'],134)
        below=evaluate(self.base(),10,33,0)
        above=evaluate(self.base(),10,34,0)
        self.assertFalse(below['conserves_margin']);self.assertTrue(above['conserves_margin'])
    def test_price_at_cost_cannot_cover_positive_reference(self):
        r=evaluate(self.base(),40,100,500)
        self.assertIsNone(r['required_units'])
        self.assertFalse(r['conserves_margin'])
    def test_no_cost_never_produces_profit(self):
        r=evaluate(dict(revenue=10000,units=100,gross_margin=None),10,100,500)
        self.assertIsNone(r['scenario_contribution']);self.assertIsNone(r['required_units'])
        self.assertTrue(all(s['contribution'] is None for s in r['sensitivity']))
    def test_manual_route_uses_same_model(self):
        r=manual_scenario(ManualScenario())
        self.assertEqual(r['scenario_contribution'],4000)
        self.assertIn('independiente del dataset',r['note'])
    def test_zero_volume_keeps_campaign_cost(self):
        r=evaluate(self.base(),10,-100,500)
        self.assertEqual(r['scenario_units'],0);self.assertEqual(r['scenario_contribution'],-500)
