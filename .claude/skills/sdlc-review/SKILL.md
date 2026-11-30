---
name: sdlc-review
description: Independent code review of the current branch against the approved design and the security checklist, by the code-reviewer agent (read-only).
argument-hint: "<FEAT-id>"
context: fork
agent: code-reviewer
---

Review the changes for feature $0 on this branch:
!`git diff --stat origin/main...HEAD 2>/dev/null || git status --short`

Use `docs/features/$0*/02-design.md` and `03-code-design.md` as the reference. Report blockers / should-fix / nits with file:line.
