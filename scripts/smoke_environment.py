"""Exercise Step 01 dependency readiness and a fictional offline Urdu audio sample."""

import argparse
import ctypes
import importlib
import importlib.metadata
import os
import platform
import socket
import sqlite3
import subprocess
import sys
import sysconfig
import tempfile
import time
import wave
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from core.data_files import ROOT, sha256_file, write_json

MODEL_ID = 'Systran/faster-whisper-tiny'
MODEL_REVISION = 'd90ca5fe260221311c53c58e660288d3deb8d356'
MODEL_FILES = {
    'model.bin': 'dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1',
    'config.json': 'a73a28cdfe1c43ccc7202fa333d1f89c202477271407ae9a7f19afa52039cac8',
    'tokenizer.json': 'fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab',
    'vocabulary.txt': '34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913',
}
DEFAULT_MODEL = ROOT / 'data/local/audio_smoke/faster-whisper-tiny'
URDU_SAMPLE = 'میرے پاس تین ایکڑ زمین ہے۔'
REQUIRED_IMPORTS = ('numpy', 'pandas', 'pyarrow', 'pypdf', 'scikit-learn', 'scipy', 'streamlit', 'plotly')
OPTIONAL_IMPORTS = ('faster-whisper', 'ctranslate2', 'espeakng-loader', 'av')


def imports():
    aliases = {'scikit-learn': 'sklearn', 'faster-whisper': 'faster_whisper',
               'espeakng-loader': 'espeakng_loader'}
    entries = {}
    for package in (*REQUIRED_IMPORTS, *OPTIONAL_IMPORTS):
        try:
            importlib.import_module(aliases.get(package, package))
            entries[package] = {'status': 'import_ok', 'version': importlib.metadata.version(package)}
        except Exception as exc:
            entries[package] = {'status': 'unavailable', 'error': f'{type(exc).__name__}: {exc}'}
    return entries


def run_solver():
    from scipy.optimize import linprog

    start = time.perf_counter()
    result = linprog([-1, -2], A_ub=[[1, 1], [0, 1]], b_ub=[4, 2], bounds=(0, None), method='highs')
    solved = result.success and abs(result.fun + 6) < 1e-9 and all(abs(value - 2) < 1e-9 for value in result.x)
    return dict(status='ok' if solved else 'failed', method='HiGHS', solver_status=int(result.status),
                objective=float(result.fun) if result.success else None,
                solution=result.x.tolist() if result.success else None,
                seconds=round(time.perf_counter() - start, 4))


def read_write_references(temporary):
    import pandas as pd

    input_file = ROOT / 'data/processed/market_prices.csv'
    sample = pd.read_csv(input_file, nrows=10, dtype=str, keep_default_na=False)
    path = temporary / 'pandas_roundtrip.csv'
    sample.to_csv(path, index=False)
    replayed = pd.read_csv(path, dtype=str, keep_default_na=False)
    return {'status': 'ok' if sample.equals(replayed) and len(sample) == 10 else 'failed', 'rows': len(sample)}


def streamlit_health(temporary):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    probe = temporary / 'streamlit_startup_probe.py'
    probe.write_text('import streamlit as st\nst.text("Dependency smoke probe")\n', encoding='utf-8')
    env = os.environ.copy()
    executable = sys.executable
    if os.name == 'nt' and sys.prefix != sys.base_prefix:
        # Windows venv executables can spawn a Python child. Start that interpreter
        # directly so terminating the probe stops the actual loopback server.
        executable = sys._base_executable
        env['PYTHONPATH'] = sysconfig.get_path('purelib')
    command = [executable, '-m', 'streamlit', 'run', str(probe), '--server.address=127.0.0.1',
               f'--server.port={port}', '--server.headless=true', '--browser.gatherUsageStats=false']
    flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    with (temporary / 'streamlit_startup.log').open('w+b') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, creationflags=flags, env=env)
        try:
            stop_at = time.monotonic() + 20
            while process.poll() is None and time.monotonic() < stop_at:
                try:
                    with urlopen(f'http://127.0.0.1:{port}/_stcore/health', timeout=1) as response:
                        if response.status == 200 and response.read().strip() == b'ok':
                            return {'status': 'ok', 'http_status': 200, 'health_body': 'ok', 'bind': 'loopback'}
                except (URLError, TimeoutError):
                    pass
                time.sleep(0.2)
            log.seek(0)
            return {'status': 'failed', 'log_tail': log.read().decode('utf-8', errors='replace')[-1500:]}
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def synthesize_sample(path):
    import espeakng_loader
    import numpy as np

    library = ctypes.CDLL(espeakng_loader.get_library_path())
    receive_pcm = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)
    chunks = []

    @receive_pcm
    def callback(samples, count, _events):
        if samples and count > 0:
            chunks.append(ctypes.string_at(samples, count * ctypes.sizeof(ctypes.c_short)))
        return 0

    library.espeak_Initialize.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int)
    library.espeak_SetVoiceByName.argtypes = (ctypes.c_char_p,)
    library.espeak_SetSynthCallback.argtypes = (receive_pcm,)
    library.espeak_SetSynthCallback.restype = None
    library.espeak_Synth.argtypes = (ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_int,
                                     ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p)
    data_parent = Path(espeakng_loader.get_data_path()).parent
    output_synchronous, return_on_init_error, utf8_text, position_character = 2, 0x8000, 1, 1
    sample_rate = library.espeak_Initialize(output_synchronous, 0, os.fsencode(data_parent), return_on_init_error)
    if sample_rate <= 0:
        raise RuntimeError('eSpeak NG did not initialize')
    try:
        if library.espeak_SetVoiceByName(b'ur') != 0:
            raise RuntimeError('Urdu eSpeak NG voice is unavailable')
        library.espeak_SetSynthCallback(callback)
        encoded = URDU_SAMPLE.encode('utf-8')
        code = library.espeak_Synth(encoded, len(encoded) + 1, 0, position_character, 0, utf8_text, None, None)
        if code != 0:
            raise RuntimeError(f'eSpeak synthesis failed with return code {code}')
    finally:
        library.espeak_Terminate()
    pcm = b''.join(chunks)
    samples = np.frombuffer(pcm, dtype='<i2')
    if not samples.size or not np.any(samples):
        raise RuntimeError('eSpeak produced silent or empty PCM')
    with wave.open(str(path), 'wb') as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        output.writeframes(pcm)
    return dict(status='audio_generated', text=URDU_SAMPLE, voice='ur', sample_rate_hz=sample_rate,
                frames=int(samples.size), duration_seconds=round(samples.size / sample_rate, 3),
                peak_pcm=int(np.max(np.abs(samples.astype(np.int32)))), sha256=sha256_file(path))


