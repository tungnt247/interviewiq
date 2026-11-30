#!/usr/bin/env python3
"""SDLC workflow CLI: feature folders, phase gates, human approval, AC↔test traceability.

    python3 tools/sdlc/sdlc.py new <slug> "<title>"          # docs/features/FEAT-00N-<slug>/
    python3 tools/sdlc/sdlc.py status [feature]              # phase table
    python3 tools/sdlc/sdlc.py gate <feature> <phase>        # exit 1 unless prerequisites approved
    python3 tools/sdlc/sdlc.py approve <feature> <phase> --by <name>   # HUMANS ONLY (denied to Claude)
    python3 tools/sdlc/sdlc.py trace <feature> [--strict]    # AC → test case → automated test

Stdlib only, so it runs in CI, in hooks and on a laptop without installing anything.
"""

from __future__ import annotations

import argparse
import datetime as dt
import getpass
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FEATURES = ROOT / "docs" / "features"
TEMPLATES = ROOT / "docs" / "sdlc" / "templates"

# phase key → (file, prerequisites that must be approved first)
PHASES: dict[str, tuple[str, list[str]]] = {
    "requirements": ("01-requirements.md", []),
    "design": ("02-design.md", ["requirements"]),
    "code-design": ("03-code-design.md", ["requirements", "design"]),
    "implement": ("", ["requirements", "design", "code-design"]),  # code lives in the repo
    "test-plan": ("04-test-plan.md", ["requirements", "code-design"]),
    "test-report": ("05-test-report.md", ["test-plan"]),
    "release": ("06-release.md", ["test-report"]),
    "deploy": ("", ["release"]),
}
DOC_PHASES = [p for p, (f, _) in PHASES.items() if f]
STATUSES = ("draft", "in-review", "approved", "changes-requested")

FM = re.compile(r"\A---\n(.*?)\n---\n", re.S)
AC_DEF = re.compile(r"^\s*[-*|]?\s*\**\s*(AC-\d+)\b", re.M)
TC_ROW = re.compile(r"^\|\s*(TC-\d+)\s*\|([^|]*)\|", re.M)


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    sys.exit(code)


def front_matter(path: Path) -> dict[str, str]:
    m = FM.match(path.read_text(encoding="utf-8")) if path.exists() else None
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip('"')
    return out


def set_front_matter(path: Path, **updates: str) -> None:
    text = path.read_text(encoding="utf-8")
    m = FM.match(text)
    if not m:
        die(f"{path}: missing front matter")
    lines = m.group(1).splitlines()
    for k, v in updates.items():
        for i, line in enumerate(lines):
            if line.split(":", 1)[0].strip() == k:
                lines[i] = f"{k}: {v}"
                break
        else:
            lines.append(f"{k}: {v}")
    path.write_text("---\n" + "\n".join(lines) + "\n---\n" + text[m.end():], encoding="utf-8")


def find_feature(ref: str) -> Path:
    p = Path(ref)
    if p.is_dir():
        return p.resolve()
    hits = sorted(FEATURES.glob(f"{ref}*")) or sorted(FEATURES.glob(f"*{ref}*"))
    if len(hits) != 1:
        die(f"feature '{ref}' not found (or ambiguous): {[h.name for h in hits]}")
    return hits[0]


def phase_status(feature: Path, phase: str) -> str:
    file = PHASES[phase][0]
    return front_matter(feature / file).get("status", "missing") if file else "n/a"


# ---------------------------------------------------------------- commands
def cmd_new(a: argparse.Namespace) -> None:
    FEATURES.mkdir(parents=True, exist_ok=True)
    nums = [int(m.group(1)) for d in FEATURES.iterdir() if (m := re.match(r"FEAT-(\d+)", d.name))]
    fid = f"FEAT-{(max(nums) + 1 if nums else 1):03d}"
    slug = re.sub(r"[^a-z0-9-]+", "-", a.slug.lower()).strip("-")
    folder = FEATURES / f"{fid}-{slug}"
    folder.mkdir()
    for phase in DOC_PHASES:
        tpl = (TEMPLATES / PHASES[phase][0]).read_text(encoding="utf-8")
        (folder / PHASES[phase][0]).write_text(
            tpl.replace("{{FEATURE}}", fid).replace("{{TITLE}}", a.title), encoding="utf-8"
        )
    print(folder.relative_to(ROOT))


def cmd_status(a: argparse.Namespace) -> None:
    feats = [find_feature(a.feature)] if a.feature else sorted(d for d in FEATURES.glob("FEAT-*") if d.is_dir())
    icon = {"approved": "✅", "in-review": "👀", "draft": "✏️", "changes-requested": "↩️", "missing": "—"}
    print("| Feature | " + " | ".join(DOC_PHASES) + " | next |")
    print("|---|" + "---|" * (len(DOC_PHASES) + 1))
    for f in feats:
        sts = [phase_status(f, p) for p in DOC_PHASES]
        nxt = next((p for p, s in zip(DOC_PHASES, sts, strict=True) if s != "approved"), "deploy")
        print(f"| {f.name} | " + " | ".join(f"{icon.get(s, s)} {s}" for s in sts) + f" | {nxt} |")


