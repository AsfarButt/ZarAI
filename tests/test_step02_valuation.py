import unittest
from dataclasses import replace
from decimal import Decimal
from services.valuation import Offer, compare_sale_options, validate_valuation


def offers():
    common = dict(crop_id='WHEAT_GRAIN', grade='fixture_equal_grade', quantity_kg='4800',
                  as_of='2026-12-12', source_id='STEP01_SIMULATION_V1', data_class='SIMULATED',
                  transport_pkr='0', other_pkr='0', commission_rate='0', quality_deduction_pkr='0')
    local = Offer('local', price_pkr_per_kg='77.5', basis='fictional_farm_gate', **common)
    market = replace(local, offer_id='mandi', price_pkr_per_kg='92.5', basis='fictional_wholesale',
                     transport_pkr='12000', other_pkr='3000', commission_rate='0.02')
    return [local, market]


class ValuationAcceptance(unittest.TestCase):
    def test_t14_canonical(self):
        result = compare_sale_options(offers(), '2026-12-12')
        self.assertEqual(result.status, 'ok')
        self.assertEqual(Decimal(result.data['options'][1]['net_pkr']), 420120)
        self.assertEqual(Decimal(result.data['additional_pkr']), 48120)
        self.assertEqual(Decimal(result.data['counteroffer_pkr_per_maund']), 3501)

    def test_t15_transport_reverses_choice(self):
        local, mandi = offers()
        result = compare_sale_options([local, replace(mandi, transport_pkr='65000')], '2026-12-12')
        self.assertEqual(result.data['best_offer_id'], 'local')
        self.assertEqual(Decimal(result.data['options'][1]['net_pkr']), 367120)
        self.assertEqual(Decimal(result.data['additional_pkr']), -4880)

    def test_t16_counteroffer_with_local_costs(self):
        local, mandi = offers()
        result = compare_sale_options([replace(local, commission_rate='0.01', other_pkr='1000'), mandi], '2026-12-12')
        self.assertEqual(Decimal(result.data['counteroffer_pkr_per_maund']).quantize(Decimal('0.01')), Decimal('3544.78'))

    def test_t17_missing_infeasible_zero(self):
        local, mandi = offers()
        self.assertEqual(compare_sale_options([local, replace(mandi, transport_pkr=None)], '2026-12-12').status, 'needs_input')
        result = compare_sale_options([local, replace(mandi, transport_available=False)], '2026-12-12')
        self.assertEqual(result.data['action'], 'no_feasible_alternative')
        self.assertIsNone(result.data['counteroffer_pkr_per_maund'])
        self.assertEqual(compare_sale_options([replace(local, quantity_kg='0')], '2026-12-12').status, 'needs_input')

    def test_t24_changed_input_digest_and_independent_validation(self):
        local, mandi = offers()
        before = compare_sale_options([local, mandi], '2026-12-12')
        after = compare_sale_options([local, replace(mandi, transport_pkr='65000')], '2026-12-12')
        self.assertNotEqual(before.input_version, after.input_version)
        from agents.farmer import FarmerAgent
        from services.valuation import input_digest
        sale = {'quantity_kg': '2000', 'price_pkr_per_kg': '77.5'}
        confirmed = input_digest(sale)
        sale['price_pkr_per_kg'] = '76'
        self.assertEqual(FarmerAgent().record_sale(sale, confirmed, db=None).status, 'blocked')
        before.data['options'][0]['net_pkr'] = '9'
        with self.assertRaises(ValueError):
            validate_valuation(before.data)

    def test_mismatch_delay_and_grade(self):
        local, mandi = offers()
        for altered in (replace(mandi, crop_id='RICE_PADDY'), replace(mandi, grade='other'),
                        replace(mandi, payment_delay_days=5), replace(mandi, as_of='2027-01-01')):
            self.assertEqual(compare_sale_options([local, altered], '2026-12-12').data['action'], 'no_feasible_alternative')
