---
name: sdlc
description: Run the InterviewIQ AI development workflow for a feature (requirements → design → code design → implement → test → review → release), stopping at every human approval gate. Use when the user asks to build/ship a feature "theo workflow" or names a FEAT id.
argument-hint: "<FEAT-id | new idea in quotes>"
allowed-tools: Bash(python3 tools/sdlc/sdlc.py status*) Bash(python3 tools/sdlc/sdlc.py gate *) Bash(python3 tools/sdlc/sdlc.py new *) Bash(python3 tools/sdlc/sdlc.py trace *)
---

# SDLC orchestrator

Current features:
!`python3 tools/sdlc/sdlc.py status || true`

Request: $ARGUMENTS

Process (details: `docs/sdlc/README.md`):
1. If the request is a new idea (not an existing FEAT id), create the folder: `python3 tools/sdlc/sdlc.py new <slug> "<title>"`.
2. Find the first phase that is not `approved` in the status table. Run **only that phase**:
   | Phase | Do |
   |---|---|
   | requirements | `/sdlc-requirements <FEAT>` |
   | design | `/sdlc-design <FEAT>` |
   | code-design | `/sdlc-code-design <FEAT>` |
   | (all three approved, code not done) | `/sdlc-implement <FEAT>` |
   | test-plan / test-report | `/sdlc-test <FEAT>` |
   | before PR | `/sdlc-review <FEAT>` |
   | release | `/sdlc-release <FEAT>` |
3. After the phase, STOP. Summarise for the human: what was produced, open questions, and the exact command to approve (`python3 tools/sdlc/sdlc.py approve <FEAT> <phase> --by <name>`). Never approve, never edit `status: approved`, never deploy.
