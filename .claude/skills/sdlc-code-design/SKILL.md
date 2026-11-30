---
name: sdlc-code-design
description: Phase 3 — detailed code design (03-code-design.md) with the code-designer agent; requires approved requirements and design.
argument-hint: "<FEAT-id> [notes]"
context: fork
agent: code-designer
allowed-tools: Bash(python3 tools/sdlc/sdlc.py gate *)
---

!`python3 tools/sdlc/sdlc.py gate $0 code-design`

Write `03-code-design.md` for feature $0 from its approved requirements and design. Notes: $ARGUMENTS
Set `status: in-review`.
