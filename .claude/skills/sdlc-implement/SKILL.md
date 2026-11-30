---
name: sdlc-implement
description: Phase 4 — implement an approved code design: backend-implementer and frontend-implementer agents per task, then lint, tests, typecheck and build.
argument-hint: "<FEAT-id> [task ids, e.g. T1 T2]"
disable-model-invocation: true
allowed-tools: Bash(python3 tools/sdlc/sdlc.py gate *) Bash(python3 tools/sdlc/sdlc.py trace *)
---

!`python3 tools/sdlc/sdlc.py gate $0 implement`

Implement feature $0 from its approved `03-code-design.md`.

1. Requested scope: `$ARGUMENTS` (only the feature id → all tasks). Read the task table. Delegate backend tasks to the **backend-implementer** agent and frontend tasks to the **frontend-implementer** agent (backend first when the frontend depends on new endpoints). Give each agent the feature id, task ids and the files it owns.
2. When both finish, run yourself: `cd backend && ruff check . && ruff format --check . && pytest -q` and `cd frontend && npm run typecheck && npm run build`. If anything fails, send the failure back to the owning agent (max 2 rounds), then report instead of looping.
3. Do not change the approved design. If it is wrong or incomplete, stop and say what must change in `03-code-design.md`.
4. Report: tasks done, files changed, ACs covered, commands run and results. Next step: `/sdlc-test $0`.
