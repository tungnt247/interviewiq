#!/usr/bin/env bash
set -o pipefail
# Stop hook: if backend Python changed in this working tree, the turn may not end with a red suite.
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || exit 0
jq -e '.stop_hook_active == true' >/dev/null 2>&1 && exit 0   # already continuing because of us
changed=$(git status --porcelain -- backend/app backend/tests | wc -l)
[ "$changed" -eq 0 ] && exit 0
cd backend
if ! out=$(ruff check . 2>&1 && pytest -q -x 2>&1 | tail -20); then  # pipefail keeps pytest status
  echo "Backend checks fail after your changes — fix them or explain why before finishing:" >&2
  echo "$out" >&2
  exit 2
fi
exit 0
