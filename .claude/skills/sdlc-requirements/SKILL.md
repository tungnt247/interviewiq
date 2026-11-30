---
name: sdlc-requirements
description: Phase 1 — write or revise 01-requirements.md for a feature with the requirements-analyst agent.
argument-hint: "<FEAT-id> [notes / answers to open questions]"
context: fork
agent: requirements-analyst
---

Feature folder: !`python3 tools/sdlc/sdlc.py status $0 || true`

Write (or revise, if it already exists) `01-requirements.md` in `docs/features/$0*/`.
Extra input from the human (idea, ticket text, answers to open questions): $ARGUMENTS

Follow the template exactly, keep assumptions in "Câu hỏi mở", set `status: in-review`, and reply with the open questions.
