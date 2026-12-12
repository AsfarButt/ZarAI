"""Local speech, conservative slot extraction and explicit draft confirmation."""

import ctypes
import hashlib
import io
import json
import os
import re
import threading
import time
import unicodedata
import wave
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from core.catalog import alias_key, load_forms
from core.contracts import Status, ToolResult
from core.data_files import ROOT, sha256_file
from core.units import acres, decimal_text, mass_kg, number, price_pkr_per_kg

VERSION = 'step02-v1'
MODEL_PATH = ROOT / 'data/local/audio_smoke/faster-whisper-tiny'
BASE_MODEL_PATH = ROOT / 'data/local/audio_smoke/faster-whisper-base'
BASE_REVISION = 'ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66'
BASE_FILES = {
    'config.json': '56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a',
    'model.bin': 'd01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9',
    'tokenizer.json': 'fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab',
    'vocabulary.txt': '34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913',
}
MAX_AUDIO_SECONDS = 15
MAX_CORRECTION_ATTEMPTS = 2
_SPEECH_LOCK = threading.Lock()
DISTRICT_ALIASES = {
    'فیصل آباد': 'PK_PB_PBS_034', 'فیصلاباد': 'PK_PB_PBS_034',
}
SMALL_NUMBERS = {
    'صفر': 0, 'ایک': 1, 'دو': 2, 'تین': 3, 'چار': 4, 'پانچ': 5, 'چھ': 6,
    'سات': 7, 'آٹھ': 8, 'نو': 9, 'دس': 10, 'گیارہ': 11, 'بارہ': 12,
    'تیرہ': 13, 'چودہ': 14, 'پندرہ': 15, 'سولہ': 16, 'سترہ': 17,
    'اٹھارہ': 18, 'انیس': 19, 'بیس': 20, 'اکیس': 21, 'بائیس': 22,
    'تئیس': 23, 'چوبیس': 24, 'پچیس': 25, 'چھبیس': 26, 'ستائیس': 27,
    'اٹھائیس': 28, 'انتیس': 29, 'تیس': 30, 'اکتیس': 31, 'بتیس': 32,
    'تینتیس': 33, 'چونتیس': 34, 'پینتیس': 35, 'چھتیس': 36, 'سینتیس': 37,
    'اڑتیس': 38, 'انتالیس': 39, 'چالیس': 40, 'اکتالیس': 41, 'بیالیس': 42,
    'تینتالیس': 43, 'چوالیس': 44, 'پینتالیس': 45, 'چھیالیس': 46,
    'سینتالیس': 47, 'اڑتالیس': 48, 'انچاس': 49, 'پچاس': 50, 'ساٹھ': 60,
    'ستر': 70, 'اسی': 80, 'نوے': 90,
    'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
    'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'fifteen': 15,
    'twenty': 20, 'thirty': 30, 'fifty': 50,
}
SCALES = {'سو': 100, 'ہزار': 1000, 'لاکھ': 100000, 'hundred': 100, 'thousand': 1000}
UNIT_ALIASES = {
    'acre': ('ایکڑ', 'acre', 'acres'),
    'ha': ('ہیکٹر', 'hectare', 'hectares'),
    'kg': ('کلوگرام', 'کلو گرام', 'کلو', 'kg', 'kilogram', 'kilograms'),
    'maund': ('من', 'maund', 'maunds'),
    't': ('ٹن', 'tonne', 'tonnes'),
}


def envelope(status, data=None, errors=(), warnings=()):
    return ToolResult(status=status, input_version=VERSION, data=data, errors=tuple(errors), warnings=tuple(warnings))


def normalized_text(text):
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        raise ValueError('Enter a short field value for confirmation.')
    value = unicodedata.normalize('NFKC', text).casefold()
    value = ''.join(str(unicodedata.digit(char)) if char.isdigit() else char for char in value)
    return ' '.join(value.replace('٫', '.').split())


