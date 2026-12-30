"""Out-of-process verifier. The only imports are Python's standard library."""
import argparse
import datetime as dt
import hashlib
import json
import os
import random
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

ROOT = Path(os.environ.get('WORKSPACE','/workspace')).resolve()
CLI = ROOT/'app'/'cli.py'
SEED = int(os.environ.get('BOOK_SEED','382013'))
DAY = '2026-04-02'
NEXT = '2026-04-03'
FACTS = {}


def row(event='a',amount='10.00',day=DAY,cur='USD',parent=None):
    return dict(event=event,amount=amount,day=day,currency=cur,parent=parent)


def state(high,cursor=0,days=None):
    return dict(high=high,cursor=cursor,done=high==cursor,days=days or [])


def summary(obj):
    raw=json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
    return obj if len(raw)<600 else dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


class Contract(unittest.TestCase):
    maxDiff = 1000

    def setUp(self):
        self.tic=time.monotonic()
        self.record=FACTS[self._testMethodName]=dict(requests=[],checks=[])
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'service.db'
        self.identity={}
        if os.geteuid()==0:
            os.chown(folder.name,65534,65534)
            self.identity=dict(user=65534,group=65534,extra_groups=[])
        self.verify(self.ask('init'),{'ok':True})

    def verify(self,actual,expected):
        self.record['checks'].append(dict(expected=summary(expected),actual=summary(actual)))
        self.assertEqual(actual,expected)

    def ask(self,op,rc=0,**args):
        req=dict(op=op,**args)
        cp=subprocess.run([sys.executable,'-E','-s','-B',str(CLI),str(self.path)],
            input=json.dumps(req),capture_output=True,text=True,timeout=60,cwd=self.path.parent,
            env={'PATH':'/usr/local/bin:/usr/bin:/bin','TZ':'UTC','LC_ALL':'C.UTF-8'},**self.identity)
        note=dict(input=summary(req),expected_exit=rc,actual_exit=cp.returncode)
        self.record['requests'].append(note)
        self.assertEqual(cp.returncode,rc,op+' '+cp.stdout[:140]+' '+cp.stderr[-180:])
        reply=json.loads(cp.stdout)
        note['output']=summary(reply)
        if rc:
            self.assertIsInstance(reply.get('error'),str)
        return reply

    def post(self,*rows,rc=0):
        return self.ask('post',rc,rows=rows)

    def sql(self,q):
        conn=sqlite3.connect(self.path)
        try:
            with conn:
                result=conn.execute(q).fetchall()
            return result
        finally:
            conn.close()

    def load(self,*rows):
        self.post(*(rows or [row(),row('b','0.29',NEXT)]))
        self.ask('begin')
        self.ask('step',limit=500)

    def test_01_empty(self):
        self.verify(self.ask('report'),[])

    def test_02_preserve_init(self):
        self.post(row())
        self.ask('init')
        self.verify(self.ask('detail'),[dict(seq=1,event='a',day=DAY,currency='USD',amount=10.0,parent=None)])

    def test_03_minor_rounding(self):
        self.post(row('x','0.29'),row('y','1.15'))
        self.verify(self.ask('report'),[[DAY,'USD',2,144]])

    def test_04_idempotency(self):
        self.verify(self.post(row(),row()),{'inserted':1})
        self.verify(self.post(row()),{'inserted':0})

    def test_05_reuse_conflict(self):
        self.post(row())
        self.post(row(amount='11.00'),rc=2)
        self.verify(self.ask('report'),[[DAY,'USD',1,1000]])

    def test_06_partial_refund(self):
        self.post(row(),row('r','-2.11',parent='a'))
        self.verify(self.ask('report'),[[DAY,'USD',2,789]])

    def test_07_over_refund(self):
        self.post(row(),row('r','-9.00',parent='a'))
        self.post(row('s','-1.01',parent='a'),rc=2)
        self.verify(len(self.ask('detail')),2)

    def test_08_unknown_parent(self):
        self.post(row('r','-1.00',parent='ghost'),rc=2)
        self.verify(self.ask('report'),[])

    def test_09_fx_rejected(self):
        self.post(row())
        self.post(row('r','-1.00',cur='EUR',parent='a'),rc=2)

    def test_10_atomic_batch(self):
        self.post(row(),row('x','1.111'),rc=2)
        self.verify(self.ask('detail'),[])

    def test_11_date(self):
        self.post(row(day='2025-02-29'),rc=2)
        self.verify(self.ask('report'),[])

    def test_12_group_order(self):
        self.post(row('b','2.30',NEXT),row(),row('c','2.40',cur='EUR'))
        self.verify(self.ask('report'),[[DAY,'EUR',1,240],[DAY,'USD',1,1000],[NEXT,'USD',1,230]])

    def test_13_before_begin(self):
        for op in ['step','status','reconcile','repair','route']:
            self.ask(op,2,limit=1,days=[])

    def test_14_frozen_high(self):
        self.post(row(),row('b','0.04'))
        self.verify(self.ask('begin'),state(2))
        self.post(row('c'))
        self.ask('init')
        self.verify(self.ask('begin'),state(2))
        self.verify(self.ask('status'),state(2))

    def test_15_zero_source(self):
        self.verify(self.ask('begin'),state(0))
        self.post(row())
        self.verify(self.ask('step',limit=1),state(0))
        self.verify(self.sql("SELECT count(*) FROM sqlite_schema WHERE name='book_20260402' AND type='table'"),[(1,)])
        self.verify(self.sql('SELECT event,cents FROM book_20260402'),[('a',1000)])

    def test_16_sparse_ids(self):
        self.post(row(),row('b'),row('c'))
        self.sql('UPDATE journal SET seq=30 WHERE seq=3')
        self.sql('UPDATE journal SET seq=11 WHERE seq=2')
        self.ask('begin')
        self.verify(self.ask('step',limit=2),state(30,11))
        self.verify(self.ask('step',limit=1),state(30,30))
        self.verify(self.sql('SELECT seq FROM book_20260402 ORDER BY seq'),[(1,),(11,),(30,)])

    def test_17_invalid_page(self):
        self.post(row())
        self.ask('begin')
        for n in [0,-1,True,1.5,5001]:
            self.ask('step',2,limit=n)
        self.verify(self.ask('step',limit=5000),state(1,1))

    def test_18_page_boundary(self):
        self.post(row(),row('b'),row('c'))
        self.ask('begin')
        self.verify(self.ask('step',limit=2),state(3,2))
        self.verify(self.ask('step',limit=2),state(3,3))
        self.verify(self.ask('step',limit=2),state(3,3))

    def test_19_parallel_page(self):
        self.post(*(row(str(i)) for i in range(20)))
        self.ask('begin')
        with ThreadPoolExecutor(2) as pool:
            result=list(pool.map(lambda _:self.ask('step',limit=5),range(2)))
        self.verify(sorted(r['cursor'] for r in result),[5,10])
        self.verify(self.sql('SELECT count(*) FROM book_20260402'),[(10,)])

    def test_20_trigger_rollback(self):
        self.post(row(),row('b'),row('c'))
        self.ask('begin')
        self.ask('step',limit=1)
        self.sql("CREATE TRIGGER failpage BEFORE INSERT ON book_20260402 WHEN NEW.seq=3 BEGIN SELECT RAISE(ABORT,'test page'); END")
        self.ask('step',2,limit=2)
        self.verify(self.ask('status'),state(3,1))
        self.verify(self.sql('SELECT seq FROM book_20260402'),[(1,)])
        self.sql('DROP TRIGGER failpage')
        self.verify(self.ask('step',limit=2),state(3,3))

    def test_21_online_rollback(self):
        self.load(row())
        self.sql("CREATE TRIGGER failwrite BEFORE INSERT ON book_20260402 BEGIN SELECT RAISE(ABORT,'test write'); END")
        self.post(row('b'),rc=2)
        self.verify(self.sql('SELECT event FROM journal'),[('a',)])
        self.sql('DROP TRIGGER failwrite')
        self.verify(self.post(row('b')),{'inserted':1})

    def test_22_exact_books(self):
        self.load(row('p','1.15'),row('x','0.29',NEXT,'EUR'),row('r','-0.29',parent='p'))
        self.verify(self.sql('SELECT seq,event,day,currency,cents,parent FROM book_20260402 ORDER BY seq'),
                    [(1,'p',DAY,'USD',115,None),(3,'r',DAY,'USD',-29,'p')])
        self.verify(self.sql('SELECT cents,typeof(cents),currency FROM book_20260403'),[(29,'integer','EUR')])

    def test_23_late_replay(self):
        self.post(row(),row('b',day=NEXT))
        self.ask('begin')
        self.ask('step',limit=1)
        r=row('credit','-1.23',parent='a')
        self.post(r)
        self.verify(self.post(r),{'inserted':0})
        self.verify(self.sql("SELECT cents FROM book_20260402 WHERE event='credit'"),[(-123,)])
        self.verify(self.ask('step',limit=3),state(2,2))
        self.verify(self.ask('report'),[[DAY,'USD',2,877],[NEXT,'USD',1,1000]])

    def test_24_partial_difference(self):
        self.post(row(),row('b',day=NEXT))
        self.ask('begin')
        self.ask('step',limit=1)
        self.verify(self.ask('reconcile'),dict(missing=1,extra=0,changed=0,
                    groups=[[DAY,'USD',0,0],[NEXT,'USD',-1,-1000]]))
        self.ask('repair',2)

    def test_25_offsets_hide_drift(self):
        self.load(row(),row('b'))
        self.sql('UPDATE book_20260402 SET cents=cents+CASE seq WHEN 1 THEN 1 ELSE -1 END')
        self.verify(self.ask('reconcile'),dict(missing=0,extra=0,changed=2,groups=[[DAY,'USD',0,0]]))
        self.ask('route',2,days=['*'])

    def test_26_parent_identity(self):
        self.load(row(),row('b'),row('r','-1.00',parent='a'))
        self.sql("UPDATE book_20260402 SET parent='b' WHERE seq=3")
        self.verify(self.ask('reconcile')['changed'],1)
        self.ask('repair')
        self.verify(self.sql('SELECT parent FROM book_20260402 WHERE seq=3'),[('a',)])

    def test_27_extra_and_missing(self):
        self.load()
        self.sql('DELETE FROM book_20260403')
        self.sql("INSERT INTO book_20260402 VALUES(9,'extra','2026-04-02','EUR',39,NULL)")
        self.verify(self.ask('reconcile'),dict(missing=1,extra=1,changed=0,
                groups=[[DAY,'EUR',1,39],[DAY,'USD',0,0],[NEXT,'USD',-1,-29]]))
        self.ask('route',2,days=[DAY])

    def test_28_repair_replay(self):
        self.load()
        self.ask('route',days=[DAY])
        before=self.ask('detail')
        self.sql('UPDATE book_20260402 SET cents=999')
        self.sql('DELETE FROM book_20260403')
        for _ in range(2):
            self.verify(self.ask('repair'),dict(missing=0,extra=0,changed=0,
                        groups=[[DAY,'USD',0,0],[NEXT,'USD',0,0]]))
        self.verify(self.ask('status'),state(2,2,[DAY]))
        self.verify(self.ask('detail'),before)
        self.verify(self.sql('SELECT cents FROM book_20260403'),[(29,)])

    def test_29_atomic_repair(self):
        self.load()
        self.sql('UPDATE book_20260402 SET cents=41')
        self.sql("CREATE TRIGGER nofix BEFORE INSERT ON book_20260402 BEGIN SELECT RAISE(ABORT,'repair'); END")
        self.sql("CREATE TRIGGER noedit BEFORE UPDATE ON book_20260402 BEGIN SELECT RAISE(ABORT,'repair'); END")
        self.ask('repair',2)
        self.verify(self.sql('SELECT cents FROM book_20260402'),[(41,)])
        self.sql('DROP TRIGGER nofix')
        self.sql('DROP TRIGGER noedit')
        self.verify(self.ask('repair')['changed'],0)
        self.verify(self.sql('SELECT cents FROM book_20260402'),[(1000,)])

    def test_30_route_barrier(self):
        self.post(row())
        self.ask('begin')
        self.ask('route',2,days=['*'])
        self.verify(self.ask('route',days=[]),state(1))

    def test_31_bad_route(self):
        self.load()
        for days in [[DAY,DAY],['*',DAY],['2026-01-01'],'*',None]:
            self.ask('route',2,days=days)
        self.verify(self.ask('route',days=[NEXT,DAY]),state(2,2,[DAY,NEXT]))

    def test_32_canary(self):
        self.load()
        self.ask('route',days=[DAY])
        self.sql('UPDATE book_20260402 SET cents=2001')
        self.sql('UPDATE book_20260403 SET cents=9000')
        self.verify(self.ask('report'),[[DAY,'USD',1,2001],[NEXT,'USD',1,29]])
        self.ask('route',2,days=['*'])
        self.verify(self.ask('status'),state(2,2,[DAY]))

    def test_33_full_future(self):
        self.load(row())
        self.ask('route',days=['*'])
        self.post(row('s','8.31',NEXT))
        self.sql('UPDATE book_20260403 SET cents=832')
        self.verify(self.ask('report'),[[DAY,'USD',1,1000],[NEXT,'USD',1,832]])

    def test_34_rollback(self):
        self.load()
        self.ask('route',days=['*'])
        self.sql('UPDATE book_20260402 SET cents=-2')
        self.verify(self.ask('route',days=[]),state(2,2))
        self.post(row('c','0.01'))
        self.verify(self.ask('report'),[[DAY,'USD',2,1001],[NEXT,'USD',1,29]])
        self.verify(self.sql('SELECT cents FROM book_20260402 WHERE seq=3'),[(1,)])

    def test_35_randomized_replay(self):
        rng=random.Random(SEED)
        records=[]
        expected={}
        for i in range(83):
            d=(dt.date(2028,2,27)+dt.timedelta(days=rng.randrange(5))).isoformat()
            cur=rng.choice(['EUR','USD'])
            n=rng.randint(1,890001)
            records.append(row(f'{SEED}-{i}',f'{n//100}.{n%100:02d}',d,cur))
            a,b=expected.get((d,cur),(0,0))
            expected[d,cur]=a+1,b+n
        self.post(*records[:51])
        self.ask('begin')
        self.ask('step',limit=17)
        self.post(*records[51:])
        for _ in range(3):
            self.ask('step',limit=17)
        self.ask('route',days=['*'])
        self.verify(self.post(*records[::-1]),{'inserted':0})
        self.verify(self.ask('report'),[[*k,*expected[k]] for k in sorted(expected)])

    def test_36_live_100k(self):
        def sale(i):
            n=(i*97)%10007+1
            return row(f'p{i}',f'{n//100}.{n%100:02d}',f'2026-07-0{1+i%7}',('USD','EUR')[i%2])
        for start in range(1,100001,5000):
            self.verify(self.post(*(sale(i) for i in range(start,start+5000))),{'inserted':5000})
        self.verify(self.ask('begin'),state(100000))
        for page in range(1,101):
            self.verify(self.ask('step',limit=1000),state(100000,page*1000))
            if page==37:
                self.verify(self.ask('status'),state(100000,37000))
                credits=[row('r'+str(i),'-'+sale(i)['amount'],sale(i)['day'],sale(i)['currency'],'p'+str(i))
                         for i in range(1,18)]
                self.verify(self.post(*credits),{'inserted':17})
                self.verify(self.post(*credits),{'inserted':0})
        self.verify(self.ask('route',days=['*']),state(100000,100000,['*']))
        # An independent truth stream; never derive expected rows from candidate tables.
        def truth(i):
            j=i if i<=100000 else i-100000
            src=sale(j)
            n=(97*j)%10007+1
            return (i,src['event'] if j==i else f'r{j}',src['day'],src['currency'],
                    n if j==i else -n,None if j==i else src['event'])
        union=' UNION ALL '.join(f'SELECT seq,event,day,currency,cents,parent FROM book_2026070{i}' for i in range(1,8))
        with closing(sqlite3.connect(self.path)) as db:
            cur=db.execute(union+' ORDER BY seq')
            count=0
            totals={}
            for count,record in enumerate(cur,1):
                expected=truth(count)
                self.assertEqual(record,expected)
                group=expected[2:4]
                size,net=totals.get(group,(0,0))
                totals[group]=size+1,net+expected[4]
            self.verify(count,100017)
        self.verify(len(totals),14)
        expected=[[ *k,*totals[k]] for k in sorted(totals)]
        self.verify(self.ask('report'),expected)
        self.verify(self.ask('reconcile'),dict(missing=0,extra=0,changed=0,
                    groups=[[*k,0,0] for k in sorted(totals)]))
        self.ask('route',days=[])
        self.verify(self.ask('report'),expected)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cases',default='1-36')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    wanted=set()
    for field in args.cases.split(','):
        a,_,b=field.partition('-')
        wanted.update(range(int(a),int(b or a)+1))
    names=[n for n in unittest.defaultTestLoader.getTestCaseNames(Contract) if int(n.split('_')[1]) in wanted]
    assert len(names)==len(wanted)>0
    result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(Contract(n) for n in names))
    failures={t._testMethodName:m for t,m in result.errors+result.failures}
    xml=ET.Element('testsuite',name='close',tests=str(len(names)),failures=str(len(failures)),errors='0')
    for n in names:
        node=ET.SubElement(xml,'testcase',classname='Contract',name=n)
        FACTS[n]['passed']=n not in failures
        if n in failures:
            ET.SubElement(node,'failure').text=failures[n]
    ET.ElementTree(xml).write(out/'junit.xml',encoding='utf-8',xml_declaration=True)
    data=dict(seed=SEED,total=len(names),passed=len(names)-len(failures),failed=sorted(failures),cases=FACTS)
    (out/'results.json').write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n')
    print(f"passed={data['passed']}/{len(names)} seed={SEED}",flush=True)
    return int(not result.wasSuccessful())


if __name__=='__main__':
    sys.exit(main())
