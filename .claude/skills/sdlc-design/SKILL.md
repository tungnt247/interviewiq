---
name: sdlc-design
description: Phase 2 — solution design (02-design.md) with the solution-architect agent; requires approved requirements.
argument-hint: "<FEAT-id> [notes]"
context: fork
agent: solution-architect
allowed-tools: Bash(python3 tools/sdlc/sdlc.py gate *)
---

!`python3 tools/sdlc/sdlc.py gate $0 design`

Write `02-design.md` for feature $0 based on its approved `01-requirements.md`. Notes from the human: $ARGUMENTS
Set `status: in-review` and list decisions the human should confirm.