def contains_phrase(text, phrase):
    return re.search(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', text) is not None


def extract_number(text):
    """Parse one contiguous number phrase and ask for correction on alternatives."""
    if re.search(r'[-−]\s*\d|\b(?:nan|inf|infinity|negative|minus)\b|\d[eE][+-]?\d', text):
        raise ValueError('Quantity must be a finite nonnegative number.')
    if any(contains_phrase(text, word) for word in ('منفی', 'سوا', 'ساڑھے', 'ڈیڑھ', 'پونے', 'نصف', 'آدھا')):
        raise ValueError('Please confirm this number using digits.')
    tokens = re.findall(r'\d+(?:\.\d+)?|[^\W\d_]+', text, flags=re.UNICODE)
    groups = []
    current = []
    for token in tokens:
        if token in SMALL_NUMBERS or token in SCALES or re.fullmatch(r'\d+(?:\.\d+)?', token):
            current.append(token)
        elif current:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    if len(groups) != 1:
        raise ValueError('Please state exactly one number for this field.')
    group = groups[0]
    total = Decimal(0)
    part = Decimal(0)
    prior_was_value = False
    for token in group:
        if token in SCALES:
            scale = SCALES[token]
            part = (part or Decimal(1)) * scale
            if scale >= 1000:
                total += part
                part = Decimal(0)
            prior_was_value = False
        else:
            value = Decimal(SMALL_NUMBERS[token]) if token in SMALL_NUMBERS else number(token)
            if prior_was_value:
                # Only conventional English tens-plus-ones is accepted here.
                if part not in {20, 30, 50} or not 0 < value < 10:
                    raise ValueError('Number wording is ambiguous. Please correct this field.')
            part += value
            prior_was_value = True
    return number(total + part)


def extract_unit(text, allowed):
    matches = {unit for unit, aliases in UNIT_ALIASES.items() if unit in allowed
               and any(contains_phrase(text, alias) for alias in aliases)}
    if len(matches) != 1:
        raise ValueError('Please confirm the unit. Bags and cobs require a confirmed weight.')
    return matches.pop()


def crop_from_text(text, forms):
    matches = []
    for crop_id, form in forms.items():
        names = (crop_id.casefold(), form['label_en'].casefold(), form['label_ur'], *form['aliases'].split('|'))
        for name in names:
            if name and contains_phrase(text, alias_key(name)):
                matches.append((len(name), crop_id))
    if not matches:
        raise ValueError('Please select the crop and its physical form.')
    longest = max(length for length, _ in matches)
    candidates = {crop for length, crop in matches if length == longest}
    if len(candidates) != 1:
        raise ValueError('Please confirm the physical form of this crop.')
    return candidates.pop()


def district_options():
    from contextlib import closing
    from storage.database import connect

    with closing(connect(readonly=True)) as db:
        rows = db.execute('SELECT DISTINCT district_id,district_name FROM yield_references').fetchall()
    aliases = dict(DISTRICT_ALIASES)
    for row in rows:
        name = alias_key(row['district_name'])
        aliases[name] = row['district_id']
        aliases[name.removesuffix(' district')] = row['district_id']
    return aliases


def parse_farmer_input(text, expected_slot, catalogue_version='step01-v1', district_aliases=None):
    """Extract candidates. A successful parse always requires explicit confirmation."""
    try:
        clean = normalized_text(text)
        if contains_phrase(clean, 'یا') or contains_phrase(clean, 'or'):
            raise ValueError('Please confirm one value for this field.')
        slot = {'acres': 'area', 'actual_kg': 'harvest', 'offer': 'price', 'crop_id': 'crop',
                'district_id': 'district'}.get(expected_slot, expected_slot)
        data = {'slot': slot, 'confirmation_required': True, 'catalogue_version': catalogue_version}
        if slot == 'registration':
            for name in ('crop', 'district', 'area'):
                result = parse_farmer_input(clean, name, catalogue_version, district_aliases)
                if result.status != Status.OK:
                    return result
                data.update({key: value for key, value in result.data.items()
                             if key not in {'slot', 'confirmation_required', 'catalogue_version'}})
        elif slot == 'crop':
            data['crop_id'] = crop_from_text(clean, load_forms())
        elif slot == 'district':
            aliases = district_options() if district_aliases is None else district_aliases
            matches = {district for alias, district in aliases.items() if contains_phrase(clean, alias_key(alias))}
            if len(matches) != 1:
                raise ValueError('Please select one recognized district.')
            data['district_id'] = matches.pop()
        elif slot in {'area', 'harvest', 'price', 'cost'}:
            value = extract_number(clean)
            data['original_value'] = decimal_text(value)
            if slot == 'area':
                unit = extract_unit(clean, {'acre', 'ha'})
                converted = acres(value, unit)
                number(converted, 'area', positive=True)
                data.update(acres=decimal_text(converted), original_unit=unit)
            elif slot == 'harvest':
                unit = extract_unit(clean, {'kg', 'maund', 't'})
                data.update(actual_kg=decimal_text(mass_kg(value, unit)), original_unit=unit)
            elif slot == 'price':
                unit = extract_unit(clean, {'kg', 'maund', 't'})
                basis = {'kg': 'PKR/kg', 'maund': 'PKR/40 kg', 't': 'PKR/t'}[unit]
                if not any(contains_phrase(clean, label) for label in ('روپے', 'روپیہ', 'pkr', 'rupees')):
                    raise ValueError('Please confirm PKR currency and the price unit.')
                data.update(price_pkr_per_kg=decimal_text(price_pkr_per_kg(value, basis)), original_unit=basis)
            else:
                if not any(contains_phrase(clean, label) for label in ('روپے', 'روپیہ', 'pkr', 'rupees')):
                    raise ValueError('Please confirm this expense in PKR.')
                data.update(cost_pkr=decimal_text(value), original_unit='PKR')
        elif slot == 'season':
            choices = {'ربیع': 'RABI', 'ربی': 'RABI', 'rabi': 'RABI', 'خریف': 'KHARIF',
                       'kharif': 'KHARIF', 'سالانہ': 'ANNUAL', 'annual': 'ANNUAL'}
            matches = {season for phrase, season in choices.items() if contains_phrase(clean, phrase)}
            if len(matches) != 1:
                raise ValueError('Please select the crop season.')
            data['season'] = matches.pop()
        else:
            return envelope(Status.UNSUPPORTED, errors=('Unsupported expected slot.',))
        return envelope(Status.OK, data)
    except (ValueError, TypeError) as exc:
        return envelope(Status.NEEDS_INPUT, errors=(str(exc),))


def candidate_digest(value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


@dataclass
class VoiceSession:
    """Transient confirmed values. Callers still validate each persistence operation."""

    values: dict = field(default_factory=dict)
    pending: dict | None = None
    revision: int = 0
    attempts: dict = field(default_factory=dict)
    confirmed_digest: str | None = None

    def offer(self, text, slot, **kwargs):
        self.pending = None
        self.confirmed_digest = None
        canonical_slot = {'acres': 'area', 'actual_kg': 'harvest', 'offer': 'price',
                          'crop_id': 'crop', 'district_id': 'district'}.get(slot, slot)
        self.values.pop(canonical_slot, None)
        self.revision += 1
        if self.attempts.get(slot, 0) >= MAX_CORRECTION_ATTEMPTS:
            return envelope(Status.NEEDS_INPUT, {'assisted_mode': True}, errors=('Use manual or assisted correction.',))
        result = parse_farmer_input(text, slot, **kwargs)
        if result.status == Status.OK:
            self.pending = dict(result.data)
            return envelope(Status.NEEDS_INPUT, {'candidate': self.pending, 'digest': candidate_digest(self.pending),
                                               'revision': self.revision, 'confirmation_required': True})
        self.attempts[slot] = self.attempts.get(slot, 0) + 1
        return envelope(Status.NEEDS_INPUT, {'assisted_mode': self.attempts[slot] >= MAX_CORRECTION_ATTEMPTS},
                        errors=result.errors)

    def confirm(self, digest, *, accepted):
        if self.pending is None or not accepted or digest != candidate_digest(self.pending):
            return envelope(Status.BLOCKED, errors=('Confirm the current candidate explicitly.',))
        slot = self.pending['slot']
        self.values[slot] = dict(self.pending)
        self.attempts[slot] = 0
        self.confirmed_digest = candidate_digest(self.values)
        self.pending = None
        return envelope(Status.OK, {'confirmed': dict(self.values), 'digest': self.confirmed_digest,
                                    'revision': self.revision})

    def clear(self):
        self.values.clear()
        self.attempts.clear()
        self.pending = None
        self.confirmed_digest = None
        self.revision += 1


def confirmation_urdu(candidate):
    fields = []
    forms = load_forms()
    if 'crop_id' in candidate:
        fields.append(forms[candidate['crop_id']]['label_ur'])
    if 'district_id' in candidate:
        spoken_district = 'فیصل آباد' if candidate['district_id'] == 'PK_PB_PBS_034' else candidate['district_id']
        fields.append(spoken_district)
    if 'acres' in candidate:
        fields.append(f"{candidate['acres']} ایکڑ")
    if 'actual_kg' in candidate:
        fields.append(f"{candidate['actual_kg']} کلو گرام اصل پیداوار")
    if 'price_pkr_per_kg' in candidate:
        fields.append(f"{candidate['price_pkr_per_kg']} روپے فی کلو گرام")
    if 'cost_pkr' in candidate:
        fields.append(f"{candidate['cost_pkr']} روپے اخراجات")
    return 'آپ کی درج کردہ معلومات۔ ' + '۔ '.join(fields) + '۔ کیا یہ درست ہے؟'


def generate_urdu_report(data, crop_id):
    """Format validated quantities without recomputing a valuation."""
    crop = load_forms()[crop_id]['label_ur']
    quantity = decimal_text(number(data['quantity_kg']))
    local = decimal_text(number(data['local_net_pkr']))
    pieces = [f'{crop} کی مقدار {quantity} کلو گرام ہے۔ خریدار کی خالص پیشکش {local} روپے ہے۔']
    if data.get('alternative_net_pkr') is not None:
        alternative = decimal_text(number(data['alternative_net_pkr']))
        pieces.append(f'منڈی کے اخراجات کے بعد خالص رقم {alternative} روپے ہے۔')
    if data.get('counteroffer_pkr_per_maund') is not None:
        counter = decimal_text(number(data['counteroffer_pkr_per_maund']))
        pieces.append(f'حساب کے مطابق بات چیت کا حوالہ {counter} روپے فی من ہے۔')
    pieces.append('یہ دی گئی معلومات پر مبنی تخمینہ ہے۔ فروخت کی ضمانت نہیں۔')
    return ' '.join(pieces)


def synthesize_urdu(text):
    """Return dynamic WAV bytes through local eSpeak NG without writing audio."""
    import espeakng_loader

    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        raise ValueError('Urdu text must contain 1 to 2000 characters.')
    with _SPEECH_LOCK:
        library = ctypes.CDLL(espeakng_loader.get_library_path())
        callback_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)
        chunks = []

        @callback_type
        def callback(samples, count, _events):
            if samples and count > 0:
                chunks.append(ctypes.string_at(samples, count * ctypes.sizeof(ctypes.c_short)))
            return 0

        library.espeak_Initialize.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int)
        library.espeak_SetVoiceByName.argtypes = (ctypes.c_char_p,)
        library.espeak_SetSynthCallback.argtypes = (callback_type,)
        library.espeak_SetSynthCallback.restype = None
        library.espeak_Synth.argtypes = (ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_int,
                                        ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p)
        sample_rate = library.espeak_Initialize(2, 0, os.fsencode(Path(espeakng_loader.get_data_path()).parent), 0x8000)
        if sample_rate <= 0:
            raise RuntimeError('Local eSpeak NG initialization failed.')
        try:
            if library.espeak_SetVoiceByName(b'ur') != 0:
                raise RuntimeError('Local Urdu voice is unavailable.')
            library.espeak_SetSynthCallback(callback)
            encoded = text.encode('utf-8')
            if library.espeak_Synth(encoded, len(encoded) + 1, 0, 1, 0, 1, None, None) != 0:
                raise RuntimeError('Urdu synthesis failed.')
        finally:
            library.espeak_Terminate()
        pcm = b''.join(chunks)
        if not pcm or not any(pcm):
            raise RuntimeError('Urdu synthesis produced empty audio.')
        output = io.BytesIO()
        with wave.open(output, 'wb') as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(sample_rate)
            wav.writeframes(pcm)
        return output.getvalue()


