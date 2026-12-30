#!/bin/sh
set -eu
logs=${VERIFIER_LOG_DIR:-/logs/verifier}
mkdir -p "$logs"
printf '0\n' > "$logs/reward.txt"
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python3 -I -B "$here/test_outputs.py" --output "$logs"
printf '1\n' > "$logs/reward.txt"
