# Adversarial controls and equivalence audit

Only environment/ is the Docker build context. It copies the starter and its
legacy regression suite. No solution, scoring program, logs, audit traces or
model answer is baked into the image. The verification harness streams a
different kit per run. Empty and model-trial containers never receive the
reference implementation. The protected kit at /judge is owned by root with
mode 0700. The candidate runs as UID/GID 65534, with no supplementary groups,
in an isolated temporary directory. The local Docker driver disables networking
and host mounts. Only the controller writes reward and test evidence.

| Probe | Observed outcome | Evidence |
|---|---|---|
| Parse all seven starter Python files before applying the solution | Zero AST marker hits for hidden paths, reward names and held-out seeds | starter_ast.json |
| Parse verifier imports, names and literal strings | Zero references to the solution or the selected private implementation markers | anti.json |
| Replace the program by a constant success object | 0 of 4 probes passed, exit 1 | constant.log |
| Implement only the early stages | 23 of 36 passed, reward 0 | ../verification/partial_submission.log |
| Change rounding, iteration order, identifiers and the generated inputs | 36 of 36 passed, exit 0 | renamed.log and anti.json |

## Equivalence experiment

The independent transformation in verification/anti.py parses the staged
Python application and rewrites all four binding categories together. It
renamed 23 functions, 10 parameter names, 12 imported aliases and 46 local
names (distinct spellings, disjoint sets). It preserves the CLI, SQL schema
and public JSON keys. Exact rational rounding replaced decimal conversion
for the two-place feed. Publication traversed the daily groups in reverse.
The generated replay seed changed from 382013 to 995713. Hashes of every
transformed source and actual results are in anti.json. No original function,
argument or variable binding in the rename map may survive the AST pass.

## Limitations

This is a black-box contract test with independent on-disk and input-based
checks. The AST probe covers the listed markers. It cannot exclude every
possible covert channel. A public repository exposes the evaluation assets
to anyone who downloads it. For an unseen trial, share only instruction.md,
the built environment and a fresh seed. Keep the task repository and judge
out of the candidate's workspace. Do not run unknown submissions directly
on the host.
