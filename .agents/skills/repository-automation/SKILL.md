---
name: repository-automation
description: "Create or change developer scripts, Make targets, Git hooks, CI automation and skill tooling."
---

# Repository Automation

Inspect the Makefile, pyproject.toml, lockfile and existing entrypoints first. Keep Make thin over uv and Python; reusable training logic belongs under src/gradient_gym/, not scripts/. Keep dashboard and diagram dependencies optional.

For scripts/<responsibility>/ resolve paths relative to the script, use UTF-8, explicit working directories and subprocess argument vectors. Bound waits and propagate nonzero exits. Preserve user files and environment without logging secrets. Test repeated invocation, failure paths and paths with spaces in temporary fixtures.

Keep ordinary tests offline, CPU-only and independent of credentials. Separate explicit hardware checks, Hub integration and paid jobs from defaults. Report tested platforms accurately. Keep .agents/skills/ canonical; do not introduce a second hand-maintained copy. Verify skill links and referenced commands after moves.
