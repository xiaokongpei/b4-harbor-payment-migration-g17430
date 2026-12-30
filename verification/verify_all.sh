#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 verification/verify_audit_and_licenses.py
docker build --no-cache -t harbor-17430 ./environment
for mode in empty oracle partial mutants checkpoints audit trial; do
    bash verification/check.sh "$mode"
done
python3 verification/verify_audit_and_licenses.py --replayed
