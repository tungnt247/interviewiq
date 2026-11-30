---
name: sdlc-release
description: Phase 6 — release-manager writes 06-release.md and the PR description. Deployment itself is done by CI with human approval for production.
argument-hint: "<FEAT-id>"
disable-model-invocation: true
context: fork
agent: release-manager
allowed-tools: Bash(python3 tools/sdlc/sdlc.py gate *)
---

!`python3 tools/sdlc/sdlc.py gate $0 release`

Prepare the release of $0: fill `06-release.md`, and print a PR description. Deployment path (do not run it): merge to `main` → `deploy.yml` deploys staging automatically → a reviewer approves the `production` environment.
