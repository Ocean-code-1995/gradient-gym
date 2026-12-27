# PR 09 — Repository cleanup and documentation

**Awaiting acceptance** · [Checkpoint 1.2.1](README.md) · `chore/repository-cleanup`

**Depends on:** 01–08 must establish final names, module paths and verification evidence.

## Problem and example

The [README](../../../README.md) describes remote jobs as planned. The original `execution/hardware.py` exports provide a compatibility path and several method/selection files contain only placeholders. These obscure the difference between supported behavior and future work.

```
Before: from gradient_gym.execution.hardware import select_device
After:  from gradient_gym.execution.devices import select_device
```

## Proposed boundaries

Keep `execution/devices.py`, `capabilities.py` and `diagnostics.py` authoritative. Inventory consumers in source, tests, docs and deployment bundles before removing wrappers. Keep future algorithms in the [roadmap](../README.md), not empty implementations. Preserve real package markers and existing experiment records.

## Phase 2 review · `a407c78`

The five proposed placeholders are docstring-only with no runtime consumers found. execution/hardware.py still has six import sites: api/app.py, cli/doctor.py, models/loading.py, training/sft.py, pipeline/experiment.py (deferred) and tests/test_hardware.py. No current public import guarantee was found; historical plan references are not an API promise.

**Decision:** Route Execution to config.models.execution, describe to execution.capabilities, select_device to execution.devices and probe/check_placement to execution.diagnostics. Migrate callers together, note the import change and keep historical records intact. The worker test reads job.json but does not prove imports resolve from bundled source.

## Phase 3 handoff

Re-scan imports after 05–08 rather than relying on the original six sites. Migrate remaining consumers, remove the shim and add its forbidden-import check atomically. Rerun the 06 archive test via 08 plus the 02 historical report and 03 sparse-metric fixtures. Preserve historical plan references as history, not active guidance. No new packaging harness here.

**Out of scope:** Bulk renames, behavior changes, deletion of user artifacts, retroactive rewriting of reports or announcing untested capabilities.

## Phase 4 scope

Keep migration and deletion atomic. Do not remove a shim if the clean checkout, historical fixtures or isolated bundle still use it. Limit unrelated naming cleanup to touched code.

## Implementation and acceptance

1. [x] Check imports of `execution/hardware.py` and migrate internal callers. Document any public import break before removing the shim.
2. [x] Review `training/{dpo,distillation}.py` and `selection/{last_n,random,spectrum}.py`. Remove only unused placeholders, not working interfaces. Rename ambiguous long-lived variables in touched code.
3. [x] Align README, architecture, roadmap, examples and links with the shipped CLI and actual verification status. Distinguish offline HF support, live checks pending and planned Runpod/DPO.
4. [x] Close the parent traceability matrix with test evidence, deferred items and remaining risks. Preserve historical decisions and previous experiment identities.
5. [x] Unpack the tracked-file bundle into a temporary directory, exclude the checkout from the import path and assert worker and adapter module files resolve inside extracted src. Do not launch the worker or contact the Hub.
6. [x] **Automated:** Run `make check` and `make web`, check documentation links and CLI help, search for obsolete imports, and inspect a fake deployment bundle for required modules. Verify a pre-refactor fixture without rewriting it.
7. [x] **Manual:** Follow the README from a clean checkout through the offline Smoke path. Expect a labelled synthetic report, working navigation and no accidental live submission. Check roadmap links to deferred work.

**Implementation evidence:** From `28e1887`, five remaining consumers migrated (the earlier pipeline caller was already gone). No production imports remain. Negative boundary examples forbid the old path; the isolated archive test checks canonical imports. The historical bundle inventory is unchanged. Only five unused algorithm stubs were removed.

- `make check`: 213 tests passed, including historical replay, sparse events and worker archive tests. `make web`: 17 tests, type check and production build passed. Transformers deprecation and Vite size warnings remain.
- Offline `python3 scripts/ci/probe.py 3.13`: clean core CLI and extracted worker imports passed. No worker launched by the probe.
- Clean detached worktree at `22fec49`: installed locked dependencies, built the dashboard and ran Smoke offline. CLI list, verify, report, help, Jobs help and remote doctor passed. Smoke identified synthetic input; standalone CLI replay says “diagnostic only”. Headless Chromium at 1280 and 375 px showed the synthetic label and paired comparison and opened Explorer.
- Checked local Markdown links and anchors and reviewed deferred roadmap items. No external link availability check, real model execution, paid submission or course verification. Human acceptance pending.

**After acceptance:** Link accepted guides from `docs/handbook/README.md` and record any migration notes in `docs/handbook/engineering-quality.md`.
