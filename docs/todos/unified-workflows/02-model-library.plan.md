# Checkpoint 1.2.6 · PR 02 — Model library and Hub acquisition

**Implementation · [PR #45](https://github.com/Ocean-code-1995/gradient-gym/pull/45) · manual acceptance pending.** [Roadmap](../README.md#checkpoint-126--unified-experiment-workflows) · [Architecture](../../architecture.md#unified-experiment-workflows) · [UI conventions](../dashboard-ui.plan.md#design-system)

Previous: [Experiment and run identity across providers](01-experiment-identity.plan.md) · Next: [Named selections and Spectrum handoff](03-named-selections.plan.md)

## Problem and outcome

Before: [Model Analysis](../../../dashboard/src/features/Analysis.tsx) asks for a pinned revision of cached Qwen3-1.7B. “Download locally” on a completed job retrieves that checkpoint, not an arbitrary base model. After: discover cached models or inspect a Hub ID, choose a revision and carry that identity into analysis or a training draft. Later, hide the entry or explicitly reclaim eligible local storage.

## Models · illustrative rows and details drawer

```text
Library / Models                                         [+ Add model]
[ Search models…             ] [All sources ▾] [Status ▾]
Model                   Source       Size       Status
Qwen3-1.7B              HF cache     3.5 GB     Available   ⋯
Qwen3-0.6B              HF cache     1.2 GB     Available   ⋯
Qwen3-MBPP-Full-SFT     Private HF   3.5 GB     Remote      ⋯
Qwen3-MBPP-Spectrum     Local        3.5 GB     Available   ⋯

Qwen3-1.7B · Qwen/Qwen3-1.7B                              ×
Architecture Qwen3     Parameters 1.72B       Blocks 28
Revision 70d244cc86cc… [Copy]                 Local HF cache
Spectrum available · 3 saved selections
[Open analysis] [Configure training] [Evaluate model] [Manage storage]

Qwen3-1.7B · ⋯
  Inspect model
  Analyze with Spectrum
  Configure training
  View dependencies
  ─────────────────────
  Remove from library…       Catalog only · frees 0 bytes
  Delete local weights…      Managed downloads only
```

```text
Add model                                                 ×
Source [Hugging Face Hub ▾]    Model ID [Qwen/Qwen3-1.7B] ⓘ
Revision [main]                           [Inspect model]
Resolved 70d244cc86cc… · Safetensors · 1.72B
Missing 3.5 GB · Available 84 GB · Shared cache
Spectrum ✓ supported     SFT ✓ supported
DPO / GRPO unavailable · not implemented
                              [Cancel] [Download model]
```

```mermaid
flowchart LR
  Cache[Existing snapshot] --> Index[Verified catalog reference]
  Hub[Hub ID and ref] --> Pin[Inspect and pin commit]
  Pin --> Remote[Remote reference]
  Pin --> Preview[Missing bytes and free space]
  Preview --> Confirm[Explicit download]
  Confirm --> Verify[Verify complete snapshot]
  Verify --> Index
  Index --> Scan[Analyze locally]
  Index --> Builder
  Remote --> Builder[Compatible remote training draft]
```

## Removal and deletion · illustrative previews

```text
Remove from library?                                     ×
Qwen3-1.7B · 70d244cc86cc… · Local runs
Hide this entry only. Files stay on disk. [Show removed] can restore it.
                              [Cancel] [Remove from library]

Delete local weights?                                    ×
Qwen3-1.7B · 70d244cc86cc… · Managed local download
Estimated reclaimable storage    3.45 GB
Referenced by                    3 experiments · 2 selections · 1 analysis
                                 [View dependencies]
✓ History, selections and analysis results stay available.
ⓘ Local training needs these weights again. No Hub files will be deleted.
                              [Cancel] [Delete local weights]

Blocked · Analysis is using this revision. [Open operation]
Read-only · Shared HF cache. Remove from library only.
```

```mermaid
flowchart TD
  Entry[Selected model revision] --> Hide[Remove from library]
  Hide --> Restore[Restore listing without download]
  Entry --> Preview[Preview local deletion]
  Preview --> Check{Owned and unused?}
  Check -->|No or unknown| Block[Explain blocker]
  Check -->|Yes| Consent[Confirm exact revision and location]
  Consent --> Lock[Lock, recheck and reject stale preview]
  Lock -->|Unchanged| Remove[Remove eligible files only]
  Remove --> Refresh[Report actual bytes and refresh availability]
```

Follow [storage ownership rules](../dashboard-ui.plan.md#storage-and-deletion). Reuse existing shared snapshots in place. For missing revisions acquired by Gradient Gym, use a dedicated managed cache, not a mirror of the shared cache. Make those downloads resolvable by analysis and local training. Track ownership per location, never infer it from a Hub ID. Shared HF cache entries and external files are unregister-only. Never purge a shared cache, delete a remote repository, follow a link outside managed storage or delete checkpoints through this action.

## Contract and scope

A model reference carries source kind, stable identity, full revision or digest, scoped location, availability and supported actions with reasons. Locations are not identities. A remote ref can be trainable but unavailable for local analysis. Use existing cache files, not a second copy. Model acquisition does not promise arbitrary architecture support. Keep Hub access behind a narrow adapter, separate from Jobs. Do not execute model code for inspection.

Checkpoint rows and actions arrive in PR 05; PR 03 connects analyses. Until then expose supported actions only. Only explicit, single-revision local deletion is in scope. No automatic cleanup, bulk actions, uploads or downloads on navigation.

## Implementation and acceptance

- [ ] Implement root-scoped catalog discovery in resources/ with filesystem and Hub adapters. Validate cache snapshots, shard indices and safe paths including legitimate cache blob links. Distinguish incomplete, missing, gated, remote and ready.
- [ ] Add shared pipeline list, inspect and acquire operations for Python, CLI and API. Pin mutable refs once. Return missing bytes, capacity and explicit unknowns. Reject invalid IDs and unsupported formats without exposing credentials.
- [ ] Use explicit confirmation, idempotent operation IDs, progress, cancellation acknowledgment, recovery and verification before marking ready. Avoid duplicate transfers and never treat partial files as usable.
- [ ] Build searchable Models tab and accessible drawer. Preserve focus and filters. Display support per action, model source, revision, size and location. Pass references, never arbitrary browser paths.
- [ ] Implement separate unregister/restore and preview/confirm deletion operations for CLI and UI. Remember hidden entries across rediscovery; keep managed copies discoverable in storage management. Never cascade to dependent records.
- [ ] Resolve opaque IDs server-side. Preview location, affected references and unique reclaimable bytes, excluding still-referenced blobs. Show zero or unknown honestly. Block protected, queued or active downloads, scans and training, required inputs and uncertain ownership.
- [ ] Bind one-use confirmation to root, revision, location, dependency state and inventory. Recheck under the lease lock before deletion. Reject stale confirmations, path escapes and concurrent use. Update availability, preserve other copies, report partial failures and actual reclaimed space when measurable.
- [ ] **Automated:** In disposable storage test cancel, hide/restore, shared blobs, protected files, symlink escape, lease acquired after preview, replay, partial failure, deleted revision and re-download. Verify shared and remote originals and historical records are unchanged.
- [ ] **Automated:** Run make check and make web against fake Hub/cache fixtures: same revision twice, ref drift, disk shortage, missing shard, invalid links, cancellation, offline and unauthorized access. Assert zero provider submissions.
- [ ] **Manual:** Inspect a cached fixture and a remote-only fixture. Expect no download when browsing or opening a remote draft. Confirm a simulated download once; refresh, verify one ready identity and no duplicated storage. Hide and restore a shared entry. Cancel a managed deletion, then confirm it. Verify only that copy is missing, history still opens and the pinned revision can be acquired again.

**Open question:** Should private base-model acquisition ship initially? Default to public snapshots and already authorized references; never expand token scopes automatically.

**Evidence:** Offline `make check` and `make web` passed. Managed download and deletion previews. Transfers use synchronous requests; durable progress and cancellation remain open. Unchecked items are acceptance criteria, not claims of coverage. No paid work or publication. After explicit acceptance: `docs/handbook/model-library.md`.