def cmd_gate(a: argparse.Namespace) -> None:
    if a.phase not in PHASES:
        die(f"unknown phase {a.phase}; one of {list(PHASES)}")
    f = find_feature(a.feature)
    missing = [p for p in PHASES[a.phase][1] if phase_status(f, p) != "approved"]
    if missing:
        die(
            f"GATE CLOSED for '{a.phase}' on {f.name}: needs human approval of {missing}.\n"
            f"A person reviews the document(s) and runs:\n"
            + "\n".join(f"  python3 tools/sdlc/sdlc.py approve {f.name} {p} --by <name>" for p in missing)
        )
    print(f"GATE OPEN: {a.phase} on {f.name} (prerequisites approved: {PHASES[a.phase][1] or 'none'})")


def cmd_approve(a: argparse.Namespace) -> None:
    # Claude Code is denied this command in .claude/settings.json, and a PreToolUse hook blocks
    # editing `status: approved` into the docs — approval is always a human act.
    if os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_CODE_ENTRYPOINT"):
        die("approve must be run by a human, not by an AI agent.", 3)
    f = find_feature(a.feature)
    file = PHASES[a.phase][0]
    if not file:
        die(f"'{a.phase}' has no document to approve (it is approved via PR review / environment approval)")
    path = f / file
    st = front_matter(path).get("status")
    if st not in ("in-review", "changes-requested") and not a.force:
        die(f"{path.name} is '{st}' — move it to in-review first (or --force)")
    if "TODO" in path.read_text(encoding="utf-8") and not a.force:
        die(f"{path.name} still contains TODO — resolve or use --force")
    by = a.by or getpass.getuser()
    set_front_matter(path, status="approved", approved_by=by, approved_at=dt.date.today().isoformat())
    print(f"approved {f.name}/{file} by {by}")


def collect_acs(feature: Path) -> list[str]:
    text = (feature / PHASES["requirements"][0]).read_text(encoding="utf-8")
    return sorted(set(AC_DEF.findall(text)), key=lambda x: int(x.split("-")[1]))


def collect_tcs(feature: Path) -> dict[str, list[str]]:
    p = feature / PHASES["test-plan"][0]
    if not p.exists():
        return {}
    return {tc: re.findall(r"AC-\d+", acs) for tc, acs in TC_ROW.findall(p.read_text(encoding="utf-8"))}


def collect_automated(fid: str) -> dict[str, list[str]]:
    """Find `@pytest.mark.ac("FEAT-001:AC-3")` / `// @ac FEAT-001:AC-3` / `TC-4` refs in tests."""
    pat = re.compile(rf"{fid}:(AC-\d+|TC-\d+)")
    hits: dict[str, list[str]] = {}
    for base in (ROOT / "backend" / "tests", ROOT / "frontend" / "e2e"):  # tests only, not app code
        for path in base.rglob("*"):
            if path.suffix not in {".py", ".ts", ".mjs", ".js", ".vue"} or "node_modules" in path.parts:
                continue
            for ref in pat.findall(path.read_text(encoding="utf-8", errors="ignore")):
                hits.setdefault(ref, []).append(str(path.relative_to(ROOT)))
    return hits


def cmd_trace(a: argparse.Namespace) -> None:
    f = find_feature(a.feature)
    fid = f.name[:8]
    acs, tcs, auto = collect_acs(f), collect_tcs(f), collect_automated(fid)
    problems = []
    print(f"## Traceability {f.name}\n\n| AC | Test cases | Automated tests |\n|---|---|---|")
    for ac in acs:
        ac_tcs = [tc for tc, refs in tcs.items() if ac in refs]
        files = sorted(set(auto.get(ac, []) + [p for tc in ac_tcs for p in auto.get(tc, [])]))
        print(f"| {ac} | {', '.join(ac_tcs) or '❌'} | {', '.join(files) or '❌'} |")
        if not ac_tcs:
            problems.append(f"{ac} has no test case in 04-test-plan.md")
        if not files:
            problems.append(f"{ac} has no automated test (mark it with {fid}:{ac})")
    for tc, refs in tcs.items():
        if not refs:
            problems.append(f"{tc} references no AC")
        for r in refs:
            if r not in acs:
                problems.append(f"{tc} references unknown {r}")
    if problems:
        print("\n### Gaps\n" + "\n".join(f"- {p}" for p in problems))
    if problems and a.strict:
        sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("new"); s.add_argument("slug"); s.add_argument("title"); s.set_defaults(fn=cmd_new)
    s = sub.add_parser("status"); s.add_argument("feature", nargs="?"); s.set_defaults(fn=cmd_status)
    s = sub.add_parser("gate"); s.add_argument("feature"); s.add_argument("phase"); s.set_defaults(fn=cmd_gate)
    s = sub.add_parser("approve"); s.add_argument("feature"); s.add_argument("phase", choices=DOC_PHASES)
    s.add_argument("--by"); s.add_argument("--force", action="store_true"); s.set_defaults(fn=cmd_approve)
    s = sub.add_parser("trace"); s.add_argument("feature"); s.add_argument("--strict", action="store_true")
    s.set_defaults(fn=cmd_trace)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
