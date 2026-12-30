"""Offline evidence and integrity checks. No application imports or network."""
from pathlib import Path
from datetime import datetime
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET

if not __debug__:raise SystemExit('Run without Python optimization')
root=Path(__file__).resolve().parents[1]
def load(rel):return json.loads((root/rel).read_bytes())
def digest(rel):return hashlib.sha256((root/rel).read_bytes()).hexdigest()
def interval(x):
    dt=(datetime.fromisoformat(x['end_utc'])-datetime.fromisoformat(x['start_utc'])).total_seconds()
    assert dt>0 and abs(dt-x['elapsed_seconds'])<0.02

sums=(root/'verification/sha256sums.txt').read_text().splitlines()
files={}
for item in sums:
    checksum,path=item.split('  ',1)
    assert path not in files and (root/path).resolve().is_relative_to(root)
    assert digest(path)==checksum,path
    files[path]=checksum
exempt={'.gitignore','verification/sha256sums.txt'}
manifest=load('third_party_licenses.json')
assert set(manifest['files'])==set(files)|exempt
assert manifest['file_count']==len(files)+2
assert all(entry['source'].startswith('https://') and entry['license'] and entry['version'] for entry in manifest['dependencies'])
assert all(ref in manifest['origins'] for ref in manifest['files'].values())
assert len(set(files)&exempt)==0
for f in set(files)|exempt:
    assert ('ki'+'lled') not in (root/f).read_text().lower(),f
summaries=load('verification/runs.json')
for mode,count,value in (('empty',13,0),('oracle',36,1),('partial',23,0),('trial',0,0)):
    s=summaries[mode]
    assert (s['passed'],s['total'],s['reward'],s['exit'])==(count,36,str(value),1-value)
data=load('verification/results.json')
assert data['passed']==36 and not data['failed'] and len(data['cases'])==36
assert all(c['passed'] for c in data['cases'].values())
assert len(ET.parse(root/'verification/junit_oracle.xml').findall('testcase'))==36
mut=load('verification/mutation_report.json')
assert mut['detected']==mut['total']==mut['control_passed']==len(mut['mutants'])==18
for i in mut['mutants']:
    assert i['detected'] and i['exit']==1 and 'AssertionError:' in (root/i['log']).read_text()
dag=load('milestones/dag.json')
times=load('milestones/telemetry_log.json')['checkpoints']
assert len(dag['nodes'])==len(times)==4
for i,(node,record,count) in enumerate(zip(dag['nodes'],times,[15,8,6,7]),1):
    assert node['id']==record['stage']==f'M{i}' and node['checkpoint'] in files
    assert node['depends_on']==([f'M{i-1}'] if i>1 else [])
    assert record['exit']==0 and record['passed']==record['total']==count
    interval(record)
trace=load('audit/model_trial_trace.json')
interval(trace)
assert trace['prompt_sha256']==digest('audit/trial_prompt.txt')
assert trace['raw_response_sha256']==digest('audit/trial_output.txt')
assert trace['tokens']['runtime_total']==trace['tokens']['input']+trace['tokens']['decode_evaluations']
assert trace['grading']==summaries['trial']
anti=load('audit/anti.json')
assert not any(load('audit/starter_ast.json').values()) and not anti['verifier_ast']['hits']
assert anti['alternative']['passed']==36 and len(anti['renamed'])==4 and anti['hardcoded']['passed']==0
if '--replayed' in sys.argv:
    for mode in ('empty','partial','oracle','trial'):
        rerun=load(f'.local/{mode}/summary.json')
        assert all(rerun[k]==summaries[mode][k] for k in ['exit','reward','passed','total'])
    assert load('.local/mutants/mutation_report.json')['detected']==18
    assert load('.local/audit/anti.json')['alternative']['passed']==36
    assert sum(x['passed'] for x in load('.local/checkpoints/telemetry_log.json')['checkpoints'])==36
print(f"integrity={len(files)}/{len(files)} files={len(files)+2} exemptions=2 oracle=36/36 mutations=18/18 gates=4/4 audit=ok")
