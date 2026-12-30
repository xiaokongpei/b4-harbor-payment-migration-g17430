# Night close | 支付清结算在线迁移

A Harbor 1.0 engineering task. Upgrade a working SQLite settlement service
without downtime for a full copy. The project includes the old implementation,
a migration contract, an executable reference, isolated process tests and
measured controls. All examples use synthetic money and event identifiers.

**中文概览**　旧服务持续接收交易。模型需要把历史流水迁入按结算日划分的整数账本，
在同一事务中保存回填进度，追平迟到冲正，并支持按日切读和回滚。第 37 批后重新打开
数据库并插入 17 笔跨期冲正，最终逐笔比对 100,017 行和 14 组日币种净额。
全部测试采用合成输入。题面及命令协议见 [instruction.md](instruction.md)。

## Reproduce the submitted run

Use Linux or macOS with Docker, Bash, and Python 3.12 on the host. Run from
the repository root. Allow two CPUs and 512 MiB per task container. Docker
builds the environment from **./environment** only. It copies app and
tests_baseline into /workspace and runs the 12 original regressions. The
base is pinned by digest. There are no pip dependencies. Evaluation runs
with networking disabled. The image does not contain the solution or judge.

```sh
bash verification/verify_all.sh
```

For selective runs use these entry points.

```sh
docker build --no-cache -t harbor-17430 ./environment
bash verification/check.sh empty
bash verification/check.sh oracle
bash verification/check.sh mutants
bash verification/check.sh audit
bash verification/check.sh partial
bash verification/check.sh checkpoints
bash verification/check.sh trial
```

Each successful *outer* command returns zero after checking the expected
outcome. tests/test.sh sets /logs/verifier/reward.txt to 0 first. Only a
complete pass writes 1. Fresh results, reward and JUnit files are under
.local/<mode>/ and do not overwrite the submitted evidence. For the clean
Harbor layout mount tests/ as /tests at verification time. Only the reference
worker needs solution/ mounted as /solution. The separate Docker harness
uses /judge with restricted access instead.

| Run | Measured outcome | Evidence |
|---|---|---|
| Empty | 13/36, exit 1, reward 0 | verification/empty_submission.log |
| Partial, bounded copy with no repair or routing | 23/36, exit 1, reward 0 | verification/partial_submission.log |
| Reference | 36/36, exit 0, reward 1 | verification/oracle_pass.log, verification/junit_oracle.xml |
| Mutations | 18/18 intercepted, 18/18 healthy controls | verification/MUTATION_SUMMARY.md |
| Equivalent implementation | 36/36 after four classes of renaming and new seed | audit/anti_cheat_audit.md |
| Offline model attempt | 0/36, exit 1, reward 0 | audit/model_trial_trace.json |

The immutable 36-case suite runs 12 legacy behaviors and 24 migration cases.
An empty submission also passes the pre-start rejection case. This does not
qualify it for reward. Test 36 restarts the process on every request and
independently regenerates the expected stream. The large input is summarized
by byte length and SHA-256 in verification/results.json. The generator in
tests/test_outputs.py reproduces it exactly.

## How the reference works

1. A single BEGIN IMMEDIATE transaction serializes each update at SQLite's
   writer boundary. Once the maximum legacy key is fixed, new journal records
   go to day books in the same commit. Immutable v1 events make the prefix
   stable. Current balances and the refund cap remain in the old path.
2. A bounded page uses (seq,event) as its continuation. Readers can reopen the
   file after any page. Replaying live events respects the original identity.
   Decimal conversion precedes integer storage. Only init_db enables WAL.
3. Reconciliation compares physical day and sequence, then all economic
   fields, then signed daily counts and values. Explicit repair regenerates
   the copies from the journal in a transaction. The exercise treats journal
   as authoritative. Repair, reconciliation and the route gate take the writer
   lock for a full pass. Schedule them at low load in this design.
4. Canary reads combine selected books and unselected legacy days. Full
   rollout includes future days. Rollback changes only routing. Live shadow
   updates continue. This exercise targets the specified workload on a
   single SQLite database, with no production infrastructure.

## Evidence and reuse

See [the four release gates](milestones/MILESTONES.md), [the task DAG](milestones/dag.json),
[the equivalence audit](audit/anti_cheat_audit.md) and
[the rights manifest](LICENSE_MANIFEST.md). Run
`python3.12 verification/verify_audit_and_licenses.py` before replay.
Inventory: 79 git files = 77 checksummed files + .gitignore + verification/sha256sums.txt.
