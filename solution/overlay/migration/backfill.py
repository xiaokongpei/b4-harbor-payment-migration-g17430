"""Legacy daily export for manual reconciliation. No retained copy."""
import csv
from journal import cents


def export_day(db, day, stream):
    writer = csv.writer(stream)
    writer.writerow(['event','currency','cents','parent'])
    query = 'SELECT * FROM journal WHERE day=? ORDER BY seq'
    for row in db.execute(query,(day,)):
        writer.writerow([row['event'],row['currency'],cents(row['amount']),row['parent']])


# Writers and migration commands enter through the same request transaction.
# The journal is authoritative even after a full read switch.
import json
import re
from collections import defaultdict
from datetime import date

import journal
import reports


def current(db):
    existing = db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='rollout'").fetchone()
    return db.execute('SELECT * FROM rollout WHERE id=1').fetchone() if existing else None


def boundary(db):
    return db.execute('SELECT coalesce(max(seq),0) FROM journal').fetchone()[0]


def start(db):
    if current(db) is None:
        db.execute("""CREATE TABLE rollout(
            id INTEGER PRIMARY KEY CHECK(id=1), high INTEGER NOT NULL, cursor INTEGER NOT NULL,
            event TEXT NOT NULL, days TEXT NOT NULL)""")
        db.execute("INSERT INTO rollout VALUES(1,?,0,'','[]')",(boundary(db),))
    return status(db)


def status(db):
    state = current(db)
    if state is None:
        raise ValueError('migration not started')
    return dict(high=state['high'], cursor=state['cursor'],
                done=state['cursor'] == state['high'], days=json.loads(state['days']))


def table(day):
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError('not a canonical day')
    return 'book_' + day.replace('-','')


def books(db):
    names = db.execute("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name")
    for name, in names:
        if re.fullmatch(r'book_[0-9]{8}',name):
            yield date.fromisoformat(name[5:]).isoformat(), name


def entry(row):
    return (row['seq'],row['event'],row['day'],row['currency'],cents(row['amount']),row['parent'])


def publish(db, rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[table(row['day'])].append(entry(row))
    for name, batch in grouped.items():
        db.execute(f"""CREATE TABLE IF NOT EXISTS {name}(
            seq INTEGER PRIMARY KEY, event TEXT UNIQUE NOT NULL, day TEXT NOT NULL,
            currency TEXT NOT NULL, cents INTEGER NOT NULL, parent TEXT) STRICT""")
        db.executemany(f'INSERT INTO {name} VALUES (?,?,?,?,?,?)',batch)


def post(db, rows):
    active = current(db) is not None
    prev = boundary(db) if active else 0
    result = journal.post(db,rows)
    if active:
        fresh = db.execute('SELECT * FROM journal WHERE seq>? ORDER BY seq',(prev,))
        publish(db,fresh)
    return result


def advance(db, limit):
    if type(limit) is not int or not 1 <= limit <= 5000:
        raise ValueError('page size')
    state = current(db)
    page = db.execute("""SELECT * FROM journal WHERE (seq,event) > (?,?) AND seq<=?
                        ORDER BY seq,event LIMIT ?""",
                      (state['cursor'],state['event'],state['high'],limit)).fetchall()
    if page:
        publish(db,page)
        last = page[-1]
        db.execute('UPDATE rollout SET cursor=?,event=?',(last['seq'],last['event']))
    return status(db)


def compare(db):
    # One map keyed by physical identity. A cross-day move creates two exceptions.
    expected = {}
    deltas = defaultdict(lambda:[0,0])
    for row in db.execute('SELECT * FROM journal'):
        seq,event,day,cur,n,parent = entry(row)
        expected[day,seq] = event,day,cur,n,parent
        g = deltas[day,cur]
        g[0] -= 1
        g[1] -= n
    extra = changed = 0
    for day,name in books(db):
        for seq,event,stored,cur,n,parent in db.execute(
                f'SELECT seq,event,day,currency,cents,parent FROM {name}'):
            want = expected.pop((day,seq),None)
            if want is None:
                extra += 1
            elif want != (event,stored,cur,n,parent):
                changed += 1
            g = deltas[day,cur]
            g[0] += 1
            g[1] += n
    groups = [[*k,*deltas[k]] for k in sorted(deltas)]
    return dict(missing=len(expected),extra=extra,changed=changed,groups=groups)


def repair(db):
    if not status(db)['done']:
        raise ValueError('still copying')
    for _,name in list(books(db)):
        db.execute(f'DELETE FROM {name}')
    source = db.execute('SELECT * FROM journal ORDER BY seq')
    while batch := source.fetchmany(1000):
        publish(db,batch)
    return compare(db)


def select_days(db, days):
    if not isinstance(days,list) or not all(isinstance(d,str) for d in days):
        raise ValueError('invalid day selection')
    if days and days != ['*']:
        known = {r[0] for r in db.execute('SELECT DISTINCT day FROM journal')}
        if len(set(days)) != len(days) or not set(days) <= known:
            raise ValueError('unavailable day')
    if days:
        if not status(db)['done']:
            raise ValueError('still copying')
        delta = compare(db)
        if any(delta[k] for k in ('missing','changed','extra')):
            raise ValueError('books out of balance')
    db.execute('UPDATE rollout SET days=?',(json.dumps(sorted(days)),))
    return status(db)


def report(db):
    state = current(db)
    days = set(json.loads(state['days'])) if state else set()
    if not days:
        return reports.report(db)

    def lines():
        if '*' not in days:
            for day,cur,x in db.execute('SELECT day,currency,amount FROM journal'):
                if day not in days:
                    yield day,cur,cents(x)
        for day,name in books(db):
            if '*' in days or day in days:
                for cur,n in db.execute(f'SELECT currency,cents FROM {name}'):
                    yield day,cur,n
    return reports.aggregate(lines())


def dispatch(db, req):
    op = req['op']
    if op == 'begin':
        return start(db)
    snapshot = status(db)
    if op == 'status':
        return snapshot
    if op == 'step':
        return advance(db,req['limit'])
    if op == 'reconcile':
        return compare(db)
    if op == 'repair':
        return repair(db)
    if op == 'route':
        return select_days(db,req['days'])
    raise ValueError('unknown operation')
