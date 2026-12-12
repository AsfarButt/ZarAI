"""Regression for corrected-harvest confirmation and actionable rejection."""
import unittest
from streamlit.testing.v1 import AppTest


class StabilizationChecks(unittest.TestCase):
    def test_corrected_mass_edit_clears_its_confirmation(self):
        app=AppTest.from_file('portals/farmer.py',default_timeout=20).run()
        next(item for item in app.selectbox if 'existing fictional lot' in item.label).set_value('LOT_000001').run()
        next(item for item in app.text_input if 'Review reason' in item.label).set_value('Fictional correction review').run()
        next(item for item in app.checkbox if 'Confirm corrected harvest values' in item.label).check().run()
        self.assertTrue(next(item for item in app.checkbox if 'Confirm corrected harvest values' in item.label).value)
        next(item for item in app.number_input if 'Corrected actual kg' in item.label).set_value(5000).run()
        self.assertFalse(next(item for item in app.checkbox if 'Confirm corrected harvest values' in item.label).value)
        next(item for item in app.button if 'Confirm harvest correction' in item.label).click().run()
        self.assertEqual(len(app.exception),0)
        self.assertTrue(any('explicit correction confirmation' in item.value for item in app.warning))


if __name__=='__main__':unittest.main()
