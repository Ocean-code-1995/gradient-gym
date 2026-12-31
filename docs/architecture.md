# Gradient Gym architecture

[Overall plan](todos/overall-plan.md) · [Implementation checklist](todos/README.md)

## First end-to-end checkpoint

The [first release](todos/certificate-1-checkpoint-1.plan.md) must demonstrate base evaluation, full SFT, live losses, fresh checkpoint reload and paired task-level comparison. The [minimum dashboard](todos/dashboard-ui.plan.md#checkpoint-1-workspace) is a release deliverable, but an optional runtime dependency. Use [persisted contracts](todos/certificate-1-checkpoint-1.architecture.md#boundaries-and-persisted-contracts) for CLI and browser parity. Keep the exploratory validation comparison separate from the frozen course benchmark.

<a id="model-analysis-and-selective-training-proposed"></a>

## Model analysis and selective training

The [offline study review](todos/selective-training/quick-review.md) generates local recipes only. The shipped scope uses cached Qwen3 weights, CPU analysis and reviewed tensor manifests. The Explorer directly pairs compatible candidates through the existing comparison engine; aggregate course reports remain descriptive. The design below includes acceptance targets beyond the offline checks.

[Checkpoint 1.2.5](todos/README.md#checkpoint-125--model-analysis-and-selective-training) extends the [training recipe](../src/gradient_gym/config/models/recipe.py). Analysis is a read of model weights, not a training method. A saved scan supports several percentage previews without a dataset or another decomposition. Full training needs no scan.

```mermaid
flowchart TD
    A["Pinned weights and unique parameter inventory"] --> B["Model analysis: Spectrum"]
    B --> C["Verified analysis artifact"]
    C --> D["Per-family ranked selection"]
    A --> E["Full selection"]
    D -->|Optional matched control| F["Seeded random selection"]
    D --> G["Immutable selection manifest"]
    A --> J1["Inventory-based range or family"]
    J1 --> G
    D --> K["Custom draft with explicit overrides"]
    J1 --> K
    K --> G
    K -->|Match final quotas| F
    E --> G
    F --> G
    G --> H["Worker verifies mask before SFT optimizer"]
    H --> I["Existing experiment writer and reader"]
    I --> J["Generic comparison of selected runs"]
```

| Owner | Handoff and invariant |
|---|---|
| Model analysis and artifacts · A | Inventory tied aliases once. Persist scores, ranks, shapes and exclusions against immutable weight and scorer identities. Keep scan cost separate from training. |
| Model Analysis UI and selection · B/C | The editor keeps SNR shading independent of the trainable mask. Backend resolves ranked, range, family, custom and matched random inputs into unique tensors. Preview and dispatch share one resolver. Save overrides as Custom with immutable parent lineage and separate mask and recipe fingerprints. Match controls to final family budgets, not original scores. |
| Pipeline, execution and training · D | Route Python, CLI and React/API drafts through the same preflight. Bind approval to a selection hash. Verify observed trainable tensors and optimizer groups, record a receipt and export complete weights. Keep method, loss and selection separate for later DPO. |
| Explorer and comparison · E/F | Extend saved-report operations with selectable references, typed metric availability and compatibility reasons. Rank heatmaps live in Model Analysis, not generic reports. Configuration differences require no paired data; quality contrasts require compatible verified observations. |

Use [dashboard conventions](todos/dashboard-ui.plan.md#design-system): proposed dashboard/src/features/model-analysis owns scan views; features/experiments owns selection drafts and comparison views. Use shared chart adapters, strict validated transport and stable run identity. Inspectors read immutable data; changing a cutoff or reference never mutates history. Model-specific support must be reverified for [FC-05](todos/final-certificate/05-selective-sft.plan.md).

### Implementation boundaries

Follow the [eight-PR sequence](todos/README.md#checkpoint-125--model-analysis-and-selective-training). These are responsibilities, not a requirement to scaffold every file:

- **PR 01 · model_analysis/** — inventory, Spectrum scorer and typed results. Read Safetensors incrementally on an explicit local device. CPU is a supported analysis choice, not a training fallback. Accelerators require numerical and capability checks. Artifacts own persistence and cache verification.
- **PRs 02–04 · selection/** — expose a read-only ranked preview first. Extend the same resolver to full, range, family, random and custom masks. The editor stores drafts, not selection rules. Changing a modified recommendation requires cancel, save or explicit reset; never migrate edits silently.
- **PR 05 · training/ and execution/** — selection verification owns tensor identities, probe selection and mask checks. Training applies the reviewed mask before initialization and verifies optimizer membership and updates without assuming a particular layer trains. Execution validates the receipt. All dashboard labels derive from observed or resolved metadata.
- **PRs 06–07 · evaluation/ and pipeline/** — pipeline verifies artifacts and resolves selected arms. Evaluation computes paired differences from compatible task rows; summary-only results retain their original interpretation. React consumes per-metric eligibility and never infers statistical comparability from run names.
- **PR 08 · experiment recipes and reports** — prove development scoring and row retention before paying for training. Distinguish a missing evaluation from a missing checkpoint. No paid execution is implied by delivery of a recipe.

## Final certificate (proposed)

The [Unit 7 roadmap](todos/final-certificate/README.md) introduces a second task protocol, not a replacement for MBPP. Current [model validation](../src/gradient_gym/config/models/recipe.py) and [remote preflight](../src/gradient_gym/pipeline/quotes.py) do not yet accept the new recipe. Resolve an explicit protocol before quoting a job. Reject mixed model, environment, objective or dataset combinations rather than relaxing existing checks globally.

```mermaid
flowchart TD
    A["CLI / API / dashboard"] --> B["Pipeline: resolve recipe, approvals and run identity"]
    B --> C["DataPipeline: source groups and task manifest"]
    C --> D["Isolated course environment"]
    D -->|Training sources| E["Graded teacher traces"]
    E --> F["SFTPreprocessor: labels and masks"]
    F --> G["SupervisedFineTuning: full or selective"]
    G --> H["Private complete checkpoint"]
    H --> I["Evaluator: paired agent episodes"]
    H -.->|Optional FC-06.1| L["Sample SFT attempts on training tasks"]
    D -->|Reset per attempt| L
    L --> M["Validate and pair graded histories"]
    M --> N["DPO policy with frozen SFT reference"]
    N --> O["Private child checkpoint"]
    O --> I
    D -->|Development or qualification| I
    I --> J["Worker records attempts; comparison aggregates tasks"]
    J --> K["Read-only reports and release review"]
```

| Boundary | Proposed responsibility and handoff |
|---|---|
| Config, schemas and data · FC-01/03 | Distinguish source tasks from graded demonstrations. Split linked sources before generating traces. Validate tool histories and labels independently of storage. |
| Execution and evaluation · FC-02/03 | Share the pinned sandbox and tool protocol across teacher and candidate inference. Keep credentials, gold answers and generated code away from the coordinator. The evaluator returns observations; only the training path turns approved successes into demonstrations. |
| Training · FC-04/05 | Resolve full, Spectrum or matched random parameter selection before building the optimizer. Keep SFT and loss independent of freezing. Export all weights, not just trainable tensors. |
| Pipeline and artifacts · FC-06/07 | Link immutable split, trace, selection, checkpoint and protocol fingerprints to attempts and decision reports. Verify the exact candidate again at release. Public qualification cannot substitute for development scoring or hidden grading. |
| Optional preferences · [FC-06.1](todos/final-certificate/06.1-preference-dpo.plan.md) | Data validation separates permitted graded failures from invalid attempts. Pair fresh SFT histories only within one training task and initial context. Loss validation requires both branches and assistant-only scoring. Training updates the policy, never the SFT reference. |
| Optional RL · FC-08 | Reuse isolation, artifact and evaluation contracts only if separately approved. No RL dependency for SFT. |

Keep Python, CLI and dashboard on the same operations. Extend provider packaging for pinned dependencies without embedding course logic in the Jobs client. Never execute model code on the host. Preserve old runs for replay; changes under `evaluation/` can invalidate existing source fingerprints and require fresh baseline inference for new comparisons.

## Unified experiment workflows

**[Checkpoint 1.2.6](todos/README.md#checkpoint-126--unified-experiment-workflows) · offline implementation.** The dashboard shares one editable recipe across model, dataset, selection and checkpoint entry points. Promotion changes inputs without dispatch. Duplication records copied_from separately from parent weights. Versioned JSON drafts live under the active root in .drafts/ and use a registry lock plus generation checks. Reviews and approvals are not persisted in drafts. The diagram describes the intended workflow; see each plan for remaining acceptance checks.

```mermaid
flowchart LR
  Model[Model reference] --> Analysis[Analysis of pinned weights]
  Analysis --> Selection[Reusable selection]
  Model --> Draft[Run draft]
  Selection -->|Promote to training| Draft
  Data[Dataset and split] --> Draft
  Experiment[Experiment] --> Draft
  Draft --> Preview[Effective configuration and review]
  Preview -->|Submit training job| Run[One execution]
  Run --> Checkpoint[Verified checkpoint]
  Checkpoint -->|New starting weights| Model
  Checkpoint --> Evaluation[Separate evaluation]
  Evaluation --> Compare[Saved evidence comparison]
  Run -->|Duplicate original inputs| Draft
```

| Resource | Example | Identity and handoff |
|---|---|---|
| Model | Qwen3-1.7B | Source plus immutable revision or digest. Multiple verified locations may represent the same weights. |
| Dataset | MBPP Teacher Traces | Source revision, preparation policy, split assignments and fingerprints distinguish inputs. |
| Analysis | Qwen3-1.7B · Spectrum | Bound to the model inventory and scorer. Changing the cutoff reuses scores, changing weights does not. |
| Selection | Spectrum Top 25% | Policy, parent and explicit tensor mask. A mutable label never changes a selection ID or copies weights. |
| Experiment | MBPP Parameter Efficiency | Root-scoped group ID. The name describes a research question, not an output directory supplied by the browser. |
| Run | SFT · Spectrum 25% · Seed 42 | Unique execution ID with recorded configuration and events. Display labels can repeat. |
| Checkpoint | qwen3-mbpp-spectrum-25-s42 | Output with producer, verified weights and optional private Hub revision. Neither its name nor its repository alone identifies the bytes. |

### Model removal and promotion

[PR 02](todos/unified-workflows/02-model-library.plan.md) separates **Remove from library** (reversible listing change, no disk reclamation) from **Delete local weights** (confirmed removal of one managed download). Use shared snapshots read-only and acquire missing revisions into managed storage. Only the backend resolves locations, estimates uniquely reclaimable space and validates ownership. Recheck the confirmed revision, inventory, protections and active or queued leases under lock. Block on uncertainty or changes. Preserve shared blobs, external originals, remote repositories, checkpoints, history, scans and masks. Refresh availability per location and report actual reclamation where measurable.

[PR 03](todos/unified-workflows/03-named-selections.plan.md) names and saves unsaved selections before **Promote to training**. [PR 04](todos/unified-workflows/04-training-builder.plan.md) resolves the exact scoped selection, model and revision into an editable draft. No download, quote, approval or dispatch occurs on promotion. If local weights are missing, keep the draft, explain the blocker and offer explicit recovery; remote eligibility is independent. **Review training** is separate from **Submit training job**, which requires current explicit approval. [PR 07](todos/unified-workflows/07-workflow-integration.plan.md) verifies the transitions and recovery paths.

### Workflow ownership

- **PRs 01–03:** Keep identity fields independent of storage and compute. Catalog references, not copied weights; use scoped filesystem and Hub adapters. Keep analysis, immutable selection policies and editable display metadata separate. A selected ID must resolve to a verified mask for the exact starting weights before review.
- **PR 04:** One draft feeds the form, YAML and normalized review. CLI/API call shared pipeline operations. Project capabilities from configuration, data, method, loss, selection and execution rules, not a second React registry. Keep method, adaptation, trainable scope and objective independent. Only SFT is executable here. Confirm destructive draft changes and invalidate cost reviews on edits.
- **PRs 05–06:** Use ExperimentWriter/Reader and the existing filesystem layout. Separate editable root-scoped drafts and catalog labels from sealed run evidence. Snapshot resolved inputs at submission. Separate evaluation parentage, checkpoint ancestry and copied-from provenance. Duplicate reuses inputs; continue starts fresh optimization from output weights; neither resumes optimizer state. Recompute scores or explicitly review a derived name/shape transfer. No automatic chaining.
- **PR 07:** React owns navigation, focus and draft interaction. Parse typed responses before state updates. Resource IDs and output root determine cache identity. Restoring history or a draft cannot restore credentials, approval or a running subscription. Explicit downloads, training, evaluation and publication are distinct actions; no side effects on navigation.

See the [builder examples](todos/unified-workflows/04-training-builder.plan.md) and [end-to-end walkthrough](todos/unified-workflows/07-workflow-integration.plan.md). Database storage, arbitrary model support, automatic cleanup, new providers and new algorithms remain outside this checkpoint.

## Training compatibility and presets

**[Checkpoint 1.2.7](todos/custom-hf-training.plan.md) · offline implementation.** Jobs training accepts Qwen3-0.6B or 1.7B with AdamW or Adafactor on MBPP teacher traces. Fundamentals evaluation still requires the 1.7B baseline and an explicitly configured protocol. Three decisions are independent: the recipe defines what to train, the provider describes where each operation can run, and a preset supplies optional defaults. A reference difference is not an execution failure. Evaluate training, continuation and scoring separately.

The pipeline combines configuration and worker capabilities into one preview for the dashboard, CLI and Python. Reuse that decision at review and dispatch, then verify the pinned inputs on the worker. Keep live availability, permissions, cost and approval separate from static compatibility. Route Hub discovery through the repository adapter; retain manual destination entry and fresh ownership checks.

Starting weights identify an immutable revision or verified parent. A selection belongs to those exact weights. The checkpoint label identifies a future output for display; a private repository is a separate storage destination. Changing providers preserves training inputs, invalidates reviews and never launches work. Only a confirmed change of weights may clear an incompatible mask.

## Credential and repository boundaries

**Implemented locally · [Checkpoint 1.2.8](todos/hf-credentials-and-provisioning.plan.md).** A process-local settings loader resolves optional credentials independently of recipes. Follow Elumena’s typed settings and conditional validation, but pass secrets explicitly to provider adapters instead of copying file values into the process environment. Local work must not require Hub authentication. Only the training worker receives the writer as its upload secret; never pass it the coordinator or a dotenv file.

The pipeline separates credential status, read-only destination verification, confirmed private creation and paid job submission. The Hub adapter owns SDK calls and one non-retrying HTTP POST for creation (the pinned SDK retries a conflicting operation). The UI receives sanitized status, repository IDs and an opaque single-use two-minute approval. The approval is scoped to the dashboard session, output root and exact personal destination; it cannot authorize compute. A repository created by the writer may not be readable by the coordinator; preserve its ID for recovery, verify both roles and never retry creation implicitly. The existing restricted-writer workflow remains available.

## Guided training workspace

**Implemented · [Checkpoint 1.2.9, PRs 01–06](todos/README.md#checkpoint-129--guided-training-workspace).** The guided steps replace the scrolling layout of [1.2.6 PR 04](todos/unified-workflows/04-training-builder.plan.md), not its single-draft contract. Training is the main entry point. The objective row answers *what to learn*; strategy cards answer *which parameters change*. Only SFT is executable. Spectrum, matched random and manual choices bind saved masks. Future DPO preference data and LoRA adapter configuration belong on different axes; no new runtime methods in this checkpoint.

```text
Training → objective + strategy ─┐
Analysis / Selections → promote ─┼→ One root-scoped draft ↔ validated YAML
Restore / duplicate / continue ─┘            │
                  Model → Data → Training → Compute → Review
                    ↑         Edit any section           │
                    └────── invalidate prior quote ──────┤
                                             explicit confirmation
                                                        ↓
                                            Existing run detail
```

The stepper guides navigation, not execution. Moving between sections cannot reset inputs or start work. Persist only supported recipe fields, profile and existing draft metadata. Keep unvalidated YAML, unresolved strategy intent, focus, step, save status and ephemeral reviews out of the recipe. Separate client edit epochs from saved generations. Restoring a draft cannot restore approval. Preserve the existing pending-attempt recovery mechanism even if a panel unmounts.

### Training folder map

```text
dashboard/src/
├── app/                         AppShell.tsx, Navigation.tsx
└── features/
    ├── training/
    │   ├── TrainingWorkspace.tsx
    │   ├── TrainingNavigation.tsx
    │   ├── strategies/          StrategySelector.tsx
    │   ├── steps/               ModelStep.tsx, DataStep.tsx, TrainingStep.tsx
    │   │                        ComputeStep.tsx, ReviewStep.tsx
    │   └── hooks/               useTrainingNavigation.ts
    ├── experiments/             reuse draft, identity, starting weights and local review
    ├── compute/                 reuse destination, approval, pending attempt and monitoring
    └── Workspace.tsx            reuse versioned saves, duplication and differences
```

Create components only for behavior that needs them; colocate tests. AppShell owns the draft and local review. ExperimentSetup composes steps with BuilderSummary and DraftBar. Compute owns the ephemeral remote review; leaving Compute discards it. Reuse the same normalized inputs and backend operations as the CLI. Python owns compatibility, profile resolution, selection verification, pricing and submission. Validate responses with Zod; React maps issues to steps and renders the reviewed payload, not a second set of rules. The persistent summary distinguishes policy percentage from actual trainable weights. A sticky footer exposes one Save action, Back and the current next action.

Keep repository creation, paid probe, training and evaluation separately confirmed. Validate again at dispatch; never automatically resubmit ambiguous attempts. Preserve the current local-only continuation and provider restrictions. A dedicated Evaluation entry links existing workflows; a new evaluator, merged experiment browser, new providers and memory estimator are out of scope.

### Dataset split editor

**Implemented · [Checkpoint 1.2.10](todos/dataset-split-editor.plan.md).** The Data step binds a shared React editor to the draft’s `data.split`. Track gestures, numeric fields and presets commit one change through the existing draft path. Only unfinished interaction state stays local. YAML, save/restore and review use the same fractions. A split edit invalidates earlier approvals.

The course view keeps the external benchmark outside the bar. Compatible local datasets can reserve an internal test partition. Python owns whole-task allocation, feasibility and effective profile limits. Display requested ratios, Quick requirements and verified counts separately. Never turn a provider switch into an implicit holdout change.

### Training identity header

**Implemented · [Checkpoint 1.2.11](todos/experiment-identity-naming.plan.md).** The Training workspace owns one experiment and run name header above the configuration steps. New dashboard runs start without a selected group. Step 3 retains tags, training seed and independent checkpoint naming. Group and run labels do not select weights, change repository destinations or replace stable IDs.

An editable draft stores a nullable run name. React derives a suggestion from method, selection policy and training seed when the field is null; explicit text stays manual. Resolve a concrete name on a copy for dashboard training review and executable export. Dispatch the reviewed snapshot unchanged. Editing identity invalidates approval. Keep the CLI action fallback, historical manifests and Python group validation intact.

## Live run monitoring

**Implemented in the PR series · [Checkpoint 1.2.12](todos/README.md#checkpoint-1212--live-run-monitoring-and-execution-transparency).** Extend Run Detail for submitted training jobs. Keep three independent signals: what the provider reports, what the worker has confirmed and how fresh the observations are.

1. [Status and lifecycle](todos/live-run-monitoring/01-status-and-lifecycle.plan.md): the Jobs adapter normalizes scheduling reasons and timestamps. The coordinator persists provider observations separately from ordered worker events. Queue time is not runtime. Provider completion does not replace result verification.
2. [Run overview](todos/live-run-monitoring/02-live-run-overview.plan.md): the existing active-view monitor feeds a pure React view model above loss and resource charts. Show measured phases, optimizer progress, next action and stale or interrupted sync. Reconnect observes the same attempt.
3. [Diagnostics](todos/live-run-monitoring/03-expandable-logs.plan.md): an expanded panel requests bounded safe summaries through the authenticated API. Reuse provider snapshots without coupling structured progress to the viewer. Never persist raw output or expose provider credentials.

The overview explains the current state; the existing timeline remains the durable event history. Keep training independent of dashboard availability and avoid assuming every provider exposes the same milestones.

## LoRA adaptation

**Implemented · [Checkpoint 1.2.13](todos/README.md#checkpoint-1213--lora-and-interactive-adapter-configuration).** SFT defines the learning objective; LoRA defines how weights change. Full and saved-mask strategies train original parameters. LoRA freezes the base and adds trainable factors. Do not represent adapter parameters as an unfreeze mask or register another trainer.

```mermaid
flowchart LR
  UI[SVG explorer and placement] --> P[Shared preview]
  CLI[CLI and YAML] --> P
  I[Pinned module inventory] --> P
  P --> R[Resolved selection and approval]
  R --> T[PEFT inside existing SFT]
  T --> A[Reusable adapter and base identity]
  A --> M[Verified merged candidate]
  M --> E[Existing evaluator and paired comparison]
```

- [Contract](todos/lora/01-configuration-and-budget.plan.md): config validates intent; selection resolves exact modules and unique counts. Pipeline binds the reviewed model revision, shapes, settings and digest. Workers recheck the loaded base. Metadata preview requires no Spectrum analysis.
- [Training](todos/lora/02-peft-training.plan.md): lazy PEFT injection precedes trainer construction. Verify trainable identities, gradients, optimizer membership and changes. Keep the existing data, loss, device and lifecycle contracts.
- [Explorer](todos/lora/03-matrix-explorer.plan.md) and [placement](todos/lora/04-placement-and-budget.plan.md): one draft drives both views. For frozen W₀ of shape m × n, B is m × r and A is r × n. The dashed ΔW = (α/r)BA has shape m × n. Only r changes both inner dimensions. Count r(m+n) added parameters per target. React owns gestures and inspection; backend validation governs review.
- [Persistence and Jobs](todos/lora/05-checkpoints-and-jobs.plan.md): store the adapter with immutable base provenance and export a separately verified standalone candidate. Receipts identify both; existing checkpoint consumers receive only the merged model. No automatic training, upload or evaluation on preview. Private exports keep standalone weights and tokenizer at the repository root, with PEFT files under `adapter/`. Local downloads separate `<run-id>` and `<run-id>-adapter`. `training/adapter.json` records the binding and measured sizes.
- [Comparison](todos/lora/06-evaluation-and-comparison.plan.md): preserve model, task and protocol compatibility checks. Report measured efficiency separately from theoretical adapter size. Reuse generic run comparisons and require separate evaluation approval.

## Global New Run

**Implemented · [Checkpoint 1.2.14](todos/new-run.plan.md).** Navigation and the Training header open one dialog hosted by AppShell. Training itself returns to the current editor. The dialog stages a fresh recipe, a saved draft with its generation, or a copy of a training run with reset destinations. Experiment names group runs; they never select starting weights.

Reuse the existing draft and duplicate endpoints for the active output root. Resolve inputs before replacing unsaved work, invalidate old reviews only on successful handoff and open the existing Model step. Cancellation and stale responses leave the editor untouched. Saving, provisioning and execution remain separate explicit actions.

## Unified evaluation

**Implemented · [1.2.15](todos/README.md#checkpoint-1215--unified-evaluation).** Input references resolve to immutable weights before approval. Reference and candidate are roles, not training methods. Matched origins enable controlled comparisons; different origins are exploratory. The coordinator owns model provenance, permission checks, baseline reuse, submission and publication. Local GPU and Jobs workers generate only; isolated Docker sessions on the coordinator score Standard MBPP. Single-turn Standard is distinct from the multi-turn local evaluator and the pinned Fundamentals job. Never mix protocols. Map roles to legacy base/sft columns at the paired analysis boundary only. Pair attempts by task, report candidate minus reference, and retain aggregate-only limitations. No automatic compute from navigation.

## Experiment reliability

**Implemented offline · [Checkpoint 1.2.16](todos/README.md#checkpoint-1216--experiment-reliability).** Manual acceptance pending. Schedule v2 adds pre-update validation to measured runs with a holdout; v1 remains readable. Standard comparisons seal diagnostics.json alongside counts. Recovery receipts and optional 4 KiB previews occupy separate locked directories under the selected root's private .scoring cache. Access expires after 24 hours; startup and access sweep expired bytes. Only explicit authenticated reveal returns a preview, with no-store caching.

```text
Recipe → advisory + reviewed schedule → SFT → validation at 0, cadence and finish
                                              ↓ sparse events → charts
Standard generation → verified private receipt → isolated scoring → sealed evidence
                              ↑                       │                 ↓
                   linked local retry ← blocked ──────┘        paired results
                                                             + diagnostics
```

- [Recovery](todos/experiment-reliability/01-evaluation-resilience.plan.md): provider completion, receipt availability, scoring status and cleanup are independent. The coordinator verifies identity and claims one scoring attempt per receipt at a time. Recovery never calls provider submission. Artifacts own restricted temporary bytes, expiration and atomic publication; sealed failures remain immutable. Historical replay requires original evidence, not reconstructed answers.
- [Training](todos/experiment-reliability/02-training-safeguards.plan.md): config owns method-aware guidance and a versioned schedule. SFT measures held-out loss without updating weights. Contracts validate baseline and ordinary events separately; readers preserve absent observations. No benchmark feedback or synthetic step-zero points.
- [Diagnostics](todos/experiment-reliability/03-evaluation-diagnostics.plan.md): the sandbox reports bounded outcomes, not executable content. Scoring keeps canonical counts separate from optional per-attempt explanations. Infrastructure errors block publication. Private inspection requires separate consent and storage; recovery does not grant inspection rights.

Python, CLI and authenticated dashboard operations share pipeline checks. No implicit job, sandbox fallback, automatic paid retry or change to Fundamentals scoring. Preserve old evidence and require exact protocol compatibility for reference reuse.

## Model comparison workspace

**Implemented locally · [Checkpoint 1.2.17](todos/compare-models.plan.md).** Compare resolves two checkpoints within the selected output root. Training records supply loss, configuration and resource measurements. A directly paired evaluation supplies task outcomes and uncertainty. Resolve recovered scoring through validated source lineage, retaining the recorded generation environment and scorer migration. Do not bypass compatibility checks or subtract independent comparisons against a common base.

Python owns evidence validation and paired statistics. The dashboard labels reference and candidate consistently, reports availability per panel and links to source records. Missing paired evidence does not hide valid training data or trigger automatic scoring or submission. Keep multi-run exploration and standalone evaluation available.

The [comparison layout](todos/compare-models.plan.md#navigation-and-layout) keeps the application sidebar as the only global navigation. One sticky, horizontally scrollable tab row sits below a model header that compacts on scroll. The route identifies the ordered pair, evidence and active view; the workspace retains shared filters, analysis settings and panel choices across tab switches. Only the active view renders charts. Segmented controls change chart variants without navigation. Task drawers preserve context and return focus on close. No sequential gates or second sidebar.

## Gradient and optimization diagnostics

**Proposed · [Checkpoint 1.2.18](todos/README.md#checkpoint-1218--gradient-and-optimization-diagnostics).** Diagnostics describe training, not task performance. [PR 01](todos/gradient-diagnostics/01-global.plan.md#five-mode-collection-contract) owns the mode matrix. Below Optimization in Training, provide Off, Standard (default), Detailed, Research and Custom. Review shows the resolved selection before launch. Use typed InfoHint controls at the right of each measurement and explain eligible and unavailable charts.

### Collection policy

Resolve `training.diagnostics` once on the backend into an immutable, versioned allowlist of scalar observations, exact reductions, sampled distributions and update outputs plus applicable cadence and scope. Return the same policy and capability reasons to draft preview, Review, local execution and remote worker. Reject unsupported combinations, invalidate outdated reviews and bind the approved policy to the run receipt. Historical absence is unknown. Display controls never enable recording.

- **Off** retains loss, progress, configured optimizer settings, provenance and mandatory safeguards. Filter optional observations before logging, persistence and transfer. No optional probes, buffers, timers, queues or diagnostic artifacts. Do not alter actual optimization or unrelated hardware monitoring.
- **Standard** retains norm, clipping observations and learning rate only. **Detailed** adds exact per-tensor statistics. **Research** adds bounded histograms and percentiles; weight updates require opt-in.
- **Custom** copies a preset or explicitly selects outputs. Plan only required operations, share transient intermediates and serialize only requested measurements. A histogram does not require full RMS, nor do weight updates require gradient scans. Never expand collection scope silently. Check actual stored coverage before displaying a chart.

The following diagram shows the instrumented path only:

```mermaid
flowchart LR
    A[Accumulated unscaled gradients] --> B[Optional pre-clip reductions]
    B --> C[Existing clipping and optimizer step]
    C --> D[Optional sampled update summary]
    B --> P[GradientMonitor pending batch]
    D --> P
    P --> S{Update applied?}
    S -->|yes| E[ExperimentWriter: bounded summaries]
    S -->|no or unknown| X[Discard pending batch and mark gap]
    C --> F[Policy-filtered scalar events]
    E --> G[ExperimentReader and verified run-scoped reads]
    F --> G
    G --> H[Run detail and Compare Training]
```

### Gradient diagnostic navigation

Run detail and Compare → Training share one Gradients view. Keep the global trend above [module diagnostics](todos/gradient-diagnostics/02-modules.plan.md). Evolution (B) locates an unusual step and matrix, Activity (A) shows the surrounding model at that step, and Contribution (E) ranks shares of the full squared norm. These views use exact reductions, not histogram samples.

Open the [distribution inspector](todos/gradient-diagnostics/03-distributions.plan.md) for recorded Research or Custom data. Where bins exist, default to paused matrix ridgelines; advance recorded frames only, with fixed scales and a shared step cursor. Alternatively hold the matrix fixed across steps (C), the step and family fixed across blocks (D), or both fixed across matched runs. Share role, canonical matrix, adapter factor and step; reset incompatible selections on run changes. No new global tabs or sidebar entries.

### Ownership and proposed files

```text
src/gradient_gym/
  config/models/diagnostics.py         DiagnosticsConfig: strict capture policy
  training/sft.py                      SupervisedFineTuning: compose trainer and callbacks
  training/diagnostics/
    __init__.py                        lightweight package marker
    monitor.py                         GradientMonitor: schedule and pending state
    callbacks.py                       GradientMonitorCallback: trainer lifecycle
    trainer.py                         MonitoredSFTTrainer: pre-clip adapter if needed
    records.py                         frozen measurement records, no tensor fields
    statistics.py                      full reductions (PR 02)
    distributions.py                   sampling and histogram functions (PR 03)
    updates.py                         sampled weight differences (PR 04)
  artifacts/{writer,reader}.py         existing experiment persistence interfaces
  artifacts/{metrics,optimization}.py  sparse scalars and optional sidecars
  pipeline/{comparison_workspace,optimization}.py  matching and verified reads
  api/app.py                           authenticated, root-scoped access
dashboard/src/features/
  optimization/                        settings, capabilities, charts and inspectors
  training/steps/                      Training selection and Review summary
  runs/                                live and archived single-run composition
  contrasts/                           ordered pair and retained display state
tests/{unit,integration}/              synthetic parity and transport fixtures
```

### Monitor lifecycle and persistence

1. [Standard](todos/gradient-diagnostics/01-global.plan.md) keeps the existing TRL trainer and scalar callback. No monitor, tensor hooks or sample buffers. Create files only when needed. Only for policies requiring module measurements, after freezing or injecting adapters, compose **one GradientMonitor per training attempt**. Keep ML imports lazy. The monitor owns the reviewed inventory, schedule, sampling coordinates, temporary snapshots and one pending batch, never a path or provider client.
2. [Detailed](todos/gradient-diagnostics/02-modules.plan.md) and Custom gradient requests observe detached, accumulated and unscaled parameter gradients before clipping. A thin trainer adapter supplies that boundary; the ordinary pre-optimizer callback is too late. Prefer a verified public hook if available. Isolate any private override, delegate once, test against locked dependencies and reject unverified paths. Do not fork the training loop. Other methods may reuse the monitor only after verifying their own integration.
3. [Research](todos/gradient-diagnostics/03-distributions.plan.md) and sampled Custom add requested distributions during the same observation. Updates-only Custom starts pending work before the optimizer without a pre-clip override. The [update extension](todos/gradient-diagnostics/04-updates.plan.md) adds transient before/after weight samples. GradientMonitorCallback forwards lifecycle events and passes completed records to an injected sink. At entry use trainer global step + 1; at step end match the incremented step and independently verify optimizer success. On failure, cancellation or skipped update clear pending state. Always release buffers in a training-level finally block.
4. Keep calculations stateless. GradientStatistics, GradientDistribution and ParameterUpdate are immutable internal values. Project them at the training boundary into validated, versioned artifact rows; storage never imports the trainer. Extend ExperimentWriter.log_optimization and ExperimentReader.optimization rather than adding gradient-specific readers or writers. The pipeline checks scope, provenance and integrity before dashboard use. Training must not import the pipeline.

Only the training worker can observe parameter gradients. Keep provider resource polling independent. Use versioned, bounded summary batches keyed by run, attempt, optimizer update, measurement phase and tensor identity. Publish live summaries via the existing worker transport with explicit byte limits, cursor deduplication and gap reporting. Seal final rows under `telemetry/optimization.parquet` with schema, sampling policy, coverage and digest in the run inventory. Read only requested slices. Never stream raw tensors, model inputs or optimizer state. Missing, damaged or unsupported diagnostics must not invalidate unrelated losses or trigger new compute.

Keep trainer RNG, gradient accumulation, precision, clipping and optimizer behavior unchanged. Diagnostics must not retain computation graphs or bypass numerical safety checks. Verify parity with offline fixtures and report time, memory and storage overhead per mode. No TensorBoard dependency, activation capture or automatic paid runs. A missing historical clipping threshold stays unknown. See the [first plan](todos/gradient-diagnostics/01-global.plan.md) for measured examples.

## Optional training dashboard

The current React workspace provides experiment setup, run history, live detail, Model Analysis and Experiment Explorer with comparisons. CLI and API share Python operations; terminal use requires neither Node.js nor a running API. The [UI sub-plan](todos/dashboard-ui.plan.md) gives wider design context. [Unified workflows](#unified-experiment-workflows) defines the next proposed scope, not a list of available screens.

### Resources and operations (planned)

- `resources/` owns inventory, immutable source references, acquisition, dependencies and retention. `artifacts/` persists files, fingerprints and manifests. `models/` loads weights; `data/` derives prepared variants without changing sources. Separate model weights, resumable state and adapters with explicit base revisions.
- Resolve Hub IDs to pinned commits, preview missing bytes and disk requirements, then verify staged contents before publishing. Remote workers may fetch the same revision without local download. Keep credentials on the execution host.
- `execution/` supervises durable jobs outside request handlers. Persist operation IDs, idempotency keys and progress even before a run exists. Distinguish measured device diagnostics from later capacity forecasts. Cancel only after worker acknowledgment.
- [Resource cleanup](todos/dashboard-ui.plan.md#storage-and-deletion) defaults to manual review. Recheck ownership, leases, dependency links and protections before removing managed files. Never delete external originals, shared caches or remote repositories. Preserve experiment records and report missing artifacts. Automatic retention is a later opt-in.

### Metrics and results

1. **Capture.** The trainer callback validates sparse Pydantic events with a schema version, run ID, stage ID, increasing per-run event ID, timestamp, step and observed metrics. One writer per run emits status changes and metrics, including distinct training and validation events at the same step.
2. **Persist.** Use per-run SQLite for live ordered events only. In Checkpoint 1.1, finalized manifests, JSONL and Parquet support replay without SQLite. Local comparisons use saved task scores. External tracker forwarding and generalized attempt tables are future work.
3. **Replay and stream.** FastAPI serves run lists and run detail with history. The SSE endpoint reads committed events after the supplied cursor and honors Last-Event-ID on reconnect. Clients deduplicate by event ID and recover missed events from storage.
4. **Display.** The optional React and TypeScript app in `dashboard/` uses Vite, TanStack Query and Apache ECharts. Plot losses against step within each stage, with validation markers only where measured. Mark stale connections separately from stopped jobs. Show missing telemetry as unavailable.
5. **Compare.** Use the same versioned [statistical results](statistical-evaluation.md) as offline reports. Display comparison eligibility, paired differences and uncertainty scope. Spectrum reports and gradient analysis are planned.

Serve the local dashboard on loopback by default. [Checkpoint 1.2 · Hugging Face Jobs](todos/huggingface-jobs.plan.md) uses an on-demand local monitor that imports validated remote events into the same history and live stream. The CLI and dashboard share expiring stage approvals and reconcile by request key; neither automatically launches follow-up work. A live CUDA probe and Quick SFT succeeded; course acceptance remains separate. Treat the [proposed layout](todos/dashboard-ui.plan.md#proposed-module-ownership) as planned work.

The [statistical evaluation proposal](statistical-evaluation.md) includes worked examples, research references and sample reports.

### Experiment observability (planned)

[Checkpoint 1.2.1](todos/README.md#checkpoint-121--experiment-observability) extends the existing monitor, not the training method. Keep three kinds of evidence distinct:

| Data | Producer → consumer | Replay and failure semantics |
|---|---|---|
| [Lifecycle and step events](todos/experiment-observability/01-run-timeline.plan.md) | Worker and provider observations → ordered journal → CLI and Run Timeline | Keep worker sequence distinct from local cursor. Group for display only; preserve sparse metrics and original evidence. |
| [Hardware samples](todos/experiment-observability/02-hardware-telemetry.plan.md) | HF adapter → single backend sampler → artifact writer and reader → resource panel | Live-only upstream. Store optional telemetry/resources.parquet and telemetry/summary.json before sealing. Report coverage; never synthesize missing values. |
| [Evaluation progress](todos/experiment-observability/03-evaluation-progress.plan.md) | Allowlisted course output → provisional observations → CLI and progress view | Deduplicate by attempt and arm. Only validated final receipts supply comparison results. |

The pipeline coordinates one monitor per attempt. No browser owns collection. Resource polling must not delay cancellation or completion; a stopped monitor can miss samples. The UI reads local data, separates elapsed-time charts from step metrics and exposes one timeline. No new paid actions or provider credentials in React. Add Runpod and local collectors only when those providers implement the same contract.

## Retrospective evaluation analysis

[Checkpoint 1.2.2](todos/statistical-analysis.plan.md) runs locally. CLI and API → pipeline lineage and inventory checks → normalized evidence → Python statistics → dashboard and Markdown. Keep post-hoc code outside the fingerprinted evaluator. The original evaluation and inference settings stay sealed.

- Task pairs support paired bootstrap, paired label swaps and distinct subsets. Resample tasks, not attempts. Subset ranges are descriptive.
- Course aggregates support the recorded interval and exact sign test on changed tasks. No fabricated task pairs or cross-run selection.
- Preview reads only. Explicit save publishes analysis.json, report.md and a manifest under the experiment’s dated analyses directory. Each analysis records its source and protocol hashes and requested settings.

[Checkpoint 1.2.3](todos/course-evaluation-visuals.plan.md) proposes one Python interpretation for API, CLI and Markdown. Separate the paired gain interval from the exploratory practical threshold and directional sign test. Derive descriptive error and conditional recovery rates from validated counts. React plots reported bounds and only adds task dots or binned bootstrap means when supported by the same analysis. No change to course inference.

[Checkpoint 1.2.4](todos/evaluation-observation-integrity.plan.md) proposes capability checks at the evidence boundary. Keep the official report independent from optional observations. Verify the selected root, sealed inventory, protocol, expected task set, attempts and scores before allowing row export or local reanalysis. Distinguish a summary-only protocol from an expected but damaged artifact. Preserve the pinned course command; enable remote retention only with a permitted structured export. No historical reconstruction or implicit paid reruns.

## Compute providers and offer comparison

[Checkpoint 1.2](todos/huggingface-jobs.plan.md) introduces shared execution contracts and the first remote provider. Use one provider across a workflow. Mixed-provider handoffs are not supported. Catalog reads and paid actions are separate.

[Checkpoint 1.3](todos/runpod.plan.md) proposes Runpod and a provider-independent comparison page. One local request fans out to enabled adapters. Each returns scoped, timestamped prices and stock or an independent error. Refresh and selection cannot allocate resources. Revalidate the exact offer before paid confirmation. Runpod additionally requires ownership records, independent expiry and verified termination. The same trainer and experiment records serve all providers.

## Hardware diagnostics

**Python import migration:** The former `gradient_gym.execution.hardware` re-export module has been removed. Import each name from its owner. This is a breaking change for Python callers only; recipe fields, CLI flags and saved records are unchanged.

```python
from gradient_gym.config.models.execution import Execution
from gradient_gym.execution.capabilities import describe
from gradient_gym.execution.devices import select_device
from gradient_gym.execution.diagnostics import check_placement, probe
```

Run `uv sync --extra gpu` and activate the environment. The [execution example](../examples/execution.yaml) shows the defaults. The doctor command reads only the execution section. Command-line options override the corresponding YAML fields.

```bash
gradient-gym doctor examples/execution.yaml
gradient-gym doctor --device mps
gradient-gym doctor --device cuda
gradient-gym doctor --remote
```

Local auto selection tries CUDA then MPS. An unavailable GPU or an explicitly requested unavailable device stops the probe. CPU debugging requires both `device: cpu` and `require_gpu: false`. MPS rejects the optional PyTorch CPU fallback flag. CPU orchestration and data preparation remain normal.

The doctor checks a tiny FP32 model. The remote option validates settings only. Training resolves the device on the worker. SFT checks placement before training.

## From recipe to run

Use the [single-method recipe](../configs/experiments/mbpp-sft.yaml). CLI and dashboard share validation, profile resolution and eligibility checks. A profile can change effective settings such as update count and evaluation cadence. Inspect the resolved settings before comparing runs.

| Owner | Current responsibility |
|---|---|
| `config`, `schemas` | Validate settings, receipts and data contracts |
| `data` | Group tasks, check split feasibility and prepare examples |
| `models`, `training` | Load model and tokenizer, configure full SFT and save weights |
| `evaluation` | Score tasks and compare paired outcomes |
| `pipeline` | Coordinate preparation, training and evaluation |
| `artifacts` | Store events, manifests and portable results |

## Data integrity

`data.split` defines train, validation and test fractions of the source pool, excluding external benchmarks. Require finite ratios in [0, 1], a positive training fraction and a sum of one within numerical tolerance. For grouped splits, allocate whole groups and report realized counts. Reject infeasible allocations. With 1/0/0 and no external validation source, disable validation and reject explicitly requested validation schedules or early stopping.

Assign stable task identifiers before generating examples. Keep related sessions and duplicate traces in the same partition. Honor predefined benchmark splits and flag conflicting assignments. Persist the seed, grouping key, source fingerprints, exclusions and exact assignments. Fit any learned filters on training data alone.

Use validation tasks for tuning. Reserve test tasks for the final comparison. A rejected row should carry an ID and reason. Verify that every prepared SFT example retains supervised tokens after chat formatting and truncation. For future preference pairs, check that both alternatives share the same starting context and environment. Record how each preference was decided.

## Loss functions

The shipped recipe uses TRL native NLL with assistant-only targets. The [loss design](loss-functions.md) proposes the following extensions, not additional supported YAML options.

Validate method and options before loading data, check required inputs after collation, then verify loss and gradients in an optional dry run without an optimizer step.

Plan a `src/gradient_gym/losses/` package with an explicit registry of named objectives. Each stage declares its method, target policy, loss and parameter selection separately. Resolve only compatible combinations during configuration validation. Start with the trainer's native SFT cross-entropy and verify parity before enabling a custom implementation.

| Component | Responsibility |
|---|---|
| Data collator | Produce labels with ignored targets marked `-100`, including padding. Expose the actual labels to the inspector. |
| Trainer adapter | Supply method-specific inputs and apply the causal next-token shift exactly once across the whole path. |
| Loss implementation | Declare required inputs, reduction and supported methods. Return a differentiable loss and named diagnostics. |
| Selector | Control trainable parameters independently of token supervision. |

For SFT, normalize summed loss by the total number of supervised targets across the effective batch. Test unequal sequence lengths, gradient accumulation and ignored targets. A future sigmoid DPO objective needs chosen and rejected completion log probabilities for the policy and frozen reference. Reject a preference objective on plain SFT batches before allocating a GPU. Record objective name, version, settings and normalization. Compare task performance across different objectives.

See the [first checkpoint plan](todos/certificate-1-checkpoint-1.plan.md) for the initial recipe and tests.

## Training and extension points

Name the abstract interface `TrainingMethod` and spell out concrete algorithms, such as `SupervisedFineTuning`. Keep established abbreviations for modules (`sft.py`), YAML values (`sft`) and private helpers (`_configure_sft`, `_initialize_sft_trainer`). A **stage** is a step in the pipeline; a **method** is the algorithm it runs. Reserve `SFTTrainer` for TRL.

Both workers call [run_training](../src/gradient_gym/pipeline/training.py) with a prepared run directory. The [registry](../src/gradient_gym/training/registry.py) validates `training.method` and uses `resolve_training_method()` to lazily select the implementation. Only `sft` is registered. [SupervisedFineTuning](../src/gradient_gym/training/sft.py) configures TRL separately from trainer initialization and returns the saved model and performance paths. The coordinator owns retention and upload. See the [training methods plan](todos/training-methods.plan.md) for verification.

For future extensions, resolve short names through explicit registries. Use a training method, an evaluator and a selector interface as described in [section 7](todos/overall-plan.md#7-abstract-classes-and-interchangeable-modules). Keep task-specific evaluators and private loaders in separate packages.

For the proposed [SFT → DPO experiment](todos/final-certificate/06.1-preference-dpo.plan.md), initialize policy and frozen reference from the same immutable SFT revision, including any adapter state. Preserve the parent's trainable module selection on the policy. Tool observations condition later actions but contribute no scored tokens. Link the child to its parent, reference and pair manifest through experiment storage. Compare both checkpoints on development tasks before selecting one for qualification. Record module names and actual trainable counts for matched controls.

## Reproducibility and recovery

[Checkpoint 1.1 · Experiment artifacts](todos/experiment-artifacts.plan.md) uses `<root>/<experiment>/runs/YYYY-MM-DD/HHMMSS_<name>_<short-id>/` with a UTC creation date and full UUID in the manifest. Only dated schema-v1 records are supported. The default root is the ignored `runs/` directory.

The pipeline supplies observations to one logical `ExperimentWriter` per run. The local store publishes verified artifacts before the terminal manifest. `ExperimentReader` discovers manifests, verifies lineage and exposes Arrow tables to CLI, API and notebooks. Evaluations and comparisons have independent dated directories and sealed manifests. No central database is required; DuckDB is optional for offline analysis. Keep reviewed recipes and summaries in `experiments/`. Record the code revision, dependency lock digest, seeds, hardware, tokenizer, chat template, dataset, checkpoint chain and evaluator version.

Mark each stage pending, running, complete or failed. Reuse an output only when its input fingerprints and settings match and the artifact is readable. A failed stage retains diagnostics. A retry starts from the last compatible checkpoint or restarts that stage explicitly.

## Evaluation contract

Run every checkpoint against the same task IDs, tool versions, decoding settings and limits. Retain timeouts and failed calls in the denominator. Report paired improvements and regressions, cost, latency and uncertainty. Block an unqualified comparison when task sets or scoring rules differ. Local reports should remain available if remote tracking is disabled.

### Evaluation records and replay (target design)

Resolve the [evaluation configuration](statistical-evaluation.md#11-yaml-configuration) before inference. Freeze the primary metric, comparison family, baseline, grouping, weighting, attempt budget and decision thresholds. Keep the final test split sealed through model selection.

For observation-capable protocols, store [individual records](statistical-evaluation.md#12-one-architectural-decision-i-consider-essential) in `<run>/evaluations/<UTC-date>/<time>_<name>_<short-id>/attempts.parquet`. Within an evaluation, identify each observation by role, task ID and attempt index. Link to the models and protocol through the manifest. Preserve seeds, failure context and resource metrics only when recorded and permitted. A scored failure is not a missing attempt. Use the task as the comparison unit.

### From attempts to decisions

| Component | Planned contract |
|---|---|
| `evaluation/metrics` | Reduce attempts within task for expected success, consistency and pass@k. Preserve denominators and retry budgets. |
| `evaluation/comparison` | Join by task across compatible checkpoints. Retain wins, losses, ties and per-seed summaries. |
| `analysis/` | Estimate candidate minus baseline. Use the same sampled IDs for both checkpoints, resampling whole groups when tasks share a source. Recompute the metric on each draw. |
| `evaluation/decisions` | Assess practical gains, regression limits and cost separately. Compare the correct one-sided bound with the prespecified non-inferiority margin. |
| `reporting` | Render terminal, Markdown, HTML and plots from one versioned comparison result. Replay from stored records without inference. |

Do not infer local uncertainty settings for imported course results. The proposed MBPP comparison uses 5,000 paired task draws and fractional test scores per attempt. For other studies default to 10,000 seeded paired draws and a 95% percentile interval for task sampling conditional on the checkpoints. Report the independent unit, group count, weighting, seed and scope. Show individual training runs separately. Later, use crossed resampling of training replicates and tasks for method claims, preserving any deliberate pairing across runs.

Use exact McNemar only for independent binary pairs with one outcome per checkpoint per unit. Skip incompatible tests with a reason. Keep bootstrap draw shares separate from p-values. Record raw and adjusted p-values, correction family and effect units. Mark relative changes undefined for a zero baseline. Use pilot data for power planning before final evaluation.
