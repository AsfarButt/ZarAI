"""Fresh-checkout startup should explain setup rather than crash on absent scenarios."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest


class PublicationStartup(unittest.TestCase):
    def test_empty_local_database_shows_setup_without_portal_crash(self):
        with tempfile.TemporaryDirectory() as directory,patch('storage.database.DEFAULT_DB',Path(directory)/'empty.sqlite3'):
            app=AppTest.from_file('app.py',default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertTrue(any('not been initialized' in item.value for item in app.warning))
        self.assertTrue(any('scripts.init_db' in item.value for item in app.code))
