#!/usr/bin/env bash
# PostToolUse(Edit|Write): auto-format the touched Python file and surface lint errors to Claude.
f=$(jq -r '.tool_input.file_path // empty')
case "$f" in
  */backend/*.py)
    cd "${CLAUDE_PROJECT_DIR:-.}/backend" || exit 0
    ruff format -q "$f" 2>/dev/null
    out=$(ruff check --fix -q "$f" 2>&1) || { echo "ruff: $out" >&2; exit 2; }  # exit 2 → shown to Claude
    ;;
esac
exit 0
