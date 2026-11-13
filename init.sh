#!/usr/bin/env bash
set -euo pipefail
HARNESS_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$HARNESS_ROOT"
printf '%s\n' 'Read AGENTS.md, docs/implementation-plan.md, progress.md, session-handoff.md and feature_list.json.'
git status --short
exec ./scripts/verify.sh fast
