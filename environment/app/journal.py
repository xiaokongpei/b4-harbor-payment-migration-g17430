"""Legacy processor feed. Values arrive as decimal strings, with two minor places."""
import re
from datetime import date
from decimal import Decimal


def cents(value):
    return int(Decimal(str(value)) * 100)


def validate(row):
    event, day, currency, amount = (row[k] for k in ('event','day','currency','amount'))
    parent = row.get('parent')
    if not isinstance(event, str) or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,64}',event):
        raise ValueError('event')
    if date.fromisoformat(day).isoformat() != day or currency not in ('USD','EUR'):
        raise ValueError('calendar or currency')
    if not isinstance(amount,str) or not re.fullmatch(r'-?(0|[1-9][0-9]{0,8})\.[0-9]{2}',amount):
        raise ValueError('amount')
    n = cents(amount)
    if not n or (parent is None) != (n > 0):
        raise ValueError('direction')
    return event,day,currency,n,parent


def post(db, rows):
    inserted = 0
    for raw in rows:
        event,day,currency,n,parent = validate(raw)
        old = db.execute('SELECT * FROM journal WHERE event=?',(event,)).fetchone()
        if old:
            if (old['day'],old['currency'],cents(old['amount']),old['parent']) != (day,currency,n,parent):
                raise ValueError('event conflict')
            continue
        if parent is not None:
            source = db.execute('SELECT * FROM journal WHERE event=?',(parent,)).fetchone()
            if not source or source['parent'] is not None or source['currency'] != currency:
                raise ValueError('unknown payment')
            returned = sum(cents(r[0]) for r in db.execute('SELECT amount FROM journal WHERE parent=?',(parent,)))
            if cents(source['amount']) + returned + n < 0:
                raise ValueError('excess refund')
        db.execute('INSERT INTO journal(event,day,currency,amount,parent) VALUES (?,?,?,?,?)',
                   (event,day,currency,n/100,parent))
        inserted += 1
    return {'inserted':inserted}
