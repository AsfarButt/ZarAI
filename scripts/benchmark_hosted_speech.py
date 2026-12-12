"""Consented fictional synthetic audio only; actual hosted ASR, never stored raw audio."""
from datetime import datetime,timezone
import io
import json
from pathlib import Path
from time import perf_counter
import wave
from core.voice import synthesize_urdu,parse_farmer_input,VoiceSession
from services.groq_speech import transcribe_groq
from tests.test_step02_voice import SAMPLES


def run():
    unseen=[('سات ایکڑ','area','acres','7'),('دس من','harvest','actual_kg','400'),
            ('کرایہ نو ہزار روپے','cost','cost_pkr','9000')]
    rows=[];stop=False
    for index,(text,slot,field,expected) in enumerate(SAMPLES+unseen):
        item=dict(group='original' if index<len(SAMPLES) else 'unseen',script=text,
            slot=slot,field=field,expected=expected,synthetic=True,personal_audio=False)
        if stop:
            item.update(status='not_run',reason='Stopped after provider failure; no automatic retries')
            rows.append(item);continue
        started=perf_counter();audio=synthesize_urdu(text)
        with wave.open(io.BytesIO(audio)) as wav:duration=wav.getnframes()/wav.getframerate()
        result=transcribe_groq(audio,consented=True)
        item.update(status=str(result.status),errors=list(result.errors),audio_seconds=duration,
                    elapsed_seconds=perf_counter()-started)
        if result.status=='ok':
            transcript=result.data['transcript'];parsed=parse_farmer_input(transcript,slot)
            item.update(transcript=transcript,model=result.data['model'],provider_seconds=result.data['seconds'],
                extracted=parsed.data,extraction_status=str(parsed.status),extraction_errors=list(parsed.errors),
                raw_exact_match=bool(parsed.status=='ok' and parsed.data.get(field)==expected))
            manual=VoiceSession();candidate=manual.offer(text,slot)
            recovered=manual.confirm(candidate.data['digest'],accepted=True) if candidate.data and candidate.data.get('digest') else None
            item['scripted_manual_correction_confirmed']=bool(recovered and recovered.status=='ok' and manual.values[slot][field]==expected)
        else:stop=True
        rows.append(item)
    original=rows[:len(SAMPLES)];new=rows[len(SAMPLES):]
    report=dict(at_utc=datetime.now(timezone.utc).isoformat(),post_competition=True,
        provider='Groq',model='whisper-large-v3',language='ur',temperature=0,
        consent='Fictional team-generated eSpeak benchmark audio; no visitor recordings',
        original_total=len(original),original_api_success=sum(row['status']=='ok' for row in original),
        original_raw_exact=sum(row.get('raw_exact_match',False) for row in original),
        unseen_total=len(new),unseen_api_success=sum(row['status']=='ok' for row in new),
        unseen_raw_exact=sum(row.get('raw_exact_match',False) for row in new),observations=rows,
        limitations=['Synthetic eSpeak audio, not human speech or microphone evaluation.',
                    'Manual scripted correction is not raw ASR accuracy. No field usability claim.',
                    'No raw audio or credential is written to the report.'])
    Path('reports/postcompetition_groq_voice.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({key:report[key] for key in ('original_total','original_api_success','original_raw_exact','unseen_total','unseen_api_success','unseen_raw_exact')}))


if __name__=='__main__':run()
