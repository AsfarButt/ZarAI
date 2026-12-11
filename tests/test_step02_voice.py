import io
import json
import time
import unittest
import wave
from datetime import datetime, timezone

from core.contracts import Status
from core.data_files import ROOT, write_json
from core.voice import (VoiceSession, candidate_digest, confirmation_urdu, generate_urdu_report,
                        parse_farmer_input, synthesize_urdu, transcribe_urdu, _local_asr,
                        BASE_FILES, BASE_MODEL_PATH)


SAMPLES = [
    ('گندم', 'crop', 'crop_id', 'WHEAT_GRAIN'),
    ('فیصل آباد', 'district', 'district_id', 'PK_PB_PBS_034'),
    ('تین ایکڑ', 'area', 'acres', '3'),
    ('تیس ایکڑ', 'area', 'acres', '30'),
    ('۳ ایکڑ', 'area', 'acres', '3'),
    ('٣ ایکڑ', 'area', 'acres', '3'),
    ('3 acres', 'area', 'acres', '3'),
    ('ایک سو بیس من', 'harvest', 'actual_kg', '4800'),
    ('اکتیس سو روپے فی من', 'price', 'price_pkr_per_kg', '77.5'),
    ('پچاس کلو گرام', 'harvest', 'actual_kg', '50'),
]


class VoiceAcceptance(unittest.TestCase):
    def test_ten_scripted_transcripts(self):
        for text, slot, field, expected in SAMPLES:
            with self.subTest(text=text):
                result = parse_farmer_input(text, slot)
                self.assertEqual(result.status, Status.OK, result.errors)
                self.assertEqual(result.data[field], expected)
                self.assertTrue(result.data['confirmation_required'])

    def test_ambiguous_forms_numbers_unknown_weight(self):
        for text, slot in [('چاول', 'crop'), ('کپاس', 'crop'), ('مکئی', 'crop'),
                           ('تین یا تیس ایکڑ', 'area'), ('15 یا 50 کلو', 'harvest'),
                           ('تین بوریاں', 'harvest'), ('NaN acre', 'area'),
                           ('-3 acres', 'area'), ('منفی تین ایکڑ', 'area'),
                           ('سوا تین ایکڑ', 'area'), ('15', 'area'), ('لاہور یا فیصل آباد', 'district')]:
            with self.subTest(text=text):
                self.assertEqual(parse_farmer_input(text, slot).status, Status.NEEDS_INPUT)

    def test_multiple_registration_fields_and_zero_harvest(self):
        result = parse_farmer_input('فیصل آباد میں تین ایکڑ گندم کاشت کی ہے۔', 'registration')
        self.assertEqual(result.status, Status.OK)
        self.assertEqual(result.data['acres'], '3')
        self.assertEqual(result.data['crop_id'], 'WHEAT_GRAIN')
        self.assertEqual(result.data['district_id'], 'PK_PB_PBS_034')
        self.assertEqual(parse_farmer_input('صفر کلو گرام', 'harvest').data['actual_kg'], '0')
        self.assertEqual(parse_farmer_input('صفر ایکڑ', 'area').status, Status.NEEDS_INPUT)

    def test_confirmation_is_explicit_and_stale_digest_fails(self):
        session = VoiceSession()
        first = session.offer('تین ایکڑ', 'area')
        self.assertEqual(session.values, {})
        self.assertEqual(session.confirm(first.data['digest'], accepted=False).status, Status.BLOCKED)
        session.offer('تیس ایکڑ', 'area')
        self.assertEqual(session.confirm(first.data['digest'], accepted=True).status, Status.BLOCKED)
        current = session.offer('۳ ایکڑ', 'area')
        self.assertEqual(session.confirm(current.data['digest'], accepted=True).status, Status.OK)
        self.assertEqual(session.values['area']['acres'], '3')
        session.offer('تیس ایکڑ', 'area')
        self.assertNotIn('area', session.values)
        self.assertIsNone(session.confirmed_digest)
        session.clear()
        self.assertEqual(session.values, {})
        self.assertIsNone(session.confirmed_digest)

    def test_bounded_correction_fallback(self):
        session = VoiceSession()
        one = session.offer('نامعلوم', 'harvest')
        two = session.offer('تین بوریاں', 'harvest')
        three = session.offer('120 من', 'harvest')
        self.assertFalse(one.data['assisted_mode'])
        self.assertTrue(two.data['assisted_mode'])
        self.assertTrue(three.data['assisted_mode'])
        self.assertEqual(session.values, {})

    def test_dynamic_output_contains_actual_validated_amounts(self):
        payload = {'quantity_kg': '4800', 'local_net_pkr': '372000',
                   'alternative_net_pkr': '420120', 'counteroffer_pkr_per_maund': '3501'}
        text = generate_urdu_report(payload, 'WHEAT_GRAIN')
        for phrase in ('گندم', '4800', '372000', '420120', '3501'):
            self.assertIn(phrase, text)
        audio = synthesize_urdu(text)
        with wave.open(io.BytesIO(audio)) as wav:
            self.assertGreater(wav.getnframes(), 100)
            self.assertEqual(wav.getnchannels(), 1)
        corrected = generate_urdu_report(dict(payload, counteroffer_pkr_per_maund='3600'), 'WHEAT_GRAIN')
        self.assertNotEqual(synthesize_urdu(corrected), audio)

    def test_local_asr_short_audio_and_invalid_upload(self):
        result = transcribe_urdu(synthesize_urdu('تین ایکڑ گندم'))
        self.assertEqual(result.status, Status.OK, result.errors)
        self.assertTrue(result.data['transcript'])
        self.assertTrue(result.data['confirmation_required'])
        self.assertEqual(transcribe_urdu(b'not a recording').status, Status.NEEDS_INPUT)
        self.assertEqual(transcribe_urdu(b'').status, Status.NEEDS_INPUT)


