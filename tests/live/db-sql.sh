#!/usr/bin/env bash
# Owned shared-MariaDB fixture; no installed executor or consumer selection.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
exec python3 -B "$root/tests/live/db-sql.py"
