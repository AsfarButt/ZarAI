"""Actual local Streamlit integration; creates fresh isolated fictional scenarios."""
import unittest
from streamlit.testing.v1 import AppTest


class GovernmentPortalIntegration(unittest.TestCase):
    def button(self, app, label):
        return next(item for item in app.button if item.label==label)

    def test_zarai_standalone_registry_and_title(self):
        app=AppTest.from_file('portals/government.py',default_timeout=20).run()
        self.assertEqual(len(app.exception),0)
        self.assertTrue(any(item.value.startswith('ZarAI') for item in app.title))
        self.assertTrue(any('Registered cohort' in item.label for item in app.selectbox))

    def test_unified_government_master_route_and_stale_scenario(self):
        app=AppTest.from_file('app.py',default_timeout=20).run()
        self.assertEqual(len(app.exception),0)
        portal=next(item for item in app.radio if 'Portal' in item.label)
        portal.set_value(portal.options[1]).run()
        self.assertEqual(len(app.exception),0)
        self.button(app,'Create revised scenario').click().run()
        self.assertEqual(len(app.exception),0)
        self.button(app,'Solve and independently validate trade plan').click().run()
        self.assertEqual(len(app.exception),0)
        plan=app.session_state['policy_plan']
        self.assertTrue(plan['validation']['valid'])
        next(item for item in app.checkbox if item.label=='Confirm simulated plan approval').check().run()
        self.button(app,'Approve simulated plan').click().run()
        self.assertEqual(len(app.exception),0)
        self.assertTrue(any(item.value=='Completed in simulation' for item in app.success))
        trace=app.session_state['_master'].trace
        self.assertTrue(any(item['agent']=='trade' and item['tool']=='propose' for item in trace))
        self.assertTrue(any(item['agent']=='trade' and item['tool']=='approve' for item in trace))
        next(item for item in app.selectbox if item.label=='Scenario').set_value('P02').run()
        self.assertEqual(len(app.exception),0)
        self.assertNotIn('policy_plan',app.session_state)


if __name__=='__main__':unittest.main()
