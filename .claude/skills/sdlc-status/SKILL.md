---
name: sdlc-status
description: Show every feature's phase status and the next step.
allowed-tools: Bash(python3 tools/sdlc/sdlc.py status*)
---

!`python3 tools/sdlc/sdlc.py status`

Summarise the table: which features wait for human approval (status `in-review`), which are in progress, and the next command for each.
