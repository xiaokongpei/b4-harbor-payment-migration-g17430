"""Independent orchestration; executed inside the private judge directory."""
import datetime
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys

base=Path('/workspace')
logs=Path('/logs/verifier')
mode=sys.argv[1]
def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds')
start=now()
env={'WORKSPACE':str(base),'PATH':os.environ['PATH'],'TZ':'UTC','PYTHONDONTWRITEBYTECODE':'1'}
summary=dict(mode=mode,started=start,python=platform.python_version(),sqlite=sqlite3.sqlite_version,
             platform=platform.system(),architecture=platform.machine())
if mode=='audit':
    import ast
    scan={}
    for path in sorted(base.rglob('*.py')):
        tree=ast.parse(path.read_text())
        forbidden=['/solution','test_outputs','/judge','/logs/verifier','reward.txt','mutation_report','oracle_pass','/tests/','382013','995713']
        scan[str(path.relative_to(base))]=[n.lineno for n in ast.walk(tree)
            if isinstance(n,(ast.Name,ast.Constant,ast.alias,ast.ImportFrom))
            and any(k in ast.dump(n) for k in forbidden)]
    assert scan and not any(scan.values())
    (logs/'starter_ast.json').write_text(json.dumps(scan,indent=2)+'\n')
if mode not in ('empty','trial'):
    subprocess.run(['sh','solution/solve.sh'],env=env,check=True)
if mode=='partial':
    path=base/'app/migration/backfill.py'
    src=path.read_text()
    path.write_text(src[:src.index("    if op == 'reconcile':")]+"    raise ValueError('unsupported operation')\n")
if mode=='trial':
    path=base/'app/migration/backfill.py'
    path.write_text(path.read_text()+'\n'+Path('audit/trial_candidate.txt').read_text()+'\n')
    cli=base/'app/cli.py'
    cli.write_text(cli.read_text().replace("    with atomic(db):",
         "    with atomic(db):\n        from migration.backfill import handle\n        response = handle(db, req)\n        if response is not NotImplemented:\n            return response"))
if mode in ('empty','oracle','partial','trial'):
    proc=subprocess.run(['sh','tests/test.sh'],env=env,capture_output=True,text=True,timeout=760)
    reward=(logs/'reward.txt').read_text().strip()
    data=json.loads((logs/'results.json').read_text())
    summary.update(exit=proc.returncode,reward=reward,passed=data['passed'],total=data['total'])
    text=proc.stdout+proc.stderr+f'inner_exit={proc.returncode} reward={reward}\n'
    (logs/'run.log').write_text(text)
    print(text[-490:],file=sys.stderr)
    assert data['total']==36
    if mode=='oracle':
        assert (proc.returncode,reward,data['passed'])==(0,'1',36)
        regress=subprocess.run(['python','-m','unittest','discover','-s','tests_baseline','-v'],
                               cwd=base,env=env,text=True,capture_output=True,check=True)
        (logs/'baseline.log').write_text(regress.stderr)
    elif mode=='trial':
        assert (proc.returncode,reward)==((0,'1') if data['passed']==36 else (1,'0'))
    else:
        assert (proc.returncode,reward)==(1,'0') and 12<=data['passed']<36
        assert all(c['passed'] for _,c in list(sorted(data['cases'].items()))[:12])
        assert 'test_36_live_100k' in data['failed']
else:
    runner={'audit':'verification/anti.py','mutants':'verification/run_mutation_test.py',
            'checkpoints':'milestones/checkpoints.py'}[mode]
    subprocess.run([sys.executable,'-B',runner],env=env,check=True,timeout=800)
    summary.update(exit=0)
summary['ended']=now()
(logs/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
