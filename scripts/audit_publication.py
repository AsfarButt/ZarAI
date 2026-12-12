"""Check tracked/publication files and reachable Git history without exposing secret values."""
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PATTERNS={
    'groq_key':re.compile(rb'gsk_[A-Za-z0-9]{30,}'),
    'github_token':re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{60,})'),
    'aws_access_key':re.compile(rb'AKIA[A-Z0-9]{16}'),
    'private_key':re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
}
FORBIDDEN={'.sqlite','.sqlite3','.db','.wav','.mp3','.safetensors','.pkl','.joblib','.pem','.key'}


def main():
    names=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=ROOT).decode().split('\0')
    findings=[];files=0
    for name in filter(None,names):
        path=Path(name)
        if path.name.startswith('.env') or path.suffix.lower() in FORBIDDEN or path.parts[0]=='.venv':
            findings.append({'path':name,'kind':'excluded_private_artifact'})
        content=(ROOT/path).read_bytes();files+=1
        for label,pattern in PATTERNS.items():
            if pattern.search(content):findings.append({'path':name,'kind':label})
    objects=subprocess.check_output(['git','rev-list','--objects','--all'],cwd=ROOT).decode().splitlines()
    process=subprocess.Popen(['git','cat-file','--batch'],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    blobs=0
    try:
        for item in objects:
            sha=item.split(' ',1)[0]
            process.stdin.write((sha+'\n').encode());process.stdin.flush()
            header=process.stdout.readline().split()
            if len(header)!=3:raise RuntimeError('Unable to inspect Git object')
            content=process.stdout.read(int(header[2]));process.stdout.read(1)
            if header[1]!=b'blob':continue
            blobs+=1
            for label,pattern in PATTERNS.items():
                if pattern.search(content):findings.append({'object':sha,'kind':label})
    finally:
        process.stdin.close();process.wait(timeout=10)
    env_ignored=subprocess.run(['git','check-ignore','--quiet','.env'],cwd=ROOT).returncode==0
    env_untracked=subprocess.run(['git','ls-files','--error-unmatch','.env'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode!=0
    report=dict(files_scanned=files,history_blobs_scanned=blobs,env_ignored=env_ignored,env_untracked=env_untracked,
        findings=findings,passed=not findings and env_ignored and env_untracked,
        scope='Known credential patterns/private artifact extensions; not proof that every possible secret or sensitive datum is absent.')
    print(json.dumps(report,indent=2))
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
