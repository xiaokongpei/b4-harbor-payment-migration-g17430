# Release gates

A checkpoint is a reproducible test slice. A passing slice alone does not
certify preceding stages. The four use the same program build, independent
scratch files per scenario, and one uninterrupted logical history across
multiple process restarts inside the end-to-end case. No sleeping or simulated
work is included.

| Gate | Dependency and state | Required evidence | Cases |
|---|---|---|---|
| M1 | Existing journal plus original payment/refund history | Preserve the old API. Freeze the maximum key, survive a second init, mirror the first live row even from an empty prefix. | 01–15 |
| M2 | M1's boundary and immutable source identities | Retain gaps in source keys, enforce page bounds, serialize workers, roll back a page and a failed live post, preserve signs, parents and cents. | 16–23 |
| M3 | M2's two representations | Count missing and extra identities, detect offsetting differences, restore a damaged copy without changing source or routing. | 24–29 |
| M4 | M3's clean reconciliation plus preserved source reader | Enforce a global gate, prove canary isolation and future coverage, roll back with drift, replay held-out data and the 100,017-row history. | 30–36 |

## Reproduce

Run `bash verification/check.sh checkpoints` after building the image. It
applies the reference implementation once and invokes each script below.
For an individual candidate, use a disposable directory containing its
app subdirectory, set WORKSPACE to its absolute path and run from the task root.

```sh
python3.12 milestones/check_m1.py
python3.12 milestones/check_m2.py
python3.12 milestones/check_m3.py
python3.12 milestones/check_m4.py
```

The wrappers return nonzero on any failing check. Machine-readable results go
to each gate's own folder under .local/checkpoints. See dag.json for the
dependency list and telemetry_log.json for measured checkpoint intervals.
The timestamps describe executed checks, not a claim about human development
time. Test processes make no inference calls. The independent model run is
timed in audit/model_trial_trace.json.
