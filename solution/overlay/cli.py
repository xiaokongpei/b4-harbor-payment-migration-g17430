"""One JSON request per process. Each invocation reopens the database."""
import json
import sqlite3
import sys

import journal
from migration import backfill
from store import atomic, connection, init_db


def dispatch(db, req):
    op = req['op']
    if op == 'init':
        init_db(db)
        return {'ok':True}
    with atomic(db):
        if op == 'post':
            return backfill.post(db, req['rows'])
        if op == 'report':
            return backfill.report(db)
        if op == 'detail':
            return [dict(row) for row in db.execute('SELECT * FROM journal ORDER BY seq')]
        return backfill.dispatch(db, req)


if __name__ == '__main__':
    try:
        with connection(sys.argv[1]) as db:
            print(json.dumps(dispatch(db,json.load(sys.stdin)),sort_keys=True))
    except (ValueError, TypeError, KeyError, sqlite3.Error) as exc:
        print(json.dumps({'error':str(exc)}))
        sys.exit(2)