def transcribe_sample(path, model_path, fetch_model):
    if fetch_model and not all((model_path / name).is_file() for name in MODEL_FILES):
        from huggingface_hub import snapshot_download

        snapshot_download(repo_id=MODEL_ID, revision=MODEL_REVISION, local_dir=model_path,
                          allow_patterns=list(MODEL_FILES), token=False)
    if not all((model_path / name).is_file() for name in MODEL_FILES):
        return {'status': 'model_unavailable', 'model': MODEL_ID, 'revision': MODEL_REVISION}
    for name, expected in MODEL_FILES.items():
        if sha256_file(model_path / name) != expected:
            raise ValueError(f'local ASR asset checksum mismatch: {name}')
    from faster_whisper import WhisperModel

    start = time.perf_counter()
    model = WhisperModel(str(model_path), device='cpu', compute_type='int8', cpu_threads=2, local_files_only=True)
    segments, info = model.transcribe(str(path), language='ur', beam_size=1, temperature=0,
                                      vad_filter=False, condition_on_previous_text=False)
    words = ' '.join(segment.text.strip() for segment in segments).strip()
    expected_text = ''.join(char for char in URDU_SAMPLE if char.isalnum())
    actual_text = ''.join(char for char in words if char.isalnum())
    return dict(status='inference_executed', model=MODEL_ID, revision=MODEL_REVISION,
                model_sha256=sha256_file(model_path / 'model.bin'), model_bytes=(model_path / 'model.bin').stat().st_size,
                device='cpu', compute_type='int8', language=info.language, transcript=words,
                exact_normalized_match=actual_text == expected_text,
                seconds_with_load=round(time.perf_counter() - start, 4))


def observed(check, *args):
    try:
        return check(*args)
    except Exception as exc:
        return {'status': 'unavailable', 'error': f'{type(exc).__name__}: {exc}'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'reports/step01_environment.json')
    parser.add_argument('--asr-model', type=Path, default=DEFAULT_MODEL)
    parser.add_argument('--fetch-model', action='store_true')
    parser.add_argument('--microphone-status', default='not exercised for application input')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='fasalhaq-smoke-') as directory:
        temporary = Path(directory)
        sample = temporary / 'fictional_urdu.wav'
        package_status = imports()
        tts = observed(synthesize_sample, sample)
        speech = observed(transcribe_sample, sample, args.asr_model, args.fetch_model) if sample.exists() else {
            'status': 'inference_not_run_no_local_sample', 'model': MODEL_ID, 'revision': MODEL_REVISION,
        }
        report = dict(
            observed_at_utc=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            os=platform.platform(), python=platform.python_version(), sqlite=sqlite3.sqlite_version,
            logical_cpus=os.cpu_count(), imports=package_status, solver=observed(run_solver),
            pandas_roundtrip=observed(read_write_references, temporary), streamlit=observed(streamlit_health, temporary),
            microphone=args.microphone_status, urdu_tts=tts, urdu_asr=speech,
            audio_provenance='Fictional sentence synthesized locally; no microphone recording. Temporary WAV only.',
        )
    write_json(args.output, report)
    print(f'Wrote observed environment evidence to {args.output}')
    failed_import = any(package_status[name]['status'] != 'import_ok' for name in REQUIRED_IMPORTS)
    return 1 if failed_import or any(report[key]['status'] != 'ok' for key in ('solver', 'pandas_roundtrip', 'streamlit')) else 0


if __name__ == '__main__':
    sys.exit(main())
