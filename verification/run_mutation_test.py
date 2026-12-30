"""Target one discriminating external check per independent business fault."""
from pathlib import Path
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

cases=[
 (14,'Reset the high water at a second begin',"if current(db) is None:", "if current(db) is not None:\n        db.execute('DROP TABLE rollout')\n    if current(db) is None:"),
 (15,'Omit first live writes on an empty start','if active:',"if active and current(db)['high'] > 0:"),
 (16,'Count rows instead of retaining the source key',"(last['seq'],last['event'])","(state['cursor']+len(page),last['event'])"),
 (17,'Allow a zero page','1 <= limit','0 <= limit'),
 (18,'Cut off the final bounded row','AND seq<=?', 'AND seq<?'),
 (19,'Read one extra row under contention',"state['high'],limit)","state['high'],limit+1)"),
 (20,'Commit cursor before publishing a page','publish(db,page)',"""db.execute('UPDATE rollout SET cursor=?',(page[-1]['seq'],))
        db.commit()
        db.execute('BEGIN IMMEDIATE')
        publish(db,page)"""),
 (21,'Commit journal before dual write','publish(db,fresh)',"db.commit()\n        db.execute('BEGIN IMMEDIATE')\n        publish(db,fresh)"),
 (22,'Truncate binary floats',"cents(row['amount']),row['parent'])","int(row['amount']*100),row['parent'])"),
 (23,'Ignore online credits','publish(db,fresh)',"publish(db,[r for r in fresh if r['amount']>0])"),
 (24,'Forget missing copies','missing=len(expected)','missing=0'),
 (25,'Accept cancelling cent differences','changed += 1','changed += 0'),
 (26,'Drop parent from equality','want != (event,stored,cur,n,parent)','want[:4] != (event,stored,cur,n)'),
 (27,'Drop unexpected rows','extra += 1','extra += 0'),
 (28,'Repair resets the canary selection',"source = db.execute('SELECT * FROM journal ORDER BY seq')","db.execute(\"UPDATE rollout SET days='[]'\")\n    source = db.execute('SELECT * FROM journal ORDER BY seq')"),
 (31,'Allow duplicate day selection','len(set(days)) != len(days) or ',''),
 (32,'Route all days on first canary',"if day not in days:","if not days:"),
 (34,'Rollback disables shadow writes','active = current(db) is not None',"active = current(db) is not None and current(db)['days'] != '[]'")]
logs=Path('/logs/verifier')
original=Path(os.environ['WORKSPACE'])/'app'
rel='migration/backfill.py'
source=(original/rel).read_text()
assert len(cases)==18
def execute(directory,selection,dst):
    return subprocess.run([sys.executable,'-IB','tests/test_outputs.py','--cases',selection,
        '--output',str(dst)],env=dict(os.environ,WORKSPACE=str(directory)),text=True,
        capture_output=True,timeout=120)

control=execute(original.parent,','.join(str(n) for n,*_ in cases),logs/'control')
assert control.returncode==0,control.stderr
data=[]
for i,(case,label,old,new) in enumerate(cases,1):
    assert source.count(old)==1,label
    changed=source.replace(old,new)
    ast.parse(changed)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        root.chmod(0o755)
        shutil.copytree(original,root/'app')
        (root/'app'/rel).write_text(changed)
        target=logs/f'mutations/m{i:02}'
        cp=execute(root,str(case),target)
        (target/'test.log').write_text(cp.stdout+cp.stderr)
        r=json.loads((target/'results.json').read_text())
        intercepted=cp.returncode==1 and len(r['failed'])==1 and 'AssertionError:' in cp.stderr and 'errors=' not in cp.stderr
        lines=[s for s in cp.stderr.splitlines() if 'AssertionError:' in s]
        data.append(dict(id=i,fault=label,case=case,detected=intercepted,
                         failure=r['failed'],assertion=lines[-1] if lines else '',exit=cp.returncode,
                         source_sha256=hashlib.sha256(changed.encode()).hexdigest(),
                         log=f'verification/mutations/m{i:02}/test.log'))
        print(i,case,intercepted,flush=True)
report=dict(total=len(data),detected=sum(d['detected'] for d in data),control_passed=18,
            method='Single replacement in a fresh oracle copy. Targeted check first verified green. Syntax errors, harness errors and timeouts do not count.',mutants=data)
(logs/'mutation_report.json').write_text(json.dumps(report,indent=2)+'\n')
assert len({r['source_sha256'] for r in data})==report['detected']==18
