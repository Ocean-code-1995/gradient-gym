# Checkpoint 1.2.7 — Custom training on Hugging Face Jobs

**Awaiting acceptance · offline implementation; no paid runs authorized.** [Roadmap](README.md#checkpoint-127--custom-training-on-hugging-face-jobs) · [Architecture](../architecture.md#training-compatibility-and-presets) · [Previous workflow](unified-workflows/04-training-builder.plan.md)

## Problem and outcome

**Before:** Promoting a Qwen3-0.6B Spectrum mask succeeds. Typing a checkpoint label also succeeds. Clicking Hugging Face Jobs leaves Local / Smoke selected and displays “Select Qwen3-1.7B and AdamW” above the form. Renaming the output cannot fix an input restriction. Both ExperimentSetup and pipeline/quotes.py enforce this course recipe.

**After:** Promote that same mask, select HF Jobs and save a Custom / Quick draft without changing the starting weights. Show the model, revision and mask at every step. A difference from the course reference is informational; an incompatible worker, inaccessible destination or invalid mask blocks the relevant action with a remedy. No navigation, suggestion, save or restore starts compute.

## Scope and decisions

- **Training inputs:** support the existing Qwen3-0.6B and 1.7B models, full and saved-mask SFT (including Spectrum, custom and matched random), assistant-only TRL/NLL and MBPP teacher traces. Verify AdamW and Adafactor separately through the packaged worker. Never silently substitute one. Ship a combination only with fixture evidence; report an actual limitation if one fails.
- **Provider:** Local or HF Jobs. Remote Quick and Development use pinned public inputs and private outputs. Smoke is local synthetic replay, not a GPU run. Keep local JSONL local: the worker cannot read the laptop filesystem. No arbitrary Hub IDs, user-code execution, new methods, Runpod, remote checkpoint continuation or automatic uploads of local data.
- **Preset:** Custom is the normal editing mode. The optional HF course reference loads the existing mbpp-hf.yaml recipe after showing a change summary. Compare resolved fields, not the preset label. Editing reference values shows deviations without disabling independent training. Do not equate reference alignment with certificate eligibility.
- **Evaluation:** keep the existing Fundamentals scorer and verified source rules separate. Do not infer a supported protocol from the provider, attach it automatically to custom runs, or score a 0.6B candidate against the 1.7B baseline. Explain unavailable evaluation without blocking training. Existing eligible runs retain their evaluation path.

```mermaid
flowchart TD
  A[Library or Spectrum promotion] --> D[Editable training recipe]
  P[Optional course defaults] -->|Review changes first| D
  D --> C[Shared operation compatibility]
  H[Local or HF Jobs capabilities] --> C
  C -->|Reference differs| I[Informational note]
  C -->|Unsupported| B[Inline reason and repair]
  C -->|Supported| R[Review pinned inputs, destination and cost]
  D --> S[Save draft without approval]
  R -->|Explicit confirmation only| W[One training worker]
  W --> K[Verified checkpoint]
  K --> E[Separate evaluation eligibility and approval]
```

## Dashboard wireframes

Illustrative states, not measurements or live availability. Use the [dashboard design system](dashboard-ui.plan.md#design-system), shared InfoHint and existing controls.

### A. Analysis → builder

```text
Model Analysis    Qwen/Qwen3-0.6B · c1899de289…    Local scan
Spectrum · top 25% per family · 44.6% of weights trainable
[Save selection]   [Promote to training →]   ⓘ Opens a draft only

Run builder                                      [Save draft]
Experiment [MBPP parameter efficiency]   Run [SFT · Spectrum 25% · Seed 42]
Preset     [Custom experiment ▾]         [Compare with course reference]

Starting weights ⓘ  [Qwen/Qwen3-0.6B · c1899de289… ▾]  [Refresh]
SFT selection       [Spectrum 25% · 98df4ca1 ▾]        [Inspect]
Optimizer           [AdamW ▾]        Dataset [MBPP teacher traces ▾]

Execution            [Local] [HF Jobs ✓]        [Quick ✓] [Development]
✓ Training supported by worker                  GPU fit not verified
ⓘ Course reference uses Qwen3-1.7B.            [View differences]
  Course evaluation unavailable for this model.
```

Show the pinned identity in analysis, saved selections, promotion, restored draft and review. Keep one Save draft action. Reproduce the screenshot with two buttons on a fresh build and after a denied switch; source currently shows one DraftBar. Check mounting, stale assets and error rendering before assigning a cause.

### B. Search starting weights, not output labels

```text
Starting weights   [Search models and checkpoints…] [Refresh]
BASE MODELS
  Qwen/Qwen3-0.6B     c1899de289…     Downloaded · selected
  Qwen/Qwen3-1.7B     70d244cc86…     Hub · requires new mask
TRAINED CHECKPOINTS
  MBPP Full SFT       aa4ef5…         Local full SFT only ⓘ
[Open model library]

Change starting weights?
The current mask belongs to a different revision. Saved masks are not deleted.
[Cancel]  [Switch to full SFT]  [Analyze new weights]
```

Merge supported remote references with the model library and verified checkpoint catalog. Deduplicate by model plus revision or checkpoint digest, not display name. Distinguish downloaded from remotely accessible; no local download required for remote full SFT. Preserve local continuation checks. Cancel preserves the entire draft; a provider change alone must never drop a mask.

### C. Name and store the output

```text
Output checkpoint name ⓘ  [qwen3-0.6b-mbpp-sft-spectrum25] [Regenerate]
  Display label only. Does not select weights or create a Hub repository.
Private HF destination   [Search or enter owner/repo… ▾]   [Refresh]
  owner/mbpp-spectrum25    Empty · write check pending
  owner/mbpp-full          Unavailable · already contains weights
  [Create private repository ↗]            [Check access]
Training GPU [Select GPU ▾]     Timeout [30 min]    Budget [USD 3]
[Review training cost]                         No job submitted
```

- Generate labels from the actual model, task, method and selection. Examples: qwen3-1.7b-mbpp-sft-full, qwen3-0.6b-mbpp-sft-random25-seed42 (only if the reference cutoff is known), or custom plus short mask ID. Never infer a cutoff from the trainable fraction. Preserve manual names across edits and restore; warn non-blockingly on an apparent size mismatch. Regenerate is explicit. Keep the existing 100-character label limit and separate repository syntax.
- Discover only user-owned destinations visible to the existing credentials. Listing is not proof of write access. Allow manual entry and refresh when discovery is limited; distinguish unknown, denied, nonempty and verified. Link out for creation, never create, overwrite, delete or broaden token scopes implicitly. Recheck private, empty, owner, writer access and revision at review and before submission.
- Show blockers beside their fields, not just a global banner. Example: “Local JSONL is not available on HF Jobs. Choose MBPP traces or stay Local.” A disabled action needs a keyboard-accessible reason. Support mobile stacking, light/dark/system, Escape, focus return, status announcements and reduced motion.

## Implementation checklist, in dependency order

1. **Shared compatibility and recipe resolution**
   - [x] Define a pure operation-specific decision in Python. config/ owns recipe and preset defaults; execution/ describes worker capabilities; pipeline/builder.py composes these for Python, CLI and POST /api/builder. Replace the blanket guard in pipeline/quotes.py with the same decision. Recheck at dispatch, not just in React.
   - [x] Extend the versioned preview with per-operation status, typed issues (code, field, reason, remedy), reference deviations and outstanding live checks. Example: training supported, destination unchecked, course evaluation blocked by model mismatch. Parse with Zod in api/client.ts. Ignore stale responses after edits or root changes.
   - [ ] Preserve existing YAML, saved drafts and historical receipts. Resolve course defaults explicitly; store the actual recipe, not an implicit dependency on a preset. Separate optional evaluation metadata from required training hardware. Keep the current Quick validation and remote split constraints until verified independently.
2. **Worker and remote review**
   - [ ] Trace model and optimizer through input pinning, bundle, launch, preparation, training, upload and receipt import. Verify the pinned mask, shapes and parameter count before training. Never use laptop paths on the worker. Preserve GPU-required placement, checkpoint retention and worker-only prepared data.
   - [x] Separate training from course-only protocol checks in review, worker and run detail. Keep secrets out of drafts, logs and receipts. Invalidate approval on changes to reviewed inputs, account, hardware, price, destination or expiry. Keep one attempt per explicit approval and no automatic fallback.
3. **Dashboard and discovery**
   - [x] Implement A–C in the shared builder. Replace hardcoded model options and provider guards with the resolved preview. Keep the selection pinned; switching from Smoke to remote visibly selects Quick. Never silently reset experiment identity, optimizer, split, seed or custom label. Do not dispatch while YAML changes await validation.
   - [ ] Reuse model and checkpoint listing. Put read-only Hub discovery behind the repository adapter, with explicit refresh, loading, empty, denied, retry and manual states. Avoid network calls on each keystroke. Never return credentials to React.
   - [ ] Persist one versioned draft with naming intent and selection, not a quote. Restore without dispatch; revalidate stale resources. Allow saving before a repository exists. Make the single save action and inline messages accessible.
4. **Automated verification**
   - [ ] Run `make check` with synthetic receipts, tiny model fixtures and fake Hub, clock and hardware. Exercise both model sizes, both optimizers, full, Spectrum and matched random, Quick and Development. Verify equal decisions across Python, CLI, API and packaged worker. Cover incompatible masks, changed pins, missing GPU, invalid split, local JSONL, occupied or unauthorized outputs, expired approval and unsupported evaluation.
   - [ ] Run `make web`. Test promotion → provider switch → save → restore, one Save draft button after failed and successful switches, manual naming, confirmed model replacement, cancel, stale discovery replies, keyboard navigation and no submission calls. Ensure the original 1.7B workflow still works.
5. **Manual acceptance without paid compute**
   - [ ] Promote a saved 0.6B Spectrum selection. Choose HF Jobs / Quick. Expect the same model revision, mask ID, trainable count and optimizer, plus a course deviation note, not the old blocking banner.
   - [ ] Enter a custom label, save without an existing destination, reload and restore. Expect one draft and the same label. Select a different model and cancel; verify the mask survives. Repeat with the matched control and verify its own ID.
   - [ ] Using fixture destinations, verify occupied and denied entries cannot proceed, manual entry works, and an eligible empty destination reaches cost review only. Verify unavailable evaluation is explained. Check desktop and narrow layouts. Stop before paid confirmation.

**Open question:** Which additional remote datasets or scoring protocols merit support after this path is verified? Defer until there is a concrete transport and evaluation contract.

**Evidence:** `make check` passed (285 tests, lint, types and lock); `make web` passed (34 tests, type-check and production build). Quote fixtures cover both sizes, profiles and optimizers. The worker fixture uses a tiny CPU layer, simulated CUDA, trainer and Hub, including 0.6B Spectrum/AdamW and random/Adafactor. The dashboard fixture checks promotion, manual naming, cancellation, destination status, one save action and restoration. These checks do not establish live GPU fit, actual Hub permissions or visual acceptance. Discovery lists up to 100 personal model results; enter other destinations manually. Automatic names are derived at review, while drafts retain a nullable manual override. A real GPU smoke test requires separate authorization. After acceptance, document in [the handbook](../handbook/README.md) as `custom-hf-training.md`.
