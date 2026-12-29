# Dashboard sub-plan · Run experiments from the browser or terminal

**Core workspace merged in #1, Explorer in #2 and HF Jobs in #3. Full UI acceptance remains open.** This plan owns UI scope, wireframes and acceptance. The original proposal is historical context.

[Dashboard proposal](dashboard-proposal.md) · [Roadmap](README.md#dashboard-implementation-track) · [Architecture](../architecture.md#optional-training-dashboard) · [Checkpoint boundaries](certificate-1-checkpoint-1.architecture.md)

## The problem

A read-only dashboard lets someone spot a promising checkpoint but sends them back to YAML and the terminal to evaluate it. Instead, select **Evaluate** on the saved run, choose the checkpoint and benchmark, review the settings and see the results appear next to the original run. No retraining, command lookup or manual file transfer.

The same principle applies from the first dataset check onward. Every user-facing Gradient Gym experiment operation and option should be available through both interfaces. The terminal remains independently usable. This is not a web shell: installing dependencies, starting the dashboard itself, developer Make targets and arbitrary system commands are outside the experiment surface.

## Design system

Design for an ML engineer reading curves and comparing runs for hours. Use graphite surfaces, restrained mint accents and a chart-led layout, distinct from the inference gateway’s indigo, rounded panels. Use a small geometric G with a descending optimization curve that remains recognizable at 20px. Avoid decorative gradients, glows, glass effects and grids of redundant cards. Wireframes show hierarchy, not literal borders or icon glyphs.

### Theme tokens

Default to Dark on first use. Offer Light and System, remember the selection locally and follow OS changes only in System mode. Apply semantic tokens to charts, overlays and form controls as well as the page. Use dark ink on mint buttons and white on emerald. Check contrast in both themes, including hover, selected and focus states.

| Role | Dark | Light |
|---|---|---|
| Canvas / sidebar | `#101214` / `#141618` | `#F7F8F9` / `#F0F2F4` |
| Surface / elevated | `#191C1F` / `#202428` | `#FFFFFF` / `#F0F2F4` |
| Subtle divider | `#2B3035` | `#E1E5E8` |
| Primary / secondary text | `#F2F4F5` / `#A0A8B1` | `#171A1D` / `#626B76` |
| Accent / hover | `#5EE9B5` / `#80F2C8` | `#087F5B` / `#066649` |
| Warning / error | `#F5B85B` / `#F07882` | `#915400` / `#B52840` |

Reserve accent for primary actions, selection, focus and key data. Use stronger boundaries than decorative dividers where needed to identify controls. Pair status colors with text and icons.

### Typography, layout and motion

- **Geist** for interface text. Size/weight: page title 24/600, section 16/600, navigation 14/500, body 14/400, labels 13/500 and metadata 12/400. **Geist Mono** for tabular metrics (28/500 for primary values), model IDs, revisions, YAML and logs (13/400). Keep live numbers aligned without shifting surrounding content.
- Use a persistent 220px sidebar collapsing to a labeled-on-focus 60px rail, a 56px header and 24–32px page padding and section gaps. Space related controls by 8–16px. Use 6–8px corners on fields and buttons, 10–12px on panels, 1px dividers and shadows mainly for overlays. Collapse navigation into a drawer on narrow screens.
- Give Overview one aligned summary row and a prominent live chart. In New run use segmented choices for short option sets, searchable resource selectors, collapsible advanced groups, inline errors and a sticky summary that stacks below fields on narrow screens.
- Use compact, sortable tables. Open model, dataset, checkpoint and experiment details in a right-hand drawer, preserving filters, selection and scroll. On mobile use a full-width overlay. Restore focus on close; separate destructive actions from the primary action.
- Use CSS transitions: 120ms hover, 150ms menus/tooltips and 200ms drawers. Respect reduced motion. Use stable skeletons while loading, brief copy confirmations and unobtrusive completion messages. Never animate away errors or trigger layout jumps on incoming data.

```text
Library / Models                         Details drawer                 ×
[Search…] [Source ▾] [Status ▾]           Qwen3-1.7B · Ready
                                         [Use in experiment]
› Qwen3-1.7B    3.5 GB   Ready           Architecture · Precision · Context
  Qwen3-4B      8.1 GB   In use          Source ↗    Revision a84c21f… [Copy]
  Custom SFT    3.5 GB   Ready           Referenced by 6 experiments
                                         ─────────────────────────────────
                                         [Delete local model…]
```

### Chart conventions

Use one ECharts theme per appearance mode. Dark series tokens: training mint `#5EE9B5`, validation lavender `#B39DFF`, learning rate blue `#70B7FF`, gradient norm amber `#F5B85B`, memory cyan `#46CDCF`, regression coral `#F07882` and baseline grey `#9099A5`. Use darker contrast-tested equivalents on light surfaces. In multi-run comparisons assign stable colors by run instead, distinguishing metrics with labels, line styles and markers.

Use thin lines, quiet grids, explicit units, no decorative fills and visible markers for sparse validation. Link crosshairs only across compatible stages and axes. Never interpolate missing validation values in tooltips. Offer raw data, keyboard-accessible summaries, expansion, reset zoom and PNG/SVG export. Smoothing defaults to zero; label it when enabled and preserve raw values in tooltips and reports.

```text
Metrics    Configuration    Checkpoints    Logs    Hardware
Loss ⓘ                    ─ Training   ◆ Validation   [Expand]
                          Step 1,240 · Epoch 2.46
                          Train 0.8462 · Validation 0.9214
X-axis [Step ▾]    Smoothing [0.0]    [Reset zoom] [Export ▾]
```

### Frontend tools

Use Tailwind CSS with token-styled shadcn/ui and Radix primitives, Lucide React icons and locally available Geist fonts. Add TanStack Table for resource grids, React Hook Form for recipe editing and Zod for runtime boundary validation as those features land. Keep form feedback aligned with Python contracts; do not duplicate training policy in TypeScript. Reuse the existing Vite, React, TypeScript, TanStack Query and ECharts design.

## One workspace, six views

**Overview · Library · Live Training · Experiments · Evaluation · Model Analysis**. The header offers New run, Operations and Hardware from every view. These are shared controls, not extra pages. Keep the selected run, stage and checkpoint visible across views. Deep links restore context without triggering actions. All mock values below are illustrative, not measurements or certificate results.

**First implementation boundary.** Deliver the [Checkpoint 1 workspace](#checkpoint-1-workspace) across selected milestones. The remaining designs are the broader product backlog. No inference serving, account administration, shell, file explorer, marketplace or cluster scheduler.

## Checkpoint 1 workspace

This is the required subset of UI 1–8, not eight complete milestones. The [parent plan](certificate-1-checkpoint-1.plan.md#acceptance-checklist) owns the end-to-end acceptance gate. Keep terminal-only use independent, but require an actual browser walkthrough before declaring the checkpoint complete.

```text
MBPP · Full SFT      [Quick | Development]    [Local · Auto]    [Review →]
Qwen3-1.7B @ revision   Teacher traces @ revision    GPU required
[Validate] [Prepare] [Inspect labels ⓘ]     Train 346 / Validation 39
─────────────────────────────────────────────────────────────────────────
Base evaluation ✓  →  Training ●  →  Saved candidate  →  Paired evaluation
Step 50     Train loss 0.94     Val loss 1.02     Device MPS   [Cancel]
Loss ⓘ         ╲_____────────── training
                      ◆     ◆   validation at measured steps only
─────────────────────────────────────────────────────────────────────────
[Evaluate saved model]   [Compare to base]   [Replay report]   [Export]
Development · exploratory      Base 52%     SFT 60%      Δ +8 pp
95% paired interval [−2, +18] pp    Inconclusive    [Review regressions]
```

Illustrative states and numbers, never prefilled measurements. Allow step-by-step execution and a single reviewed run. Show baseline progress or exact reuse identity, launch errors, checkpoint availability and stage-specific retries. Disable final comparison until paired records are complete. Display scoring definition, task count, attempts, protocol ID, interval, better/worse/tied counts and per-task outcomes. Never label a quick run as evidence of improvement.

Use the approved design tokens and ⓘ help now. Start with the MBPP preset, minimal model/data selectors, settings review, run history, live chart and result view. Verify CLI-started runs appear, closing the tab does not stop work, reconnect fills gaps without duplicate points, and re-evaluation does not train. The remaining six-view polish, generic Library management, destructive cleanup, cloning, capacity forecasting and research panels stay on the later backlog.

### Overview

```text
Gradient Gym                      [Hardware · MPS] [Operations · 1] [+ New run]
───────────────────────────────────────────────────────────────────────────────
Overview        Runs 24       Models 4       Datasets 6       Managed 84 GB
Library
Live Training   Active · Qwen3-1.7B / Full SFT
Experiments     █████████████████░░░░░░░░ 68%    Loss .843   Val .912   ETA 14m
Evaluation                                                    [View live →]
Model Analysis
                Recent experiments       Method       Score     Time    Status
                mbpp-full-001            Full SFT     71.2%      48m    Done
                mbpp-lora-002            LoRA         70.8%      24m    Done
                mbpp-spectrum-003        Spectrum     73.4%      31m    Done
                [Compare experiments]                       [View all runs →]
```

## Library

Use one catalog, scoped to the selected host. Distinguish remote references, shared cache entries, externally owned files and managed copies. Ready means verified files are available on that target, not that a training recipe fits in memory.

### Models

```text
Library       [Models]    Datasets    Checkpoints    Storage       [+ Add model]
[Search models…]                                   [All sources ▾] [All types ▾]
Model / revision           Params    Size      Source          Status
Qwen/Qwen3-1.7B · a84c21f    1.7B    3.5 GB    Hugging Face    Ready
                                      [Details] [Use in experiment] [⋯]
Qwen/Qwen3-4B · c472ab1        4B    8.1 GB    Hugging Face    In use
                                      [Details] [Use in experiment] [⋯]
Local/custom-model              3B    6.2 GB    Local           Ready
                                      [Details] [Use in experiment] [⋯]
3 models · 17.8 GB listed                              [Manage storage →]

⋯  View details · Create experiment · Evaluate · Copy ID · Open on Hub
   Delete local model / Unregister external reference
```

Details show the full immutable revision, architecture, parameters, dtype, format, context length, tokenizer, template, license, model card, storage location and referencing experiments where known. Show missing metadata as unknown.

### Add a model without losing the draft

```text
Add model                                            ×
[Hugging Face]   Local model
Model ID ⓘ       [Qwen/Qwen3-1.7B                  ]
Revision ⓘ       [main                             ]
Destination ⓘ    [Local machine                   ▾]
                   [Cancel] [Resolve and preview →]

Review model download                                ×
Qwen/Qwen3-1.7B · a84c21f… · 1.7B · Safetensors
License: Apache 2.0                 [Open model card]
Total files 3.5 GB     Cached 1.2 GB     Needed 2.3 GB
Free disk 182 GB       Access ✓   Space ✓   Format ✓
Training memory depends on the recipe.
                           [Back] [Download 2.3 GB]

Downloading Qwen/Qwen3-1.7B
████████████████░░░░░░░░░ 63%    1.45 / 2.30 GB
28 MB/s · ETA 31s                 [Cancel download]

✓ Download verified      [View model] [Use in draft →]
```

Resolve the requested ref once and bind preview, download and manifest to the resulting commit. Reuse verified files. Distinguish transfer bytes from disk needed for staging; show unknowns honestly. Check access, required files, format and available disk before confirming. Give a remedy for gated access, offline mode or insufficient space. Use server-side credentials only. Stage files privately, verify completeness and integrity, then publish atomically. Interrupted transfers must not become selectable.

For local registration, select an approved source, inspect its metadata and fingerprint it without taking ownership. For remote jobs, allow a pinned reference without downloading locally; verify access on the worker. Never assume a local path exists remotely.

### Datasets

```text
Library       Models    [Datasets]    Checkpoints    Storage     [+ Add dataset]
Dataset                         Examples   Format         Status
MBPP teacher traces                1,380   Agent traces   Validated
                                   [Inspect] [Prepare] [Use in experiment] [⋯]
Internal preference data           8,420   DPO pairs      Validated
                                   [Inspect] [Prepare] [Use in experiment] [⋯]
Customer support traces           12,458   Agent traces   42 issues
                                   [Inspect] [Validate] [View issues]      [⋯]

Add dataset     [Hugging Face]   Local files
Dataset ID      [training-agents-course/mbpp-teacher-traces]
Configuration   [Default ▾]   Split [train ▾]   Revision [main]
                                [Preview schema] [Add dataset →]
```

Keep the source split separate from experiment partitioning. Preview the schema and a bounded, authorized sample before adding. Support registered local JSONL. Preserve raw sources; list prepared variants beneath the source with their fingerprints and references.

```text
MBPP source @ pinned revision
├── A · grouped 90/10 · seed 42 · Qwen tokenizer → Full SFT / LoRA / Spectrum
└── B · all-data 100/0 · seed 42 · Qwen tokenizer → reproduction
```

Reuse only when source, assignments, preprocessing, tokenizer revision, template, truncation and masking match. Show what changed when a variant must be rebuilt.

### Checkpoints

```text
Library       Models    Datasets    [Checkpoints]    Storage
Run [mbpp-full-001 ▾]                      [All] [Best] [Final] [Pinned]
Checkpoint       Step    Val loss    Score     Size      Status
checkpoint-100    100      1.231       —       3.5 GB    Available   [⋯]
checkpoint-200    200      0.981     69.2%     3.5 GB    Available   [⋯]
checkpoint-300    300      0.843     73.4%     3.5 GB    ★ Best      [⋯]
checkpoint-400    400      0.864       —       3.5 GB    Available   [⋯]
checkpoint-500    500      0.912     72.1%     3.5 GB    Final       [⋯]
[Compare selected]                           [Review checkpoint cleanup]

⋯  Evaluate · Compare · Resume · Start new stage · Use for DPO
   Pin / Unpin · Export · Delete checkpoint
```

Identify **best** by the declared validation metric, never a held-out score. No validation means no automatic validation-best label. Distinguish weights for evaluation or a new stage, resumable checkpoints with required optimizer, scheduler, RNG and progress state, and adapters tied to a specific base revision. Check eligibility server-side and explain unavailable actions.

### Storage and deletion

```text
Library       Models    Datasets    Checkpoints    [Storage]
Local machine                                      182 GB free
Models 24.6 GB     Checkpoints 42.8 GB     Prepared data 8.4 GB
Sources 4.2 GB     Temporary files 1.8 GB

Cleanup opportunities                    Estimated reclaimable
Intermediate checkpoints                         21.0 GB  [Review →]
Unused prepared datasets                          3.2 GB  [Review →]
Incomplete downloads                              1.8 GB  [Review →]

Delete checkpoint?                                                ×
mbpp-full-001 / checkpoint-200                   Reclaim ~3.5 GB
Active jobs: none     Dependent adapters: none     Past evaluations: 2
Weights will be permanently removed. Metrics, settings and reports stay.
Restore these weights before evaluating this checkpoint again.
                                      [Cancel] [Delete checkpoint]
```

Count unique reclaimable bytes, not logical size. Exclude shared files and avoid double counting batch selections. Cleanup is review-only by default.

```text
Base model ──┬── Full SFT → checkpoint ──┬── planned DPO stage
             │                          └── historical evaluation
             └── LoRA adapter → evaluation requiring that exact base
```

| Relationship | Policy |
|---|---|
| Managed model, dataset copy, prepared variant or intermediate checkpoint | Preview affected references and delete only an eligible local copy after confirmation. |
| External model or source dataset | Unregister only. Never remove user-owned files or a remote Hub repository. |
| Shared Hub cache | Read-only. Never purge shared files. |
| Active or queued work, required adapter base or pending stage input | Block deletion, show dependent IDs and link to the blocking work. |
| Pinned, best or final checkpoint | Require explicit unpinning or separate removal of default protection before review. |
| Historical run or evaluation | Retain identifiers, configuration, fingerprints, curves, hardware measurements and reports. Mark missing weights unavailable and disable dependent actions. |

Resolve IDs to managed paths on the server. Reject out-of-root paths and symlink escapes. Bind confirmation to the exact selection, ownership, references and protection state. Recheck under the same lock used for acquiring resource leases before deleting. If state changed, refuse and refresh the preview. Report per-item failures and actual reclaimed space; never cascade to dependents.

### Checkpoint retention

```text
Retention ⓘ   ☑ Best validation   ☑ Final   ☑ Last [2]   ☑ Preserve pinned
              ● Review before deletion
              ○ Automatic cleanup after success (later, explicit opt-in)
```

```yaml
checkpoints:
  save_strategy: steps
  save_steps: 100
  retention:
    keep_best: true
    keep_final: true
    keep_last: 2
    preserve_pinned: true
    cleanup: manual
```

Keep the union of protected sets. Never automate deletion after a failed or interrupted run. Automation must pass the same dependency checks as manual cleanup.

## New run

[Checkpoint 1.3 · Compare GPUs](runpod.plan.md#dashboard-wireframes) adds a standalone comparison page and a stage picker that returns to the experiment draft. Refresh and selection are read-only; billing requires a separate review.

[Checkpoint 1.1](experiment-artifacts.plan.md#dashboard-wireframes) owns storage selection, retention preview and the date-filtered Experiment Explorer. [Checkpoint 1.2](huggingface-jobs.plan.md) extends the same run identities to remote workers.

[Hugging Face Jobs](huggingface-jobs.plan.md) owns the planned stage-specific GPU selectors, paid review, live remote losses and reconnect behavior in this workspace.

Open from Overview, **Use in experiment** or **Clone settings**. Adding a model or dataset opens an inline dialog. Preserve the draft on cancellation, errors and navigation; offer to select the verified resource on return without overwriting newer choices.

```text
New experiment                                [Import YAML] [Save recipe]
1 Model       [Qwen3-1.7B       ▾] ⓘ          Summary · Full SFT / NLL
              [+ Download model]              Train 346 · Validation 39
2 Dataset     [MBPP traces      ▾] ⓘ          Local · Apple MPS · GPU required
              [+ Add dataset] [Inspect]       ✓ Model available
3 Method      [SFT              ▾] ⓘ          ✓ Dataset validated
  Weights     [Full fine-tuning ▾] ⓘ          ✓ Compatible loss
  Loss        [Native NLL       ▾] ⓘ          ✓ Device verified
4 Provider    [Local            ▾] ⓘ
  Device      [Auto             ▾] ⓘ          [Validate configuration]
▸ Hyperparameters  ▸ Retention  ▸ Evaluation   [Review and start →]
[Export YAML] [Copy CLI command]
```

### Configure and inspect

Illustrative review state after preparation; the ⓘ symbol denotes a help button.

```text
Gradient Gym     Overview   Library   Live Training   Experiments   Evaluation   Model Analysis
New run                                           [Import YAML] [Export YAML]
───────────────────────────────────────────────────────────────────────────────
Setup                        Data checks                     Run summary
Recipe   [MBPP SFT       ▾]  [Validate] ⓘ  [Prepare] ⓘ     346 train tasks
Dataset  [Teacher traces ▾]  [Inspect targets] ⓘ            39 validation tasks
Model    [Qwen3-1.7B     ▾]  Task / partition / tokens       No task overlap
Split    [90/10 grouped  ▾]  Prompt     ignored              External test held out
Method   [SFT            ▾]  Assistant  supervised           Local · MPS verified
Loss     [TRL · NLL      ▾] ⓘ                               GPU required
Weights  [Full           ▾]  [Show 10 examples]              [Review training →]
Target   [Local · auto   ▾]  [Check hardware] ⓘ             [Copy CLI] [View YAML]
▸ Advanced: revisions, seeds, template, stage order, optimizer, precision, logging
```

Start with a named preset, a blank draft, imported YAML or a saved run. Use searchable selectors for Hub datasets and registered local JSONL sources. Show the selected revision, schema, split and source before preparation. Offer all supported settings in labeled groups with searchable advanced options; YAML is optional. On small screens stack the same groups in order and keep the next action reachable.

- Use the [MBPP recipe](certificate-1-checkpoint-1.plan.md) as the first preset. Show requested fractions separately from measured task and trace counts. Never imply 90% of groups means 90% of rows.
- A switch to 100/0 explains the loss of validation and offers to remove incompatible scheduling. Do not silently change the recipe. Display incompatible losses with reasons and valid alternatives. Preserve invalid imported values until corrected.
- Show the exact labels and masks produced by the training collator. Sample the display, not the dataset-wide checks. Changes to a dependency invalidate affected previews and the launch confirmation.
- Review the resolved settings, differences from the preset, dataset fingerprint, destination, hardware, expected outputs and any cost uncertainty. Only **Start training** submits work. Transition to the existing live chart for the returned run ID. Never claim a remote GPU was verified from a local probe.

### Evaluate without retraining

```text
Run sft-014     Completed     [Clone settings]    [Evaluate] ⓘ
Checkpoint [step 450 ▾]   Benchmark [MBPP ▾]   Baseline [Base model ▾]
Protocol   [View task set, attempts, prompt revision, seeds and metrics]
Target     [Local ▾]      [Review evaluation] → [Start evaluation]
────────────────────────────────────────────────────────────────────
Evaluation ev-021 · source sft-014 / step 450       112 / 257 tasks
[Progress]    [Paired results]    [Regressions]    [Export report]
```

Offer only persisted, loadable checkpoints. Explain unavailable choices. Create a separate evaluation ID referencing the immutable checkpoint, benchmark revision, settings and optional baseline. Re-evaluating never overwrites a prior result. Distinguish development validation from final testing and require acknowledgment before exposing a held-out benchmark.

Stream task progress. When complete, open Evaluation with the new result selected. Read the same stored scores, paired intervals and regressions as the CLI; link back to the source run and add the result to Experiments. Show mismatched task sets or protocols as non-comparable with a reason. Never plot partial scores as final evidence.

## Monitoring and analysis

### Global operations

```text
Operations                                                    ×
↓ Download Qwen3-4B      ███████████░░░░░░ 63%   5.1/8.1 GB  [Cancel]
● Train mbpp-full-001    ███████░░░░░░░░░░ 42%   Epoch 2/4   [Open →]
✓ Prepared MBPP          1,380 examples                      [Inspect]
✓ Evaluated mbpp-lora-002                                    [Results]
```

One durable operation history covers acquisition, preparation, training, evaluation and cleanup. Use operation IDs even before a run exists. Show the current stage when no trustworthy percentage exists. Keep cancellation available only while safe. Selecting an item restores its context.

### Hardware and training feasibility

```text
Hardware ⓘ      Local · Apple Silicon / MPS     Estimated available 48 GB
Weights         3.4 GB       Gradients         3.4 GB
Optimizer      13.6 GB       Activations       6–10 GB
Overhead        2–4 GB       Training total    28.4–34.4 GB
██████████████░░░░░░ 59–72%   Likely feasible, not guaranteed
[View assumptions]                              [Review small dry run]

Alternative state: estimated requirement exceeds budget
  Reduce microbatch 4 → 1 · Enable gradient checkpointing · Consider LoRA
                                           [Review suggested changes]
```

Start with actual diagnostics and disk space. Add forecasts only after trainer measurements exist. Recompute for model, trainable subset, precision, optimizer, sequence length, microbatch and checkpointing. Distinguish Apple unified memory from per-device CUDA memory. Show unknown for unsupported recipes, not a false pass. Never auto-apply suggestions or start a GPU probe from rendering.

### Live Training

```text
┌──────────────────────────────────────────────────────────┐
│  Gradient Gym                         ● Training active  │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  Qwen3.5-2B · SFT + Spectrum             Epoch 2/3      │
│  ███████████████████████░░░░░░░░░░░░░░       63%        │
│                                                          │
│  Train loss     Val loss     GPU memory    ETA           │
│  0.846          0.921        34.2 GB       12m 34s       │
│                                                          │
│  Loss ⓘ                                                  │
│  ┌────────────────────────────────────────────────────┐  │
│  │ ╲                                                  │  │
│  │  ╲  ╲                                              │  │
│  │   ╲   ◆    ◆   ◆             ◆  Validation         │  │
│  │    ╲______________          ─── Training           │  │
│  └────────────────────────────────────────────────────┘  │
│                                                          │
│  Learning rate ⓘ            Gradient norm ⓘ              │
│  ┌─────────────────────┐    ┌─────────────────────────┐  │
│  │    ╱╲               │    │ ╲  ╱╲                   │  │
│  │   ╱  ╲________      │    │  ╲╱  ╲________          │  │
│  └─────────────────────┘    └─────────────────────────┘  │
│                                                          │
│  GPU utilization          Throughput       Tokens seen   │
│  94%                      2,184 tok/s      1.24M         │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

Keep the original [metric definitions](dashboard-proposal.md#2-live-training-dashboard). Show stage, current device, stale connection state and eligible actions (cancel, resume or retry). Plot validation only at measured steps. Missing telemetry is not zero.

### Experiments

```text
Compare compatible runs                        [Clone settings] [View diff]
                         Full SFT         LoRA           Spectrum
Task success               71.2%          70.8%             73.4%
Wall time                    48m            24m               31m
[Learning curves] [Paired intervals] [Cost vs quality] [Regressions]
```

Clone into a new draft, never mutate a historical run. Show differences in data, seeds, hardware and selection budget. Separate incompatible loss axes and show unavailable comparisons with reasons.

### Model Analysis

```text
                    Attention              MLP
Layer          Q     K     V     O     Gate    Up    Down

Layer 00       ░     ░     ░     ░      ░      ░      ░
Layer 01       ░     ░     ▓     ░      ░      ░      ░
Layer 02       ▓     ░     ░     ▓      ░      ░      ░
Layer 03       ░     ░     ░     ░      ▓      ░      ░
Layer 04       ░     ▓     ░     ░      ░      ░      ▓
Layer 05       ▓     ░     ░     ▓      ░      ▓      ░
Layer 06       ░     ░     ▓     ░      ░      ░      ░
Layer 07       ░     ░     ░     ░      ▓      ░      ░

▓ Trainable     ░ Frozen
```

Select a module to see its name, SNR, parameter count and trainable fraction. Show gradients and weight deltas only when recorded. Derive rows and columns from the actual model, not this sample.

## Help at the point of use

Use a shared `<InfoHint topic="training.gradient_accumulation_steps" />` beside settings, actions and unfamiliar metrics. Render Lucide’s Info (ⓘ) as a muted, baseline-aligned button with an accessible name such as “Help for gradient accumulation”. Brighten it on hover and show a visible focus ring. Hover or keyboard focus shows a concise, noninteractive explanation. Click, Enter, Space or tap opens a persistent popover with an example and optional handbook link. Escape closes it and restores focus. Keep help reachable beside disabled controls.

Example: “Accumulate gradients across microbatches before updating the weights. This helps when GPU memory is limited.” In the expanded popover show how four microbatches of two examples give eight examples per update on one device.

Lead with what happens and one consequence. Keep critical warnings and field errors visible without interaction. Use the same help key across forms and review screens; test every key for coverage.

| Control | Example help |
|---|---|
| Group by task | Keeps every solution to a problem in the same split so validation cannot see a training task. |
| Loss | Sets what training optimizes. For SFT, NLL rewards predicting the target tokens. |
| Prepare | Builds and saves the splits and token labels. It does not update model weights. |
| Start training | Creates a run on the reviewed device. Closing this tab will not stop it. |
| Evaluate | Scores the selected checkpoint without changing its weights. Results appear in Evaluation. |
| Validation loss | Measured only at validation steps. A gap means no measurement, not zero loss. |

## Shared operations and parity

Only the hardware probe exists today. These are proposed capabilities, not a promise that command names or endpoints already exist.

| Terminal operation | Browser equivalent | Shared output |
|---|---|---|
| doctor and device overrides | Check hardware | Placement diagnostics or unverified remote plan |
| validate, prepare, inspect-data with sample size | Data checks | Structured issues, manifest, token inspection |
| run with a recipe and overrides | Review and start training, including ordered SFT → DPO when supported | Run ID, stage events, checkpoints |
| Saved-checkpoint evaluation and comparison | Evaluate, compare and export | Evaluation IDs, paired results and reports |
| Status, cancellation, resume or retry as supported | Run actions with eligibility and consequences | Durable state and attempt lineage |

Proposed terminal equivalents for Library and Operations (IDs are scoped catalog references):

```text
gradient-gym models list
gradient-gym models download Qwen/Qwen3-1.7B
gradient-gym models inspect <model-id>
gradient-gym models remove <resource-id>
gradient-gym datasets list
gradient-gym datasets add <huggingface-id>
gradient-gym datasets remove <resource-id>
gradient-gym checkpoints list --run mbpp-full-001
gradient-gym checkpoints pin <checkpoint-id>
gradient-gym checkpoints remove <checkpoint-id>
gradient-gym storage status
gradient-gym storage cleanup --dry-run
gradient-gym operations list
gradient-gym operations cancel <operation-id>
```

Both adapters must preview and confirm destructive actions using the same ownership rules. Apply the same parity requirement to local registration, unpinning, export and retention.

Maintain a small Python operation catalog: stable operation ID, typed input and result, option metadata, help keys, prerequisites and supported actions. CLI and FastAPI adapters invoke the same pipeline functions. Keep defaults, compatibility, path resolution, prompt identity and validation in Python. Render curated forms in React, not a generic JSON editor. Expose capabilities by installed version and target. Test each new public command and option against a matching browser control or an explicit non-experiment exemption.

```text
CLI ──────────────────────────┐
React → FastAPI (HTTP) ───────┴→ Python operations → validation / worker
                                                       ↓
React ← history + SSE ← FastAPI ← persisted events, checkpoints and reports
```

Export a secret-free runnable recipe with explicit overrides and stable source references. **Copy CLI** shows the equivalent invocation and where to save the recipe, e.g. `gradient-gym inspect-data configs/experiments/mbpp-sft.yaml --sample 10`. Distinguish the editable recipe from the immutable resolved manifest. Round-trip both interfaces on the same inputs; warn when a local reference is unavailable on the selected host.

### Execution and failure handling

- Read catalog and history over GET. Use typed POST requests for checks, preparation, submission and cancellation; SSE carries notifications only. No arbitrary shell strings, executable uploads or unrestricted filesystem paths. Use scoped dataset, recipe and checkpoint references. Keep secrets server-side.
- Bind locally by default. Require a local session, validate origin and protect mutations against cross-site requests. No remote browser access by default. Selecting a remote compute provider is distinct from exposing the dashboard remotely. Require explicit confirmation for paid work, including target, budget or unknown cost.
- Validate on the server before dispatch. Return errors with field path, reason and remedy. Bind confirmation to the reviewed configuration and input revisions. Recheck on submission and require review if stale.
- Persist an idempotency key and job identity before dispatch. Duplicate clicks and lost responses recover the same job; intentional repeats get new IDs. Run long tasks outside the HTTP process. Start with one local accelerator job at a time and report contention. Reconcile worker state on reconnect; never blindly restart uncertain jobs.
- Show queued, running, cancelling, cancelled, succeeded and failed separately from connection state. Only confirm cancellation after worker acknowledgment. Keep partial artifacts marked incomplete. Reconnect from the history cursor; deduplicate by run and event ID, not step. Keep validation points sparse and reset the step axis per stage.

## Proposed module ownership

This refines the original [folder sketch](dashboard-proposal.md#5-repository-structure). Create modules only as needed. Use the [React](../../.agents/skills/react-ui/SKILL.md) and [TypeScript](../../.agents/skills/typescript/SKILL.md) conventions.

```text
src/gradient_gym/
  cli/                  terminal arguments and rendering
  api/                  typed routes, session checks, SSE
  pipeline/             shared operations and orchestration
  config/  losses/      recipe resolution and compatibility
  resources/
    catalog.py          registered IDs, revisions, ownership and location
    acquisition.py      Hub downloads, local registration and verification
    dependencies.py     references, protections and leases
    retention.py        checkpoint keep sets and cleanup candidates
    cleanup.py          reviewed deletion and reconciliation
  execution/            worker lifecycle and job control
    devices.py          target resolution
    capabilities.py     hardware identity and supported features
    diagnostics.py      placement checks
    capacity.py         advisory training memory estimates (later)
  artifacts/            manifest.py, fingerprints.py, storage.py
  models/               model construction and loading
  data/                 validation, preparation and tokenization
  training/             trainer integrations
  evaluation/           scoring and comparisons
  tracking/             event history and metric callbacks

dashboard/
  src/
    app/                routes, shell, providers, selected run context
    features/
      overview/         history and entry points
      library/
        models/         inventory, details and acquisition dialog
        datasets/       sources and prepared variants
        checkpoints/    lineage, eligibility and pinning
        storage/        usage and cleanup review
      operations/       global activity drawer
      hardware/         device details and later forecasts
      run-setup/        recipe, data checks, hardware, launch review
      live-training/    status, stage controls and live metrics
      experiments/      comparison and cloning
      evaluation/       checkpoint selection, submission and results
      model-analysis/   module selection visualization
    domain/             pure event reconciliation and chart selectors
      resources/        inventory and reference projections
      operations/       job state and progress projections
      experiments/      draft state and comparison selectors
    transport/          typed HTTP client, SSE, runtime validators
      generated/        generated wire types when available
    ui/
      primitives/       Button.tsx, Input.tsx, Select.tsx, Tooltip.tsx
      feedback/         InfoHint.tsx, StatusBadge.tsx, ProgressBar.tsx, ConfirmationDialog.tsx
      layout/           Sidebar.tsx, Header.tsx, DetailsDrawer.tsx
      data/             MetricValue.tsx, ResourceTable.tsx
    content/            help.ts — typed topic keys, explanations and handbook links
    charts/             theme.ts, LossChart.tsx, ConfidenceIntervalPlot.tsx, SpectrumHeatmap.tsx
    styles/             tokens.css, typography.css, themes.css, globals.css
  tests/                browser flows and replay fixtures
```

Use Vite, strict TypeScript and TanStack Query for history and mutations. Keep unsaved form state local to the workspace; never submit from a render effect. Components consume typed adapters. Validate unknown JSON at the boundary, preserve wire names and narrow versioned event unions exhaustively. UI and charts take props; no direct fetches. Dispose charts and subscriptions on navigation and ignore late results for a previous run. Render model text as untrusted text.

## Delivery and acceptance

For the overlapping parts of UI 1–8, use the [Checkpoint 1.2.6 plans](README.md#checkpoint-126--unified-experiment-workflows) as the implementation and acceptance checklists. This broader design still covers deferred work such as arbitrary dataset acquisition and broader cleanup. [PR 02](unified-workflows/02-model-library.plan.md) covers unregistering library entries and confirmed deletion of managed local model downloads under the storage rules above.

Build alongside the [roadmap](README.md#dashboard-implementation-track). This is the full product UI checklist. The narrower Checkpoint 1 walkthrough above is required first. Use offline synthetic fixtures for contract, type and browser tests. Record separately any explicitly authorized live Hub, GPU or remote checks. Open decisions: worker supervision and provider-specific resume capabilities.

- [ ] **UI 1 · Foundation.** Set up Vite, strict React/TypeScript, six-view navigation, shared controls, accessible ⓘ help and operation contracts. Test keyboard, touch, resizing, help coverage, unknown events and CLI/API error parity. Implement the [design system](#design-system). Verify theme persistence, contrast, focus return, reduced motion and responsive navigation.
- [ ] **UI 2 · Models.** Implement catalog, background acquisition, review, revision pinning and local registration. Simulate gated access, cache hits, insufficient disk, interrupted downloads, invalid checksums and remote-only references. Verify no duplicate transfer or leaked credential.
- [ ] **UI 3 · Datasets.** Add source registration, schema preview, validation, preparation and token inspection. Compare 90/10 and 100/0 fingerprints, grouping and final labels with CLI fixtures. Verify variant isolation and reuse.
- [ ] **UI 4 · Run setup.** Round-trip MBPP YAML and overrides, preserve drafts during additions, check device placement and reject incompatible losses and stale reviews. Require review before starting training.
- [ ] **UI 5 · Execution and Live Training.** Verify the existing dashboard launcher, shared workers, file-backed event journal, FastAPI history and SSE. Test duplicate submission, rejected origins, cancellation, browser closure, restart, reconnect, stage transitions, sparse validation and simultaneous metrics. Run terminal-only without Node or API. Check linked crosshairs, raw versus smoothed values, chart exports and accessible summaries in both themes.
- [ ] **UI 6 · Storage.** Implement checkpoint inventory, pinning, dependency-aware preview and manual removal for all managed resource types. Test external ownership, shared files, stale confirmations, active leases, partial failures, protected checkpoints, preserved reports and truthful reclaimed bytes with disposable fixtures.
- [ ] **UI 7 · Evaluation.** Evaluate a fixture checkpoint without invoking training. Verify separate result IDs, regression cases, paired intervals, task counts and charts against persisted Parquet attempts and the terminal report.
- [ ] **UI 8 · Comparison.** Browse historical runs after refresh, clone a recipe, compare compatible curves and flag mismatched protocols. Test changing one selector leaves the original and prepared data unchanged.
- [ ] **UI 9 · Capacity.** Compare estimates against recorded training peaks; show assumptions, uncertainty and unsupported cases. Test that suggestions never mutate the draft without approval.
- [ ] **UI 10 · Research and retention.** Verify Spectrum counts against saved module reports. Test opt-in post-success cleanup against overlapping keep sets, pins, failures and live dependencies. Keep manual review the default.

For every milestone extend CLI parity tests. Remote monitoring remains conditional on authenticated access, redaction, reconnect tests and optional tracking being disabled successfully.

### Manual acceptance walkthrough

1. Without opening docs, configure MBPP by keyboard, read ⓘ help, try an incompatible loss and recover using the suggested alternative. Switch to 100/0 and verify validation scheduling is flagged.
2. Restore grouped 90/10, inspect ten examples and export YAML. Run the displayed CLI equivalent and compare assignments and labels.
3. Launch a fixture run, close the tab and reopen from Overview. Check one run, accurate device status and separate training and validation points. Open a terminal-started run in the same view.
4. Evaluate a saved checkpoint twice. Confirm two linked evaluations, unchanged weights and the same completed metrics as the terminal report.
5. From a draft, cancel then complete a simulated download. Confirm the original settings remain, the selected revision is pinned and a second request reuses it.
6. In disposable storage, try removing a leased model, unregister an external dataset and delete an unused checkpoint. Verify blocked deletion, intact original files, unchanged historical reports and updated availability.
7. Switch between Dark, Light and System. Reopen the app, inspect a resource on a narrow screen, dismiss its drawer and open ⓘ by keyboard. Confirm focus returns, the table retains its filters and no live metric shifts adjacent labels.

After explicit user acceptance, publish verified workflows in `docs/handbook/dashboard.md`, link from the [handbook](../handbook/README.md) and retain remaining work in the roadmap.
