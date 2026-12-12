"""Re-execute the existing ten synthetic speech probes without altering prior evidence."""
import json
from pathlib import Path
import tests.test_step02_voice as benchmark
from core.voice import synthesize_urdu
import io
import wave
OUTPUT=Path('reports/step05_voice.json')
PHASE='05'


def save_phase_evidence(_old_path, report):
    report['phase']=PHASE
    report['sample_mapping']='Adapted ten existing slot-level probes; not a verbatim U01-U10 live human script.'
    report['corrective_history']=['Existing cached model reused; no retraining, downloads or raw audio files.']
    report['reproduction_commands']=[f'python -m scripts.qa_voice --output "{OUTPUT.as_posix()}" --phase {PHASE}']
    dynamic='حساب کا فرق 48120 روپے ہے۔ بات چیت کا حوالہ 3501 روپے فی من ہے۔ یہ تخمینہ ہے۔'
    audio=synthesize_urdu(dynamic)
    with wave.open(io.BytesIO(audio)) as wav:
        report['extra_dynamic_output']={'text':dynamic,'audio_bytes':len(audio),'seconds':wav.getnframes()/wav.getframerate(),
            'listening_verified':False,'includes_required_numeric_strings':all(value in dynamic for value in ('48120','3501'))}
    OUTPUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=OUTPUT)
    parser.add_argument('--phase',default=PHASE)
    options=parser.parse_args();OUTPUT=options.output;PHASE=options.phase
    benchmark.write_json=save_phase_evidence
    benchmark.write_benchmark()
