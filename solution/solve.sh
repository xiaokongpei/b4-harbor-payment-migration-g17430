#!/bin/sh
set -eu
root=${WORKSPACE:-/workspace}
src=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
test -f "$root/app/store.py"
cp "$src/overlay/migration/backfill.py" "$root/app/migration/backfill.py"
cp "$src/overlay/cli.py" "$root/app/cli.py"
