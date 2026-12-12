"""Opt-in hosted Urdu ASR; server-side credentials and in-memory fictional audio only."""
import io
import json
import os
import time
import uuid
import wave
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
from core.contracts import Status,ToolResult
from core.data_files import ROOT
from dotenv import load_dotenv

# Server-side only: explicit deployment environment takes precedence over .env.
load_dotenv(ROOT/'.env',override=False)

ENDPOINT='https://api.groq.com/openai/v1/audio/transcriptions'
MODELS={'whisper-large-v3','whisper-large-v3-turbo'}


def preprocess(audio):
    import av
    import numpy as np
    if not isinstance(audio,bytes) or not audio or len(audio)>5_000_000:raise ValueError('Use a short recording of at most15 seconds.')
    converter=av.AudioResampler(format='s16',layout='mono',rate=16000)
    frames=[];duration=0
    with av.open(io.BytesIO(audio)) as source:
        for frame in source.decode(audio=0):
            duration+=frame.samples/frame.sample_rate
            if duration>15:raise ValueError('Recording exceeds15 seconds.')
            frames.extend(item.to_ndarray().flatten() for item in converter.resample(frame))
        frames.extend(item.to_ndarray().flatten() for item in converter.resample(None))
    if not frames:raise ValueError('Recording has no audio.')
    pcm=np.concatenate(frames).astype('<i2')
    if not np.any(pcm):raise ValueError('Recording is silent.')
    output=io.BytesIO()
    with wave.open(output,'wb') as target:
        target.setnchannels(1);target.setsampwidth(2);target.setframerate(16000);target.writeframes(pcm.tobytes())
    return output.getvalue(),duration


def transcribe_groq(audio,*,consented=False):
    def result(status,data=None,message=None):
        return ToolResult(status,'groq-asr-v1',data=data,errors=(message,) if message else ())
    if consented is not True:return result(Status.BLOCKED,message='Confirm fictional, consented team audio before hosted upload. Visitor audio must stay local.')
    key=os.environ.get('GROQ_API_KEY')
    if not key:return result(Status.NEEDS_INPUT,message='GROQ_API_KEY is unavailable on the server. Use local or manual entry.')
    model=os.environ.get('GROQ_WHISPER_MODEL','whisper-large-v3')
    if model not in MODELS:return result(Status.NEEDS_INPUT,message='Unsupported hosted speech model configuration.')
    language=os.environ.get('GROQ_SPEECH_LANGUAGE','ur').strip().lower()
    if language!='ur':return result(Status.NEEDS_INPUT,message='This speech workflow requires Urdu (GROQ_SPEECH_LANGUAGE=ur).')
    started=time.perf_counter()
    try:
        wav,duration=preprocess(audio)
        boundary='zarai-'+uuid.uuid4().hex
        parts=[]
        for name,value in {'model':model,'language':language,'temperature':'0','response_format':'json'}.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="fictional-team.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()+wav+b'\r\n')
        body=b''.join(parts)+f'--{boundary}--\r\n'.encode()
        request=Request(ENDPOINT,data=body,headers={'Authorization':'Bearer '+key,
            'Content-Type':'multipart/form-data; boundary='+boundary,
            'User-Agent':'ZarAI/1.0 (Groq speech client)','Accept':'application/json'},method='POST')
        with urlopen(request,timeout=6) as reply:payload=json.loads(reply.read(1_000_000))
        text=payload.get('text')
        if not isinstance(text,str) or not text.strip():raise ValueError('No transcription returned; use manual entry.')
        return result(Status.OK,dict(transcript=text.strip(),provider='Groq',model=model,language='ur',
            seconds=time.perf_counter()-started,duration_seconds=duration,confirmation_required=True))
    except HTTPError as error:
        message={429:'Hosted speech rate limit reached. Use local/manual input; no automatic retry.',401:'Hosted speech credential rejected. Use local/manual input.',403:'Hosted speech is not permitted for this credential.'}.get(error.code,'Hosted speech service rejected the request. Use local/manual input.')
        return result(Status.NEEDS_INPUT,message=message)
    except (URLError,TimeoutError,OSError):return result(Status.NEEDS_INPUT,message='Hosted speech network failure or timeout. Use local/manual input.')
    except Exception:return result(Status.NEEDS_INPUT,message='Audio decoding or hosted transcription failed. Correct manually or retry a short fictional recording.')