@lru_cache(maxsize=1)
def _local_asr():
    from faster_whisper import WhisperModel
    from scripts.smoke_environment import MODEL_FILES

    path, files, identifier, revision = MODEL_PATH, MODEL_FILES, 'Systran/faster-whisper-tiny', 'd90ca5fe260221311c53c58e660288d3deb8d356'
    if all((BASE_MODEL_PATH / name).is_file() and sha256_file(BASE_MODEL_PATH / name) == expected
           for name, expected in BASE_FILES.items()):
        path, files, identifier, revision = BASE_MODEL_PATH, BASE_FILES, 'Systran/faster-whisper-base', BASE_REVISION
    for name, expected in files.items():
        asset = path / name
        if not asset.is_file() or sha256_file(asset) != expected:
            raise RuntimeError('The pinned local Urdu ASR asset is missing or changed.')
    model = WhisperModel(str(path), device='cpu', compute_type='int8', cpu_threads=2, local_files_only=True)
    return model, identifier, revision


def transcribe_urdu(audio_bytes, *, provider='local', consented=False):
    """Decode a short local WAV upload and return an unconfirmed transcript."""
    if provider=='groq':
        from services.groq_speech import transcribe_groq
        return transcribe_groq(audio_bytes,consented=consented)
    if provider!='local':
        return envelope(Status.UNSUPPORTED,errors=('Select local or Groq speech.',))
    try:
        import av
        import numpy as np
    except ImportError:
        return envelope(Status.UNSUPPORTED, errors=('Local speech dependencies are unavailable. Use assisted entry.',))

    if not isinstance(audio_bytes, bytes) or not audio_bytes or len(audio_bytes) > 5_000_000:
        return envelope(Status.NEEDS_INPUT, errors=('Upload a short WAV recording, at most 15 seconds.',))
    start = time.perf_counter()
    try:
        chunks = []
        resampler = av.AudioResampler(format='s16', layout='mono', rate=16000)
        with av.open(io.BytesIO(audio_bytes)) as container:
            duration = 0
            for frame in container.decode(audio=0):
                duration += frame.samples / frame.sample_rate
                if duration > MAX_AUDIO_SECONDS:
                    raise ValueError('Audio exceeds the 15-second limit.')
                for converted in resampler.resample(frame):
                    chunks.append(converted.to_ndarray().flatten())
            for converted in resampler.resample(None):
                chunks.append(converted.to_ndarray().flatten())
        if not chunks:
            raise ValueError('Audio contains no speech samples.')
        pcm = np.concatenate(chunks).astype(np.float32) / 32768
        if not np.any(pcm):
            raise ValueError('Audio is silent. Use manual or assisted correction.')
        model, identifier, revision = _local_asr()
        segments, info = model.transcribe(pcm, language='ur', beam_size=5, temperature=0,
                                         vad_filter=False, condition_on_previous_text=False)
        transcript = ' '.join(segment.text.strip() for segment in segments).strip()
        if not transcript:
            raise ValueError('No speech recognized. Use manual or assisted correction.')
        return envelope(Status.OK, {'transcript': transcript, 'language': info.language,
                                    'duration_seconds': duration, 'seconds': time.perf_counter() - start,
                                    'model': identifier, 'revision': revision, 'confirmation_required': True},
                        warnings=('Local model recognition requires field confirmation and correction.',))
    except (ValueError, RuntimeError, OSError, av.error.FFmpegError) as exc:
        return envelope(Status.NEEDS_INPUT, errors=(str(exc),))


