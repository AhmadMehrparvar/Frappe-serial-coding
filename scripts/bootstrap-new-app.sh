#!/usr/bin/env bash
set -euo pipefail
HARNESS_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONDONTWRITEBYTECODE=1
exec python3 "$HARNESS_ROOT/scripts/harness/bootstrap.py" "$@"
