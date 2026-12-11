import re
import subprocess
import unittest
from pathlib import Path

from core.data_files import ROOT, read_json
from scripts.smoke_environment import REQUIRED_IMPORTS


class ReleaseAcceptance(unittest.TestCase):
    def test_fnd_17_observed_environment_smoke_evidence(self):
        evidence = read_json(ROOT / 'reports/step01_environment.json')
        self.assertTrue(evidence['observed_at_utc'])
        for module in REQUIRED_IMPORTS:
            with self.subTest(module=module):
                self.assertEqual(evidence['imports'][module]['status'], 'import_ok')
                self.assertTrue(evidence['imports'][module]['version'])
        self.assertEqual(evidence['pandas_roundtrip'], {'rows': 10, 'status': 'ok'})
        self.assertEqual(evidence['solver']['method'], 'HiGHS')
        self.assertEqual(evidence['solver']['solver_status'], 0)
        self.assertEqual(evidence['solver']['objective'], -6)
        self.assertEqual(evidence['solver']['solution'], [2, 2])
        self.assertEqual(evidence['streamlit']['http_status'], 200)
        self.assertEqual(evidence['streamlit']['bind'], 'loopback')
        self.assertTrue(evidence['microphone'])
        self.assertIn('Fictional sentence', evidence['audio_provenance'])
        self.assertIn(evidence['urdu_tts']['status'], {'audio_generated', 'unavailable'})
        self.assertIn(evidence['urdu_asr']['status'], {'inference_executed', 'model_unavailable', 'unavailable',
                                                     'inference_not_run_no_local_sample'})
        if evidence['urdu_tts']['status'] == 'audio_generated':
            self.assertGreater(evidence['urdu_tts']['frames'], 0)
            self.assertGreater(evidence['urdu_tts']['peak_pcm'], 0)
        if evidence['urdu_asr']['status'] == 'inference_executed':
            self.assertEqual(evidence['urdu_asr']['language'], 'ur')
            self.assertIn('exact_normalized_match', evidence['urdu_asr'])
        if evidence['urdu_asr']['status'] == 'unavailable':
            self.assertTrue(evidence['urdu_asr']['error'])

    def test_fnd_18_privacy_source_rights_and_reproduction(self):
        files = subprocess.check_output(
            ['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'], cwd=ROOT, encoding='utf-8',
        ).split('\0')
        project_files = {Path(name) for name in files if name}
        raw = {path.as_posix() for path in project_files if path.parts[:2] == ('data', 'raw')}
        self.assertEqual(raw, {'data/raw/README.md', 'data/raw/wfp_food_prices_pak.csv'})
        self.assertFalse(any(path.suffix.casefold() in {
            '.sqlite', '.sqlite3', '.db', '.wav', '.mp3', '.safetensors', '.pkl', '.joblib', '.pem', '.key',
        } or path.name.startswith('.env') for path in project_files))
        token = re.compile(r'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{60,}|AKIA[A-Z0-9]{16}|'
                           r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)')
        for file in project_files:
            if file.suffix in {'.py', '.json', '.md', '.csv', '.sql', '.txt'}:
                self.assertIsNone(token.search((ROOT / file).read_text(encoding='utf-8')), file)
        farm = read_json(ROOT / 'data/simulated/farm_scenarios.json')
        allowed_fields = {'scenario_id', 'farmer_id', 'district_id', 'assisted_mode', 'created_at'}
        self.assertTrue(all(set(row['farmer']) == allowed_fields for row in farm['records']))
        self.assertTrue(all(re.fullmatch(r'FARM_[0-9]{6}', row['farmer']['farmer_id']) for row in farm['records']))
        raw_notes = (ROOT / 'data/raw/README.md').read_text(encoding='utf-8')
        self.assertIn('Creative Commons Attribution 3.0', raw_notes)
        self.assertIn('World Food Programme', raw_notes)
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        for command in ('scripts.fetch_sources', 'scripts.normalize_references', 'scripts.generate_simulation',
                        'scripts.init_db', 'unittest discover -s tests'):
            self.assertIn(command, readme)
        replay = (ROOT / 'reports/step01_reproduction.md').read_text(encoding='utf-8')
        self.assertIn('integrity ok', replay)
        self.assertIn('foreign_key_violations 0', replay)
        self.assertIn('clean local clone', replay)
        subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True)
        subprocess.run(['git', 'diff', '--cached', '--check'], cwd=ROOT, check=True)
