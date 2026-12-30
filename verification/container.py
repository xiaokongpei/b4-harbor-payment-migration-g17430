"""Run a clean image per mode. Stream a root-private test kit and return logs only."""
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MODES=('empty','oracle','partial','mutants','audit','checkpoints','trial')
if len(sys.argv)!=2 or sys.argv[1] not in MODES:
    raise SystemExit('choose '+', '.join(MODES))
mode=sys.argv[1]
files=['tests/test.sh','tests/test_outputs.py','verification/session.py']
if mode not in ('empty','trial'):
    files+=['solution/solve.sh','solution/overlay/cli.py','solution/overlay/migration/backfill.py']
if mode=='mutants':files+=['verification/run_mutation_test.py']
if mode=='checkpoints':files+=['milestones/checkpoints.py']+[f'milestones/check_m{i}.py' for i in (1,2,3,4)]
if mode=='audit':files+=['verification/anti.py']
if mode=='trial':files+=['audit/trial_candidate.txt']
if mode=='audit' and not os.getenv('GENERATE_EVIDENCE'):
    subprocess.run([sys.executable,'-B',str(ROOT/'verification/verify_audit_and_licenses.py')],check=True)
buf=io.BytesIO()
with tarfile.open(mode='w',fileobj=buf) as t:
    for key in files:
        p=ROOT/key
        assert p.is_file() and not p.is_symlink()
        t.add(p,arcname=key,recursive=False)
script="""umask 022
mkdir -m 700 /judge
tar --no-same-owner -xf - -C /judge
cd /judge
mkdir -p /logs/verifier
python3 -B verification/session.py "$1" >&2
tar -cf - -C /logs/verifier .
"""
cmd=['docker','run','--rm','--network=none','--cpus=2','--memory=512m','--pids-limit=80',
     '--security-opt=no-new-privileges','--cap-drop=ALL','--cap-add=CHOWN','--cap-add=SETUID',
     '--cap-add=SETGID','--cap-add=DAC_OVERRIDE','-i',os.getenv('LEDGER_IMAGE','harbor-17430'),
     'sh','-ec',script,'check',mode]
proc=subprocess.run(cmd,input=buf.getvalue(),stdout=subprocess.PIPE,timeout=900)
if proc.returncode:raise SystemExit(proc.returncode)
out=ROOT/'.local'/mode
out.mkdir(exist_ok=True,parents=True)
with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as archive:
    for member in archive:
        if member.isdir():continue
        dest=Path(member.name)
        if not member.isfile() or dest.is_absolute() or '..' in dest.parts or member.size>20_000_000:
            raise ValueError('unexpected log entry')
        target=out/dest
        if not target.resolve().is_relative_to(out.resolve()):raise ValueError('log path')
        target.parent.mkdir(exist_ok=True,parents=True)
        target.write_bytes(archive.extractfile(member).read())
print((out/'summary.json').read_text())
