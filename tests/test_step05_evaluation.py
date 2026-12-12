import math
import unittest
from scripts.evaluate_release import metric,farmer_cases,model_holdout,policy_cases


class ReleaseEvaluation(unittest.TestCase):
    def test_q05_metric_independent_arithmetic(self):
        candidate=metric([100,110,120],[105,108,115]);baseline=metric([100,110,120],[100,100,100])
        self.assertEqual(candidate['mae'],4);self.assertAlmostEqual(candidate['rmse'],math.sqrt(18))
        self.assertEqual(baseline['mae'],10);self.assertAlmostEqual(100*(baseline['mae']-candidate['mae'])/baseline['mae'],60)

    def test_q05_07_08_09_34_five_actual_valuation_tasks(self):
        rows=farmer_cases();self.assertEqual(len(rows),5);self.assertTrue(all(row['correct'] for row in rows))
        self.assertTrue(all(row['manual_seconds']=='NOT_RUN' for row in rows))

    def test_q05_24_25_real_holdout_reproduction(self):
        rows,audit=model_holdout();self.assertEqual(len(rows),3)
        self.assertTrue(all(row['metrics_match_prior'] for row in rows))
        self.assertTrue(audit['chronological']);self.assertTrue(audit['future_perturbation_feature_independence'])
        self.assertTrue(audit['artifact_hash_verified']);self.assertTrue(audit['data_hash_matches_prior'])
        self.assertEqual(audit['selected_from_validation_unchanged'],'last_known_price')

    def test_q05_13_35_twelve_actual_policy_solutions(self):
        rows=policy_cases();self.assertEqual(len(rows),12)
        self.assertTrue(all(row['independent_valid'] for row in rows))
        self.assertEqual(rows[0]['export_t'],'10000.000000');self.assertEqual(rows[0]['import_t'],'5000.000000')
        self.assertEqual(rows[5]['import_t'],'2500.000000');self.assertEqual(rows[5]['trade_protected_unmet_t'],'2500.000000')


if __name__=='__main__':unittest.main()