def write_benchmark():
    observations = []
    raw_matches = 0
    recovered = 0
    for text, slot, field, expected in SAMPLES:
        start = time.perf_counter()
        audio = synthesize_urdu(text)
        tts_seconds = time.perf_counter() - start
        asr = transcribe_urdu(audio)
        transcript = asr.data['transcript'] if asr.status == Status.OK else ''
        parsed = parse_farmer_input(transcript, slot) if transcript else None
        raw_correct = bool(parsed and parsed.status == Status.OK and parsed.data.get(field) == expected)
        raw_matches += int(raw_correct)
        # Correct the transient field using the known fictional script, then explicitly confirm.
        session = VoiceSession()
        if transcript:
            offered = session.offer(transcript, slot)
        offered = session.offer(text, slot)
        result = session.confirm(offered.data['digest'], accepted=True) if offered.data and 'digest' in offered.data else None
        recovery = bool(result and result.status == Status.OK and session.values[slot][field] == expected)
        recovered += int(recovery)
        observations.append(dict(scripted_text=text, slot=slot, field=field, expected=expected,
                                 asr_transcript=transcript, asr_status=asr.status.value,
                                 raw_field_exact_match=raw_correct, scripted_manual_correction_confirmed=recovery,
                                 asr_seconds=asr.data['seconds'] if asr.data else None,
                                 tts_seconds=tts_seconds, audio_bytes=len(audio)))
    report_text = generate_urdu_report({'quantity_kg': '4800', 'local_net_pkr': '372000',
                                       'alternative_net_pkr': '420120', 'counteroffer_pkr_per_maund': '3501'},
                                      'WHEAT_GRAIN')
    audio = synthesize_urdu(report_text)
    with wave.open(io.BytesIO(audio)) as wav:
        duration = wav.getnframes() / wav.getframerate()
    _, model_id, revision = _local_asr()
    using_base = model_id.endswith('-base')
    report = dict(
        observed_at_utc=datetime.now(timezone.utc).isoformat(), sample_count=len(SAMPLES),
        input_data_class='SIMULATED', input_method='Local eSpeak NG synthetic utterances',
        asr_model=model_id, model_revision=revision,
        asr_license='MIT', tts_runtime='espeakng-loader 0.2.4 / eSpeak NG', tts_license='GPL-3.0-or-later',
        model_sha256=BASE_FILES['model.bin'] if using_base else
            'dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1',
        model_acquisition={'command': 'python -m core.voice --fetch-base',
                           'local_path': str(BASE_MODEL_PATH.relative_to(ROOT)), 'sha256': BASE_FILES}
            if using_base else None,
        raw_field_exact_matches=raw_matches, manual_scripted_corrections_confirmed=recovered,
        observations=observations, dynamic_report_text=report_text,
        dynamic_report_duration_seconds=duration, dynamic_audio_generated=True,
        human_audio_playback_verified=False, human_speech_tested=False, microphone_capture_tested=False,
        reproduction_commands=['python -m unittest tests.test_step02_voice -v',
                               'python -m tests.test_step02_voice'],
        corrective_history=['First test run flagged a missed alternative district expression.',
                            'Explicit Urdu یا and English or alternatives now require clarification.',
                            'Seven voice tests passed after the correction.'],
        limitations=['Synthetic input gives no evidence of field recognition for human speech.',
                     'Scripted manual correction recovery is deterministic confirmation behavior.',
                     'Human verification of Urdu intelligibility and spoken numeric precision is pending.',
                     'Local ASR errors require manual or assisted field correction.'],
    )
    write_json(ROOT / 'reports/step02_voice.json', report)
    print(json.dumps({key: report[key] for key in ('sample_count', 'raw_field_exact_matches',
                     'manual_scripted_corrections_confirmed', 'dynamic_report_duration_seconds')}, ensure_ascii=False))


if __name__ == '__main__':
    write_benchmark()
