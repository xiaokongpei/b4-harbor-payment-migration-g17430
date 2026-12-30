"""Legacy daily export for manual reconciliation. No retained copy."""
import csv
from journal import cents


def export_day(db, day, stream):
    writer = csv.writer(stream)
    writer.writerow(['event','currency','cents','parent'])
    query = 'SELECT * FROM journal WHERE day=? ORDER BY seq'
    for row in db.execute(query,(day,)):
        writer.writerow([row['event'],row['currency'],cents(row['amount']),row['parent']])
