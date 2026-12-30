"""Run a second implementation through the entire public protocol after identifier changes."""
import ast
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

app=Path(os.environ['WORKSPACE'])/'app'
out=Path('/logs/verifier')
# No private judge input in the starter. Scope is syntactic, not a proof about arbitrary code.
def audit_tree(paths,prohibited):
    seen=[]
    found=[]
    for f in paths:
        tree=ast.parse(f.read_text())
        seen.append(f.name)
        for n in ast.walk(tree):
            texts=[]
            if isinstance(n,ast.ImportFrom):texts.append(n.module or '')
            if isinstance(n,ast.alias):texts.append(n.name)
            if isinstance(n,ast.Name):texts.append(n.id)
            if isinstance(n,ast.Constant) and isinstance(n.value,str):texts.append(n.value)
            for text in texts:
                if any(token in text for token in prohibited):found.append([f.name,n.lineno])
    return dict(files=seen,hits=found)

# Check public verifier does not import solution code or tie scoring to private identifiers.
forbidden=['migration.backfill','solution/','/solution','overlay/','current(db)','select_days','publish(db','rollout']
checks=audit_tree([Path('tests/test_outputs.py')],forbidden)
assert not checks['hits']
# A real alternative: exact rational rounding, not Decimal conversion; reverse day publication.
jp=app/'journal.py'
jp.write_text(jp.read_text().replace('from decimal import Decimal','from fractions import Fraction')
              .replace('int(Decimal(str(value)) * 100)','round(Fraction(str(value)) * 100)'))
bp=app/'migration/backfill.py'
bp.write_text(bp.read_text().replace('in grouped.items():','in sorted(grouped.items(), reverse=True):'))
trees={p:ast.parse(p.read_text()) for p in sorted(app.rglob('*.py'))}
nodes=[n for tree in trees.values() for n in ast.walk(tree)]
funcs={n.name for n in nodes if isinstance(n,ast.FunctionDef)}
params={n.arg for n in nodes if isinstance(n,ast.arg)}
mods={n.asname or n.name for n in nodes if isinstance(n,ast.alias)}-funcs
locals_={n.id for n in nodes if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store)}-funcs-params-mods
types=dict(function=funcs,parameter=params,module_alias=mods,local=locals_)
names={key:'private_'+kind+'_'+str(i) for kind,group in types.items() for i,key in enumerate(sorted(group))}
assert all(types.values()) and len(names)==sum(map(len,types.values()))
def name(k):return names.get(k,k)
class Rewrite(ast.NodeTransformer):
    def visit_FunctionDef(self,n):
        n.name=name(n.name)
        return self.generic_visit(n)
    def visit_arg(self,n):
        n.arg=name(n.arg)
        return self.generic_visit(n)
    def visit_Name(self,n):
        n.id=name(n.id)
        return n
    def visit_Attribute(self,n):
        if isinstance(n.value,ast.Name) and n.value.id in {'journal','reports','backfill','store'}:
            n.attr=name(n.attr)
        return self.generic_visit(n)
    def visit_Import(self,n):
        for alias in n.names:alias.asname=name(alias.asname or alias.name)
        return n
    def visit_ImportFrom(self,n):
        for alias in n.names:
            key=alias.asname or alias.name
            if n.module in {'journal','reports','store'}:alias.name=name(alias.name)
            alias.asname=name(key)
        return n

hashes={}
for p,tree in trees.items():
    text=ast.unparse(Rewrite().visit(tree))+'\n'
    parsed=ast.parse(text)
    for n in ast.walk(parsed):
        if isinstance(n,ast.Name):assert n.id not in names
        if isinstance(n,ast.arg):assert n.arg not in names
        if isinstance(n,ast.FunctionDef):assert n.name not in names
    p.write_text(text)
    hashes[str(p.relative_to(app))]=hashlib.sha256(text.encode()).hexdigest()

def run(tag,seed,cases):
    folder=out/tag
    proc=subprocess.run([sys.executable,'-IB','tests/test_outputs.py','--output',str(folder),'--cases',cases],
        text=True,capture_output=True,env=dict(os.environ,BOOK_SEED=str(seed)),timeout=240)
    (folder/'run.log').write_text(proc.stdout+proc.stderr)
    r=json.loads((folder/'results.json').read_text())
    print(tag,proc.returncode,r['passed'],r['failed'][:5],proc.stderr[-420:],flush=True)
    return dict(seed=seed,exit=proc.returncode,passed=r['passed'],total=r['total'],failed=r['failed'])

alternative=run('renamed',995713,'1-36')
assert alternative['exit']==0 and alternative['passed']==36
# Deliberately fixed report, cannot use hidden keys or adapt to the changed seed.
path=app/'cli.py'
path.write_text("import json,sys\njson.load(sys.stdin)\nprint(json.dumps({'ok':True}))\n")
canned=run('constant',182329,'1,14,25,35')
assert canned['exit']==1 and canned['passed']==0
(out/'anti.json').write_text(json.dumps(dict(verifier_ast=checks,
    renamed={k:len(v) for k,v in types.items()},alternative=alternative,hardcoded=canned,
    file_sha256=hashes),indent=2)+'\n')
