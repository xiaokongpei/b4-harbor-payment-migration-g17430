"""Original customer-facing contract. Uses only the public process boundary."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / 'app' / 'cli.py'


def payment(event='p', amount='10.01', **extra):
    return dict(dict(event=event,day='2026-04-30',currency='USD',amount=amount),**extra)


class History(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/'ledger.db'
        self.ask('init')

    def ask(self, op, rc=0, **params):
        proc = subprocess.run([sys.executable,'-B',str(APP),str(self.path)],text=True,
                              input=json.dumps(dict(op=op,**params)),capture_output=True,timeout=30)
        self.assertEqual(proc.returncode,rc,proc.stderr)
        return json.loads(proc.stdout)

    def post(self,*rows,rc=0):
        return self.ask('post',rc,rows=rows)

    def test_empty(self):
        self.assertEqual(self.ask('report'),[])

    def test_reopen(self):
        self.post(payment())
        self.ask('init')
        self.assertEqual(self.ask('detail')[0]['seq'],1)

    def test_prices(self):
        self.post(payment('a','0.29'),payment('b','1.15'))
        self.assertEqual(self.ask('report'),[['2026-04-30','USD',2,144]])

    def test_repeat(self):
        self.assertEqual(self.post(payment(),payment()),{'inserted':1})
        self.assertEqual(self.post(payment()),{'inserted':0})

    def test_conflict(self):
        self.post(payment())
        self.assertIn('error',self.post(payment(amount='1.01'),rc=2))

    def test_refund(self):
        self.post(payment(),payment('r','-3.00',parent='p'))
        self.assertEqual(self.ask('report')[0][-1],701)

    def test_limit(self):
        self.post(payment(),payment('r','-6.00',parent='p'))
        self.post(payment('s','-4.02',parent='p'),rc=2)
        self.assertEqual(len(self.ask('detail')),2)

    def test_missing(self):
        self.post(payment('r','-3.00',parent='missing'),rc=2)

    def test_currency(self):
        self.post(payment())
        self.post(payment('r','-1.00',currency='EUR',parent='p'),rc=2)

    def test_rollback(self):
        self.post(payment(),payment('bad','1.001'),rc=2)
        self.assertEqual(self.ask('detail'),[])

    def test_calendar(self):
        self.post(payment(day='2026-02-29'),rc=2)

    def test_sorted(self):
        self.post(payment(),payment('b',currency='EUR'),payment('c',day='2026-04-01'))
        self.assertEqual(self.ask('report'),[['2026-04-01','USD',1,1001],
                                            ['2026-04-30','EUR',1,1001],
                                            ['2026-04-30','USD',1,1001]])
