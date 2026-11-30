---
name: sdlc-test
description: Phase 5 — test-designer writes 04-test-plan.md and automated tests with AC markers; qa-runner executes everything and writes 05-test-report.md.
argument-hint: "<FEAT-id>"
disable-model-invocation: true
allowed-tools: Bash(python3 tools/sdlc/sdlc.py gate *) Bash(python3 tools/sdlc/sdlc.py trace *)
---

!`python3 tools/sdlc/sdlc.py gate $0 test-plan`

1. Delegate to the **test-designer** agent: write/update `04-test-plan.md` for $0 and the automated tests, closing every gap reported by `python3 tools/sdlc/sdlc.py trace $0`.
2. Then delegate to the **qa-runner** agent (a separate agent, so the tests are not graded by their author): run all suites and write `05-test-report.md`.
3. Show the human the traceability table and failures. If tests fail because of application defects, list them for `/sdlc-implement` — do not fix them here.