def fetch_base_model():
    """Acquire the pinned public base model within a single bounded attempt."""
    from urllib.request import urlopen

    stop_at = time.monotonic() + 100
    BASE_MODEL_PATH.mkdir(parents=True, exist_ok=True)
    for name, expected in BASE_FILES.items():
        destination = BASE_MODEL_PATH / name
        if destination.is_file() and sha256_file(destination) == expected:
            continue
        remaining = stop_at - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Base model acquisition exceeded its 100-second limit.')
        temporary = destination.with_suffix(destination.suffix + '.part')
        try:
            url = f'https://huggingface.co/Systran/faster-whisper-base/resolve/{BASE_REVISION}/{name}'
            with urlopen(url, timeout=min(remaining, 15)) as response, temporary.open('wb') as output:
                while chunk := response.read(1024 * 1024):
                    if time.monotonic() >= stop_at:
                        raise TimeoutError('Base model acquisition exceeded its 100-second limit.')
                    output.write(chunk)
            if sha256_file(temporary) != expected:
                raise ValueError(f'Pinned base model checksum mismatch for {name}.')
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
    print(f'Pinned base model ready in {BASE_MODEL_PATH}')


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch-base', action='store_true')
    arguments = parser.parse_args()
    if arguments.fetch_base:
        fetch_base_model()
