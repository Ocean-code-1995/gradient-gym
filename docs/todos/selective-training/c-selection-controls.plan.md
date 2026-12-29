# Checkpoint 1.2.5c · Reusable parameter selection and matched controls

**Offline implementation · manual acceptance pending.** [Roadmap and shared checks](../README.md#checkpoint-125--model-analysis-and-selective-training) · [Architecture](../../architecture.md#model-analysis-and-selective-training-proposed)

**Problem.** A cheaper run alone cannot show whether ranking helped. Turn [the preview](b-analysis-workspace.plan.md) into an explicit selection and optionally generate controls with the same module families and trainable budget. No training or billing here.

```mermaid
flowchart LR
    A["Inventory"] --> B["Full"]
    A --> R["Block range or family preset"]
    R --> F
    R --> M["Custom edits"]
    C --> M
    M --> F
    M --> D
    A --> C["Ranked by family"]
    S["Verified scan"] --> C
    C --> D["Selected counts and fixed weights"]
    D --> E["Seeded sampling without replacement"]
    B --> F["Selection manifest"]
    C --> F
    E --> F
```

## Policy contract

Use one canonical resolver for preview, YAML, CLI and remote validation. Proposed recipe fragments, not current inputs:

```yaml
training:
  method: sft
  selection:
    strategy: full
---
training:
  method: sft
  selection:
    strategy: spectrum
    analysis_id: scan-example
    top_percent: 25
    include_embeddings_and_head: true
---
training:
  method: sft
  selection:
    strategy: random
    match_selection_id: selection-example
    seed: 42
```

Do not expose a misleading trainable_fraction. Spectrum selects floor(family count × top_percent / 100) by descending score, then canonical name. Use integers 1–100, show zero-rounded families explicitly and reject an empty projection selection. Top 100% of eligible matrices need not equal full training. Explicitly include the embedding and head to mirror [upstream YAML](https://github.com/QuixiAI/spectrum/blob/main/spectrum.py); deduplicate aliases. The projections-only variant is a separate policy. Record policy and exceptions.

A matched random draft inherits the inventory, fixed inclusions and family quotas from the target, not its rankings. Sample from canonical candidates without replacement, independently of training RNG. Allow overlap with Spectrum; forcing disjoint sets would bias the control. Match by family and size with exact unique parameter counts on Qwen. Reject impossible matches; any future tolerance must be declared before results. Log when a quota leaves no choice and flag identical masks.

```text
Example only     Full SFT    Ranked    Random
Module 01           ■           ·         ■
Module 02           ■           ■         ·
Module 03           ■           ·         ·
Module 04           ■           ·         ■
Module 05           ■           ■         ·
Module 06           ■           ·         ·
Module 07           ■           ·         ·
Module 08           ■           ·         ·
■ trainable   · frozen     one family, equal sizes

Parameter selection   [Full] [Spectrum ✓] [Random]
Analysis              scan-example     Top per family [25%]
☑ Create matched random controls
  Families ✓   Unique parameters ✓   Embedding policy ✓
  Selection seeds [42, 43, 44]    Training seed [42]
4 proposed drafts: 1 Spectrum + 3 random
[Inspect masks]                       [Review experiment costs]
```

Default controls off. Suggest controls for ranking studies (Spectrum, future gradient importance or alternative selectors), not base vs Full, SFT vs DPO, learning rates or optimizers. The existing full run is not silently added to a quote.

## Five ways to select projections, plus the Full baseline

| Workflow | Reproducible rule |
|---|---|
| A · Spectrum | Ranked per-family cutoff with explicit embedding policy. |
| B · Block range | Inclusive indices and named families. Compare 0–6, 10–16 or 21–27 on Qwen3-1.7B. Last-N is a resolved range. |
| C · Module families | Apply selected families across all blocks. Serialize as a range spanning the inventory. Q + V across 28 blocks selects 176,160,768 parameters without embeddings. |
| D · Random | Match a saved target, including a custom one. Recompute quotas from the final mask. Show overlap. |
| E · Spectrum-assisted manual | Clone a frozen Spectrum recommendation, add or exclude specific matrices and save a distinct Custom selection with its lineage. |

```text
Block range    00 ─────────────●════════●── 27
From [18]   To [25]     [All blocks]
[✓] Attention  [✓] Q   [✓] K   [✓] V   [✓] O
[✓] MLP        [✓] Gate  [✓] Up  [✓] Down

All blocks · family picker (Qwen3-1.7B)
[✓] Q 117.4M   [ ] K 58.7M   [✓] V 58.7M   [ ] O 117.4M
[ ] Gate 352.3M   [ ] Up 352.3M   [ ] Down 352.3M
```

Proposed YAML: last seven blocks, attention only; then the [workspace override example](b-analysis-workspace.plan.md) assuming the saved Spectrum-25 mask contains block 03 Down but neither added Q.

```yaml
training:
  method: sft
  selection:
    strategy: block_range
    start_block: 21
    end_block: 27
    module_families: [q_proj, k_proj, v_proj, o_proj]
    include_embeddings_and_head: false
---
training:
  method: sft
  selection:
    strategy: custom
    based_on: selection-example
    include:
      - model.layers.24.self_attn.q_proj.weight
      - model.layers.25.self_attn.q_proj.weight
    exclude:
      - model.layers.3.mlp.down_proj.weight
```

**Assisted editing contract.** Resolve the immutable parent on the same model revision and inventory. Apply canonical additions and exclusions to its eligible projection set; inherit its embedding policy. A blank Custom draft starts with no projections, no parent and explicit embedding policy. Require at least one projection before saving. Preserve original scan, cutoff and scores. Normalize edits relative to the parent so toggling back removes an override. Reject overlapping, ineligible, unknown or stale names, conflicting aliases, cyclic references and invalid ranges. Never silently reapply edits to another recommendation.

Persist the resolved names/shapes/counts and a reproducible recipe with parent fingerprint and sorted changes. Distinguish the effective mask hash from recipe provenance. Saving creates an immutable version. Changing the mask invalidates dependent quotes and requires fresh controls; existing records remain readable. A modified mask is **Custom derived from Spectrum**, never a pure Spectrum result.

## PR 03 · Selection backend and reproducible masks

- [ ] Extend the full-only schema with Spectrum, random, block_range and custom. Use inventory-only resolution where scores are unnecessary. Expose the same resolver to the editor, API, CLI and YAML.
- [ ] Resolve names and aliases into a signed-off immutable manifest: model digest, policy, scan or target ID, algorithm version, seed, quotas, fixed inclusions, unique counts and selection hash.
- [ ] Support reviewable draft generation through shared operations. Preview differences and stale or impossible matches. Do not auto-submit a batch.
- [ ] Extend the PR 02 preview resolver. Verify the pinned PR 01 top-25/50 fixtures, rounding, tie policy and single counting of shared embeddings. Until PR 05, reject non-full training dispatch even if a draft validates.
- [ ] Offline tests: seven of 28 per family, uneven sizes, duplicate aliases, ties, zero rounding, 100%, impossible budgets, shuffled inventory, duplicate seeds, deterministic replay and no mutation of training RNG.
- [ ] Manual: resolve the example YAML and reopen the saved selection by ID without a browser. Verify exact names and fingerprints.

## PR 04 · Interactive editor and manual overrides

Implement the [editor wireframes](b-analysis-workspace.plan.md#interactive-editor--shared-design-for-pr-04). When the user changes a cutoff or preset with edits, keep the old parent and draft intact until a decision:

```text
Change Spectrum recommendation?
Your current selection contains 2 manual adjustments.
A new cutoff creates a new recommendation.
[Cancel]  [Save current]  [Reset & apply]
```

Cancel restores the previous controls. Save current persists a separate version, then opens the new recommendation only on success. Reset & apply explicitly discards the edits. Never transfer overrides automatically; ignore late replies for prior drafts.

- [ ] Wire plan B edits through preview, save, reopen and clone. Verify parent immutability, bulk edit parity, invalid ranges, empty masks and version conflicts.
- [ ] Offline UI tests: individual, bulk, range and assisted edits, tri-state checkboxes, keyboard and touch, undo/redo, unchanged score shading, failed save, stale replies and all three cutoff choices.
- [ ] Manual: edit the illustrative Spectrum mask, save it, reload via CLI and verify 50 matrices, 659,292,160 unique trainable parameters and identical mask hashes. Reset to the parent and confirm 49 matrices. Regenerate controls against each target separately.
- [ ] Manual: reproduce the four-draft example, inspect the three masks, confirm 49/196 and identical parameter counts, change the target and see stale controls invalidated. Expect zero job submissions.

**Evidence:** [Offline review and limitations](quick-review.md). Checklists remain acceptance criteria, not claims of live verification. After acceptance: `docs/handbook/c-selection-controls.md`.
