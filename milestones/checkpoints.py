"""Measure executable checkpoint runs; no model is called by this runner."""
from pathlib import Path
import os,subprocess,sys,json,time,datetime
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds')
logs=Path('/logs/verifier')
records=[]
for i in range(1,5):
    stage=f'M{i}'
    t0=now()
    clock=time.monotonic()
    name=f'milestones/check_m{i}.py'
    p=subprocess.run([sys.executable,'-B',name],env=dict(os.environ,CHECKPOINT_DIR=str(logs)),capture_output=True,text=True,timeout=200)
    elapsed=time.monotonic()-clock
    t1=now()
    report=json.loads((logs/stage/'results.json').read_text())
    (logs/stage/'run.log').write_text(p.stdout+p.stderr)
    records.append(dict(stage=stage,command=name,start_utc=t0,end_utc=t1,
        elapsed_seconds=round(elapsed,3),subprocess_wait_seconds=round(elapsed,3),intentional_wait_seconds=0,
        tokens=0,exit=p.returncode,passed=report['passed'],total=report['total']))
    print(stage,p.returncode,report['passed'],flush=True)
    assert p.returncode==0 and report['passed']==report['total']
(logs/'telemetry_log.json').write_text(json.dumps(dict(
    scope='Sequential automated checkpoint runs. Wait is the measured blocking interval until child exit, included in elapsed time. No model tokens in test processes. Separate timed model trace in audit/model_trial_trace.json.',
    checkpoints=records),indent=2)+'\n')
