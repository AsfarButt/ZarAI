import json
import unittest
from unittest.mock import patch,MagicMock
from urllib.error import HTTPError,URLError
from services.groq_speech import transcribe_groq
from core.voice import parse_farmer_input


class HostedSpeechContract(unittest.TestCase):
    def test_unsupported_language_never_uploads(self):
        with patch.dict('os.environ',{'GROQ_API_KEY':'unit-test-key','GROQ_SPEECH_LANGUAGE':'en'}),patch('services.groq_speech.urlopen') as upload:
            self.assertEqual(transcribe_groq(b'a',consented=True).status,'needs_input')
            upload.assert_not_called()

    def test_missing_credentials_and_consent_do_not_upload(self):
        with patch.dict('os.environ',{},clear=True),patch('services.groq_speech.urlopen') as upload:
            self.assertEqual(transcribe_groq(b'a').status,'blocked')
            self.assertEqual(transcribe_groq(b'a',consented=True).status,'needs_input')
            upload.assert_not_called()

    def test_request_contract_and_error_fallback(self):
        response=MagicMock();response.__enter__.return_value.read.return_value=json.dumps({'text':'تین ایکڑ'}).encode()
        with patch.dict('os.environ',{'GROQ_API_KEY':'unit-test-key'}),patch('services.groq_speech.preprocess',return_value=(b'WAV',1)),patch('services.groq_speech.urlopen',return_value=response) as upload:
            result=transcribe_groq(b'a',consented=True)
            self.assertEqual(result.status,'ok');self.assertTrue(result.data['confirmation_required'])
            request=upload.call_args.args[0]
            self.assertIn(b'whisper-large-v3',request.data);self.assertIn(b'\r\nur\r\n',request.data)
            self.assertIn('ZarAI',request.get_header('User-agent'))
            self.assertEqual(upload.call_args.kwargs['timeout'],6)
        for error in [HTTPError('url',429,'limited',{},None),URLError('offline'),TimeoutError()]:
            with patch.dict('os.environ',{'GROQ_API_KEY':'unit-test-key'}),patch('services.groq_speech.preprocess',return_value=(b'WAV',1)),patch('services.groq_speech.urlopen',side_effect=error):
                self.assertEqual(transcribe_groq(b'a',consented=True).status,'needs_input')

    def test_unseen_parser_fields_independently(self):
        for text,slot,field,expected in [('7 acres','area','acres','7'),('۱۵ من','harvest','actual_kg','600'),('transport 9000 rupees','cost','cost_pkr','9000')]:
            result=parse_farmer_input(text,slot)
            self.assertEqual(result.status,'ok',result.errors);self.assertEqual(result.data[field],expected)
