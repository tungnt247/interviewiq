#!/usr/bin/env python3
"""PreToolUse guard for Edit|Write|MultiEdit.

Blocks (exit 2, reason on stderr):
  * an agent approving its own work: writing `status: approved` / `approved_by:` values into
    docs/features/** (humans run `tools/sdlc/sdlc.py approve`);
  * edits to Alembic revisions that already exist (add a new revision instead);
  * secrets / env files and CI-deploy credentials.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

data = json.load(sys.stdin)
ti = data.get("tool_input", {})
path = ti.get("file_path", "")
p = Path(path)
new_text = ti.get("content") or ti.get("new_string") or ""
for e in ti.get("edits", []) or []:
    new_text += "\n" + e.get("new_string", "")


def block(msg: str) -> None:
    print(f"[guard] {msg}", file=sys.stderr)
    sys.exit(2)


if "docs/features/" in path:
    if re.search(r"^status:\s*approved\b", new_text, re.M) or re.search(r"^approved_(by|at):\s*\S", new_text, re.M):
        block("Approval is a human decision. Set `status: in-review`; a person runs "
              "`python3 tools/sdlc/sdlc.py approve <FEAT> <phase> --by <name>`.")

def tracked(fp: Path) -> bool:
    """Committed to git → may already be applied somewhere. New, untracked revisions stay editable."""
    r = subprocess.run(["git", "ls-files", "--error-unmatch", str(fp)], cwd=fp.parent,
                       capture_output=True, check=False)
    return r.returncode == 0


if "/alembic/versions/" in path and p.exists() and tracked(p):
    block(f"{p.name} is an existing migration (may already be applied). Create a new revision instead.")

if p.name.startswith(".env") or p.suffix in {".pem", ".key"} or "secrets" in p.parts or p.name == "terraform.tfvars":
    block(f"{p.name}: secrets/env files are edited by humans only.")

sys.exit(0)
