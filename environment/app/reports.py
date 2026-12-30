"""End-of-day settlement export in integer minor units."""
from journal import cents


def aggregate(rows):
    groups = {}
    for day,currency,n in rows:
        item = groups.setdefault((day,currency),[0,0])
        item[0] += 1
        item[1] += n
    return [[*key,*groups[key]] for key in sorted(groups)]


def report(db):
    rows = db.execute('SELECT day,currency,amount FROM journal')
    return aggregate((d,c,cents(x)) for d,c,x in rows)
