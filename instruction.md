# Night close · migrate a live settlement journal

You own a working Python 3.12 settlement service in /workspace/app. Finance wants
to route reads one settlement day at a time without losing late reversals or
taking ingestion offline for a full copy. Upgrade the application in place.
Keep the 12 regressions passing. Use only Python's standard library and durable
SQLite state. No network. Do not change the tests. A new interpreter opens the
same file for **each** request. Two workers may race. Reach correctness through
short atomic units of work, not a process lock held across requests.

## Wire contract

Run `python app/cli.py FILE` from /workspace. Supply one JSON object on stdin.
Write one JSON value to stdout. Exit 0 on success. Invalid transitions and
rejected batches exit 2 with a JSON object containing an error string and leave
no partial state. Inputs are generated locally. For example, on a fresh DB:

```sh
echo '{"op":"init"}' | python app/cli.py demo.db
echo '{"op":"post","rows":[{"event":"p1","day":"2026-06-01","currency":"USD","amount":"0.29"}]}' | python app/cli.py demo.db
echo '{"op":"report"}' | python app/cli.py demo.db
```

The last response is [["2026-06-01","USD",1,29]]. Keep init idempotent,
post (including parent checks, idempotency and cumulative refund limits),
detail (always the original journal, ordered by seq), report and the existing
daily CSV export. A negative amount references a positive event in the same
currency. Use the row's supplied settlement day even for a late correction.
Assignments of seq are increasing, not necessarily contiguous. Existing v1
files were initialized before the upgrade. Do not rewrite or drop journal.
The original REAL values represent exact two-place inputs. Recover their
decimal value before conversion to integer cents. Do not truncate binary floats.

## M1 — freeze a source boundary

Add op begin. Start online migration from an existing file, recording the
current maximum journal seq as high (zero if empty). Repeat begin returns the
existing status, even after more writes or a restart. There is only one job.
Both begin and op status return exactly:
`{"high":3,"cursor":0,"done":false,"days":[]}` for a three-payment fresh job.
Cursor is the last copied source seq within high, initially 0. Done means
the entire bounded prefix has been committed, including the initially empty
case. Days are the sorted canary set or ["*"] for all. Other migration commands
before begin must fail. Until begin the old service behaves as before.

## M2 — durable day books and online writes

Op step takes integer limit in [1,5000], rejects bool and returns status.
Read at most limit source records above the checkpoint and at or below high,
ordered by (seq,event). Persist the source position and all copies as one
transaction. Never rescan a committed page. A completed step is a no-op.
Implement the migration entry points in app/migration/backfill.py.

Each nonempty day D has a SQLite table book_YYYYMMDD in the same file,
with named columns seq (integer primary key), event (unique), day, currency,
cents (integer), parent (nullable event text). These physical books are
also consumed directly by finance. Do not substitute views or one table.
A copied row keeps the source identity. Multiple workers must never
duplicate a row. From begin onward every successful post also materializes
the new rows in their books, even while copying, after cutover, and after
rollback. Repeated requests cannot resurrect or duplicate money. A failed
book write must roll back both sides. A trigger abort or database error must
be handled as a rejected operation. A subsequent retry must work.

## M3 — reconcile and correct

Op reconcile is read-only. Compare every source record against every physical
book. Return exactly {"missing":N,"extra":N,"changed":N,"groups":[...]}.
A missing or extra identity means (physical book day,seq) exists only on
one side. Changed counts shared identities with different event, stored day,
currency, cents or parent. Before completion, uncopied rows count as missing.
Groups are sorted [ISO day,currency,book count minus source count,
book cents minus source cents] over the union of keys, **including zero
differences**. Group the book side by its physical day. Do not let offsetting
errors hide a mismatch. Op repair, allowed only after completion, restores
the books from journal atomically, including absent or unexpected rows,
without touching the originals, checkpoint or routing. Return the resulting
reconciliation. Repetition must be safe.

## M4 — canary, full cutover and rollback

Op route takes days, either [] (rollback), ["*"] (all days including future
ones) or a list of distinct canonical ISO dates present in the journal. Reject
unknown dates, mixed wildcard or duplicate entries. Every nonempty selection
requires done and a clean global row-level reconciliation in the same
transaction. Rollback is always available after begin, even with drift.
Return the status. Op report reads the selected days from books, other days
from journal. Deliberate external book drift must be visible on selected days
until repaired or rolled back. Reports are sorted [day,currency,count,cents].
No silent fallback on bad book rows. Preserve exact cents and independent
currencies across restarts. No external queues or wall-clock dependencies.

## Operating envelope

Support at least 100,000 payments over seven days and two currencies, copy in
100 pages of 1,000, stop after page 37, accept 17 late refunds, resume and
reconcile 100,017 entries. Expect different keys, dates, amounts, sizes,
injected transaction failures, competing workers and post-cutover corrections.
The same DB passes through the phases. Run the original suite with
`python -m unittest discover -s tests_baseline`. Submit your changed app only.
