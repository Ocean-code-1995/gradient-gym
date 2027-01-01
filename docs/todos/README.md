# Implementation roadmap

Keep plans and their sub-plans here. After verification and explicit acceptance, convert the outcome into a [handbook guide](../handbook/README.md).

[Overall plan](overall-plan.md) · [Architecture](../architecture.md)

**Awaiting manual acceptance:** [1.2.17 · Compare models](#checkpoint-1217--compare-models). [1.2.16 · Experiment reliability](#checkpoint-1216--experiment-reliability) remains pending manual acceptance. No compute approval implied.

Use the [statistical evaluation priorities](../statistical-evaluation.md#13-what-i-would-implement-first) to scope the evaluation work in each phase.

Use the linked plan sections for examples and design context. Check off each milestone after its verification step passes. Keep evidence in a test, a run manifest or a reviewed experiment report.

**Next manual verification:** [Checkpoint 1.2.5](#checkpoint-125--model-analysis-and-selective-training) on the existing MBPP experiment before FC-01. This moves reusable parts of Phase 4 forward without marking that study complete.

**Offline implementation:** [Checkpoint 1.2.6](#checkpoint-126--unified-experiment-workflows) connects the existing SFT, Spectrum and comparison screens. Manual acceptance remains open.

**Awaiting acceptance:** [Checkpoint 1.2.7](#checkpoint-127--custom-training-on-hugging-face-jobs) separates course defaults from provider compatibility. Remote training supports both Qwen3 sizes in offline checks; real GPU validation is pending.

**Implemented locally, awaiting acceptance:** [Checkpoint 1.2.8](#checkpoint-128--credentials-and-private-repositories) adds typed credential loading and separately confirmed private repository creation.

**Next Data step:** [1.2.10 · Interactive dataset split editor](#checkpoint-1210--interactive-dataset-split-editor) · Awaiting manual acceptance.

**Training identity:** [1.2.11 · Experiment identity and intelligent naming](#checkpoint-1211--experiment-identity-and-intelligent-naming) · Awaiting manual acceptance.

**Next Run Detail step:** [1.2.12 · Live run monitoring and execution transparency](#checkpoint-1212--live-run-monitoring-and-execution-transparency) · Three PRs awaiting manual acceptance.

**Dashboard:** [1.2.14 · Global New Run](new-run.plan.md) · Awaiting manual acceptance for starting or resuming training from the sidebar.

**Training strategy:** [1.2.13 · LoRA and interactive adapter configuration](#checkpoint-1213--lora-and-interactive-adapter-configuration) · Six PRs · offline checks passed, manual acceptance pending.

**Training UX:** [1.2.9 · Guided training workspace](#checkpoint-129--guided-training-workspace) replaces the single scrolling builder in six sequential PRs. Earlier manual acceptance remains independent.

## Final certificate — subsequent track

Start with the [Unit 7 roadmap](final-certificate/README.md) and [FC-01: model and task selection](final-certificate/01-model-and-tasks.plan.md). Build evaluation before generating demonstrations. Compare full, random and Spectrum SFT on development tasks before opening the public benchmark. GRPO is a contingency, not a prerequisite. FC numbers are independent of the provider checkpoints and research phases below; reuse their infrastructure without blocking on Runpod, LoRA or DPO.

## Where to resume

Checkpoint 1.2.5 merged through [#43](https://github.com/Ocean-code-1995/gradient-gym/pull/43). **Merged** means on main. **Verified offline** covers fixtures, not a live provider. **Accepted** requires explicit review before handbook conversion. A checked item applies only to the scope stated; the linked plans own the remaining acceptance tests.

1. Review the remaining [storage checks](experiment-artifacts.plan.md#implementation-and-acceptance-checklist). The nine engineering plans and both domain refactors are merged.
2. Review outstanding [HF Jobs acceptance](huggingface-jobs.plan.md#implementation-and-acceptance-checklist), including recovery and private reload. Review [observability acceptance](#checkpoint-121--experiment-observability) using saved runs and fixtures. Use offline fixtures; each paid job needs separate approval.
3. Resolve the 39-task course development scoring environment separately. Standard MBPP now supports HF Jobs generation and local scoring; its 257-task Development profile is not the 39-task course split. Generate a fresh baseline when the evaluator fingerprint changes.
4. Complete the reference experiment and record evidence before expanding to paid Runpod training. The read-only comparison can be developed independently. Keep course evaluation, publication and submission separate.
5. Use the verified baseline for the statistical, preference and selective-training studies below. Treat private reuse and later extensions as separate work, not release blockers.

## First release boundary

[Checkpoint 1](certificate-1-checkpoint-1.plan.md) spans Foundation, Phase 1 and the full-SFT path in Phase 2, including the [minimum React workspace](dashboard-ui.plan.md#checkpoint-1-workspace). These phases are engineering workstreams, not separate releases. Follow the [build order](certificate-1-checkpoint-1.architecture.md#end-to-end-implementation-sequence) and use the [parent acceptance gate](certificate-1-checkpoint-1.plan.md#end-to-end-acceptance) to decide when the first release is testable.

**Merged in #1.** [Recorded Quick evidence](certificate-1-checkpoint-1.plan.md#verification-record--local-quick): Qwen3-0.6B on M4 MPS, ten updates, five validation measurements, saved-model reload and paired replay. This is diagnostic evidence, not acceptance of Qwen3-1.7B.

Required: real baseline → full SFT with live train/validation loss → saved model → paired development evaluation → replayable report. Defer optional trackers, custom objectives, additional statistical tests, resource cleanup and course submission. The frozen 257-task run is separate from iteration.

## Checkpoint 1.1 — Experiment persistence, lineage and analytics

[Experiment artifacts plan](experiment-artifacts.plan.md) · **Merged in #2.** Dated records, writer, reader and Explorer verified offline. Remaining: orphaned references, browser fault and accessibility checks, acceptance and handbook.

## Checkpoint 1.2 — Shared remote execution and Hugging Face Jobs

[Remote execution plan](huggingface-jobs.plan.md) · **Merged in #3**, followed by the worker launcher fix in [#28](https://github.com/Ocean-code-1995/gradient-gym/pull/28). A live A100 probe and Quick Qwen3-1.7B run succeeded (ten updates, five validation points, private checkpoint). This is not full course acceptance. Select GPUs and monitor remote losses from the local dashboard or CLI. The plan owns deployment, cost approval, recovery and official paired evaluation. This is separate from the local checkpoint.

## After Checkpoint 1.2 — Training method refactor

[Training methods plan](training-methods.plan.md) · **Merged in #4**, acceptance pending. Local and Hugging Face workers share method selection. SFT configuration and trainer initialization are separate; DPO remains future work.

## Checkpoint 1.2.1 — Engineering quality

[Nine engineering plans and review process](engineering-quality/README.md) · Phase 5: nine approved plans, 14 sequential PRs. 01–09 merged in #5–#19 (14 planned changes plus separate dependency fix #7), through [repository cleanup](engineering-quality/09-repository-cleanup.plan.md).

## After the engineering quality series — Data and evaluation

1. [Data pipeline refactoring](data-pipeline-refactoring.plan.md) · Merged in #20. Typed preparation is independent of run storage. Use `DataPipeline` for coordination and `SFTPreprocessor` for supervised examples.
2. [Evaluator refactoring](evaluator-refactoring.plan.md) · Merged in #21. Local MBPP consumes verified tasks and tools; comparison and experiment storage remain separate.

## Developer experience — Documentation & type safety

**PR 01 merged in #22 · PR 02 merged in #23 · PR 03 merged in #24 · PR 04 merged in #25 · PR 05 merged in [#26](https://github.com/Ocean-code-1995/gradient-gym/pull/26).** Deliver five sequential PRs. These are plan numbers, not GitHub PR numbers. Each linked plan owns its examples, implementation checklist, verification and acceptance record.

| Plan | Outcome |
|---|---|
| [01 · Documentation and typing standards](developer-experience/01-standards.plan.md) | Set the Google-style and typing conventions, repeat the audit and agree on exceptions. |
| [02 · ML domain documentation](developer-experience/02-ml-domain.plan.md) | Explain data, training and evaluation contracts, statistical assumptions and baseline invalidation. |
| [03 · Application and infrastructure documentation](developer-experience/03-application-infrastructure.plan.md) | Document storage, orchestration, configuration, provider, CLI and API responsibilities. |
| [04 · Type precision and test quality](developer-experience/04-type-precision-tests.plan.md) | Complete Python annotations and narrow stable payloads without breaking historical records. |
| [05 · Frontend and automated enforcement](developer-experience/05-frontend-enforcement.plan.md) | Document shared dashboard APIs and introduce verified Ruff and mypy checks. |

Keep behavior, prompt text, stored formats and statistical methods stable. Changes under `evaluation/` can invalidate baseline reuse even when only docstrings change. Preserve historical replay and document when fresh inference is needed.

## Checkpoint 1.2.1 — Experiment observability

**Awaiting acceptance.** [Timeline #29](https://github.com/Ocean-code-1995/gradient-gym/pull/29) and [telemetry #30](https://github.com/Ocean-code-1995/gradient-gym/pull/30) merged. Evaluation progress verified offline. These are three new plan numbers, not GitHub issue numbers. Land each before branching the next from main. Each plan owns its implementation checklist and acceptance steps. See [shared boundaries](../architecture.md#experiment-observability-planned).

| PR | Outcome |
|---|---|
| [01 · Run Timeline](experiment-observability/01-run-timeline.plan.md) | Explain initialization, training, validation and artifact events in one timeline with metrics and raw views. |
| [02 · Hardware telemetry](experiment-observability/02-hardware-telemetry.plan.md) | Collect HF CPU, RAM, GPU and VRAM live; retain coverage, gaps and summaries for replay. |
| [03 · Evaluation progress](experiment-observability/03-evaluation-progress.plan.md) | Show base and SFT progress separately, then verified results, in the integrated run detail page. |

Complete this series before Runpod monitoring. The Phase 4 study can use these resource records; provider samples do not replace trainer memory diagnostics. Keep handbook conversion gated on user acceptance.

## Checkpoint 1.2.2 — Statistical evaluation and visualization

**Awaiting acceptance.** [Evaluation analysis](statistical-analysis.plan.md) adds offline CLI and dashboard replay, versioned exports and task-level sensitivity checks. Aggregate course results retain their original interval and support a directional sign test, not new task draws.

## Checkpoint 1.2.3 — Statistical interpretation and visualization

**Awaiting acceptance · PR 1 of 2.** [Interpretation and visuals](course-evaluation-visuals.plan.md) adds a labeled gain interval, practical threshold, task outcomes and agent recovery rates with consistent dashboard, CLI and Markdown interpretation. Show distributions only from verified evidence. No inference.

## Checkpoint 1.2.4 — Evaluation observation integrity

**Awaiting acceptance · PR 2 of 2.** [Observation integrity](evaluation-observation-integrity.plan.md) validates paired attempts, enables eligible drill-down, Parquet export and offline replay, and checks whether the pinned course job supports permitted observation capture. Pinned HF course jobs remain summary-only: no supported structured export. Then proceed to Runpod.

## Checkpoint 1.2.5 — Model analysis and selective training

**Offline implementation · six plans, eight sequential PRs.** Numbers below are delivery order, not GitHub PR numbers. Each linked plan owns its acceptance tests. See [architecture and handoffs](../architecture.md#model-analysis-and-selective-training-proposed). See the [Quick review and feasibility decision](selective-training/quick-review.md).

| PR | Checkpoint | Deliverable and exit condition |
|---|---|---|
| 01 | [1.2.5a](selective-training/a-model-analysis.plan.md) | Inventory, bounded local scans, pinned numerical parity and reusable scores |
| 02 | [1.2.5b](selective-training/b-analysis-workspace.plan.md) | Read-only heatmap, rankings, depth chart and live Spectrum budget preview |
| 03 | [1.2.5c](selective-training/c-selection-controls.plan.md) | Selection backend, reproducible masks, matched controls and CLI replay |
| 04 | [1.2.5c](selective-training/c-selection-controls.plan.md) | Interactive editor, saved Spectrum-assisted overrides and explicit reset decisions |
| 05 | [1.2.5d](selective-training/d-training-integration.plan.md) | Local and remote SFT verification with frozen early blocks, receipts and metadata-driven labels |
| 06 | [1.2.5e](selective-training/e-experiment-comparison.plan.md) | Direct candidate-versus-reference comparisons with verified task observations and explicit eligibility |
| 07 | [1.2.5e](selective-training/e-experiment-comparison.plan.md) | Generic multi-run dashboard with reference switching, costs and unavailable states |
| 08 | [1.2.5f](selective-training/f-mbpp-study.plan.md) | MBPP recipes, offline verification, report and feasibility decision before paid experiments |

Selective SFT requires a reviewed mask. The saved Quick summary does not supply paired task rows. Verify a development evaluation path before spending; reuse eligible weights rather than automatically retraining. Remote scans, exact budget optimization, automatic cutoff selection, scalar editing, new rankers and automatic paid sweeps are outside this sequence.

Shared checks: live acceptance is separate. Use offline synthetic fixtures; run `make check` for Python and `make web` for dashboard changes. Review CLI/API parity, historical replay and cost boundaries. Record evidence and seek explicit acceptance before handbook conversion. Wireframes are design examples, not live measurements. No automatic paid jobs.

## Checkpoint 1.2.6 — Unified experiment workflows

**Implementation · PRs #44–#50.** [Architecture and resource contracts](../architecture.md#unified-experiment-workflows). Numbers are delivery order, not GitHub IDs. Each plan owns its implementation and acceptance checks. Start from the merged 1.2.5 functionality; its manual verification and development scoring gates remain open.

| PR | Plan | Exit condition |
|---|---|---|
| 01 | [Experiment and run identity across providers](unified-workflows/01-experiment-identity.plan.md) | Name and review the same run locally and on HF Jobs. |
| 02 | [Model library and Hub acquisition](unified-workflows/02-model-library.plan.md) | Acquire a pinned model, remove a listing or confirm deletion of eligible managed local weights. |
| 03 | [Named selections and Spectrum handoff](unified-workflows/03-named-selections.plan.md) | Save a named mask and matched control. Promote to training opens a draft only. |
| 04 | [One capability-driven training builder](unified-workflows/04-training-builder.plan.md) | Verify promoted inputs; separate configuration, review and explicit job submission. |
| 05 | [Checkpoint catalog, destinations and lineage](unified-workflows/05-checkpoints-and-lineage.plan.md) | Trace a checkpoint to its producing run and prepare a compatible child. |
| 06 | [Experiment grouping, duplication, differences and drafts](unified-workflows/06-experiment-workspace.plan.md) | Duplicate original inputs, inspect effective differences and restore a safe draft. |
| 07 | [Navigation, accessibility and workflow acceptance](unified-workflows/07-workflow-integration.plan.md) | Test accessible promotion, deletion blockers and recovery without live provider calls. |

Use the same model, dataset, selection and experiment references in every entry point. PRs 01–03 feed the builder in 04. PR 05 adds reusable outputs; 06 distinguishes duplication from continuation; 07 tests the integrated journey. Keep each PR usable without future controls. Run `make check` and `make web` with offline fixtures. Record evidence before asking for human acceptance or writing handbook pages.

This checkpoint precedes new training algorithms. DPO and GRPO forms illustrate extension points only. Defer LoRA/QLoRA execution, automated training chains, visual pipeline editors, sweeps, new providers, bulk or automatic cleanup and database infrastructure. PR 02 permits reviewed deletion of managed model downloads only; shared caches, external originals and remote repositories remain untouched. No paid jobs, publication or certificate submissions are authorized by these plans.

## Checkpoint 1.2.7 — Custom training on Hugging Face Jobs

**Offline checks passed · awaiting acceptance.** [Plan, wireframes and acceptance checklist](custom-hf-training.plan.md) · [Architecture](../architecture.md#training-compatibility-and-presets). Follow 1.2.6 with a custom Qwen3-0.6B Spectrum draft on HF Jobs. Preserve the original 1.7B course workflow. Resolve operation compatibility first, then verify the worker, integrate discovery and naming, and test save/restore without submitting a job. Training support does not imply course evaluation or certificate eligibility.

## Checkpoint 1.2.8 — Credentials and private repositories

**Implemented locally · live verification pending.** [Plan, Elumena comparison, wireframes and checklist](hf-credentials-and-provisioning.plan.md) · [Architecture](../architecture.md#credential-and-repository-boundaries). Build on 1.2.7 discovery and manual destinations. Centralize optional credentials, verify identities on demand and create a personal private model repository only after explicit confirmation. Verify both roles independently. Real provisioning and paid compute require separate authorization.

## Checkpoint 1.2.9 — Guided training workspace

**Implemented · manual acceptance pending.** [Architecture and folder structure](../architecture.md#guided-training-workspace) · [Visual conventions](dashboard-ui.plan.md#design-system). Build on the existing 1.2.6–1.2.8 workflows. These are delivery numbers, not GitHub IDs. Each linked plan owns its wireframes, implementation checklist and acceptance evidence.

| PR | Plan | Exit condition |
|---|---|---|
| 01 | [Training shell and navigation](guided-training/01-training-shell.plan.md) | Training becomes a stable destination; old links and current actions still work. |
| 02 | [Objectives and adaptation strategies](guided-training/02-objectives-and-strategies.plan.md) | Separate SFT from weight strategy; only supported combinations can run. |
| 03 | [Model, Spectrum and data](guided-training/03-model-and-data.plan.md) | Training-first and promoted selections converge on identical pinned inputs. |
| 04 | [Training settings and draft actions](guided-training/04-settings-and-drafts.plan.md) | One persistent save action, accurate status and YAML round trips. |
| 05 | [Compute and private destinations](guided-training/05-compute-and-storage.plan.md) | Preserve the selection across provider changes; verify storage independently. |
| 06 | [Review, submission and workflow acceptance](guided-training/06-review-and-acceptance.plan.md) | Review resolved settings; block stale approvals and duplicate submissions. |

**Verification:** Run `make check` and `make web` with synthetic data and mock providers. Desktop/mobile keyboard, themes and end-to-end manual acceptance remain open; no live jobs, model downloads or Hub writes are required.

**Sequence:** 01–02 establish navigation and choices. 03–04 move existing inputs and draft actions into steps. 05–06 separate infrastructure, review and explicit submission. Keep a working path at each merge. Use offline fixtures for full SFT, Spectrum and its matched control. No live writes or paid validation are part of these plans. LoRA, DPO, GRPO, Runpod and hardware fit estimation remain separate work.

## Checkpoint 1.2.10 — Interactive dataset split editor

**Awaiting manual acceptance.** [Wireframes, folder structure and acceptance checklist](dataset-split-editor.plan.md) · [Architecture](../architecture.md#dataset-split-editor). Extend the guided Data step with a clickable, draggable bar, synchronized numbers and presets. Keep the external MBPP benchmark separate, support internal holdouts for compatible local data, and distinguish configured ratios from Quick requirements and verified task counts.

## Checkpoint 1.2.11 — Experiment identity and intelligent naming

**Awaiting manual acceptance.** [Wireframes, folder structure and acceptance checklist](experiment-identity-naming.plan.md) · [Architecture](../architecture.md#training-identity-header). Choose or create an experiment group above the training steps. Suggest a run name from the method, strategy and seed until manually overridden. Preserve the name through drafts and review, independently of checkpoint naming. Can proceed independently of 1.2.10.

## Checkpoint 1.2.12 — Live run monitoring and execution transparency

**Awaiting manual acceptance** · [Architecture](../architecture.md#live-run-monitoring). Extend the existing run timeline and resource charts so users can tell what a submitted job is doing without reading logs. Implement in order:

| PR | Plan and acceptance checklist | Visible outcome |
| --- | --- | --- |
| 01 | [Status, lifecycle and sync health](live-run-monitoring/01-status-and-lifecycle.plan.md) | Distinguish scheduling, worker startup and lost contact; separate queue time from runtime. |
| 02 | [Live Run Overview](live-run-monitoring/02-live-run-overview.plan.md) | Show current operation, next milestone, training and validation progress, checkpoint verification and recovery actions. |
| 03 | [Expandable logs and diagnostics](live-run-monitoring/03-expandable-logs.plan.md) | Search, filter, copy or download a sanitized log tail on demand. |

Use offline replay for acceptance walkthroughs. No new paid job required. Keep handbook publication gated on user acceptance.

## Checkpoint 1.2.13 — LoRA and interactive adapter configuration

**Implemented · awaiting manual acceptance** · [Architecture](../architecture.md#lora-adaptation). Use LoRA alongside full fine-tuning and saved masks under SFT. Follow the sequence below; each plan owns its wireframes, proposed file tree and acceptance checklist.

| PR | Plan | Outcome |
| --- | --- | --- |
| 01 | [Configuration, validation and parameter calculations](lora/01-configuration-and-budget.plan.md) | Resolve pinned projection shapes and adapter counts before allocation. |
| 02 | [PEFT training and parameter verification](lora/02-peft-training.plan.md) | Inject once and verify only adapters update in offline fixtures. |
| 03 | [Interactive matrix explorer and scaling](lora/03-matrix-explorer.plan.md) | Drag the shared rank, link alpha and explore matrix multiplication. |
| 04 | [Adapter placement and model-wide budget](lora/04-placement-and-budget.plan.md) | Choose exact modules, compare presets and save a validated draft. |
| 05 | [Adapter checkpoints, merged export and Hugging Face Jobs](lora/05-checkpoints-and-jobs.plan.md) | Verify both artifacts before enabling supported local and remote training. |
| 06 | [Evaluation, comparison and workflow acceptance](lora/06-evaluation-and-comparison.plan.md) | Compare compatible candidates against the same base using existing statistics. |

PRs 01–04 are preview, fixture and draft work only. PR 05 enables verified training and artifact publication paths; PR 06 completes evaluation. Live Hub actions and paid runs require separate authorization. LoRA does not block the final certificate or depend on Runpod.

Defer QLoRA, DoRA, rank-stabilized LoRA, per-layer ranks, automatic rank optimization, Spectrum-guided placement and new objectives.

## Checkpoint 1.2.14 — Global New Run

**Awaiting manual acceptance** · [Wireframes, folder structure and acceptance checklist](new-run.plan.md) · [Architecture](../architecture.md#global-new-run). Use **+ New Run** below the logo on desktop and mobile. Choose an experiment and start from scratch, load a saved draft or duplicate training settings. Protect unsaved work and return to the existing Training editor without submitting a job. Training resumes current work; Experiments manages drafts and history.

## Checkpoint 1.2.15 — Unified evaluation

**Implemented · manual acceptance pending** · [Architecture](../architecture.md#unified-evaluation). One evaluation workspace; independent model selection, standard MBPP and restricted course protocols. Implement in order:

- [PR 01 · Model contracts and independent reference and candidate selection](unified-evaluation/01-evaluation-identities.plan.md)
- [PR 02 · Local and Jobs generation, isolated scoring and exact baseline reuse](unified-evaluation/02-paired-inference.plan.md)
- [PR 03 · Guided evaluation workspace](unified-evaluation/03-evaluation-workspace.plan.md)
- [PR 04 · Training handoff and progress](unified-evaluation/04-evaluation-handoff.plan.md)
- [PR 05 · Model-aware analysis, replay and links](unified-evaluation/05-evaluation-results.plan.md)

## Checkpoint 1.2.16 — Experiment reliability

**Implemented offline · manual acceptance pending.** [Architecture](../architecture.md#experiment-reliability). Each linked plan owns its acceptance checklist. Delivery order:

1. [Evaluation resilience](experiment-reliability/01-evaluation-resilience.plan.md) — verify Docker and preserve a private receipt for local scoring retries without repeating generation.
2. [Training safeguards](experiment-reliability/02-training-safeguards.plan.md) — warn about aggressive direct-weight learning rates and measure held-out loss before the first update.
3. [Evaluation diagnostics](experiment-reliability/03-evaluation-diagnostics.plan.md) — explain failures and allow opt-in private inspection, without changing scores. Depends on PR 01's recovery boundary.

The matched Qwen3-0.6B Development comparison is now available after [local scoring recovery](experiment-reliability/04-scoring-resume.plan.md). Both models started independently from the same pinned base with an 80/20 grouped split, seed 42, 1e−5 rate, two epochs and effective batch 16. The 1.7B Quick run is not a control. Use the directly paired Standard evidence for the next workspace acceptance case.

## Checkpoint 1.2.17 — Compare models

**Awaiting manual acceptance** · [Plan, wireframes and acceptance checklist](compare-models.plan.md) · [Architecture](../architecture.md#model-comparison-workspace). Select two checkpoints once and compare saved evidence. No new compute.

[Navigation](compare-models.plan.md#navigation-and-layout): keep the global sidebar and a compact sticky model header with one horizontal row of seven tabs: Overview, Training, Performance, Statistics, Diagnostics, Resources and Configuration. Each view has a direct link. Switching tabs preserves the comparison and filters; segmented controls switch charts within a view. PR 01 establishes navigation; the remaining PRs populate the views in order:

1. [Pair selection and recovered evidence](compare-models.plan.md#pr-01--pair-selection-and-recovered-evidence)
2. [Overview and training](compare-models.plan.md#pr-02--overview-and-training)
3. [Performance, paired tasks and solvability](compare-models.plan.md#pr-03--performance-paired-tasks-and-solvability)
4. [Statistical analysis and distributions](compare-models.plan.md#pr-04--statistical-analysis-and-distributions)
5. [Failure diagnostics and inspection](compare-models.plan.md#pr-05--failure-diagnostics-and-inspection)
6. [Resources, configuration and integration](compare-models.plan.md#pr-06--resources-configuration-and-integration)

## Checkpoint 1.2.18 — Gradient and optimization diagnostics

**Awaiting acceptance** · [Architecture and shared contracts](../architecture.md#gradient-and-optimization-diagnostics). Extend Run detail and Compare → Training without adding another top-level tab. Each plan owns its checklist and acceptance case. Offline checks passed; hardware benchmarks still require separate approval.

[Five recording modes](gradient-diagnostics/01-global.plan.md#five-mode-collection-contract) in Training → Gradient diagnostics: **Off** disables optional observations, **Standard** defaults to scalar monitoring, **Detailed** adds matrix statistics, **Research** adds distributions and optional updates, and **Custom** records only selected measurements. Right-aligned hints explain each choice. Preview available visualizations, then confirm the resolved policy in Review.

1. [Global gradient norm, learning rate and clipping](gradient-diagnostics/01-global.plan.md) — use existing Development histories immediately; record effective clipping settings going forward. Enable Off, Standard and scalar Custom.
2. [Module diagnostics](gradient-diagnostics/02-modules.plan.md) — Detailed mode: [A · Activity](gradient-diagnostics/02-modules.plan.md#a--activity-heatmap), [B · Evolution](gradient-diagnostics/02-modules.plan.md#b--evolution-heatmap) and [E · Contribution](gradient-diagnostics/02-modules.plan.md#e--contribution-ranking) for Full SFT, Spectrum and LoRA. Add independent Custom reductions, cadence and scope.
3. [Distribution inspector](gradient-diagnostics/03-distributions.plan.md) — Research and sampled Custom: [matrix playback](gradient-diagnostics/03-distributions.plan.md#default-ridgeline--weight-matrices-with-playback), ridgelines [C · across steps](gradient-diagnostics/03-distributions.plan.md#c--ridgelines-across-training-steps) and [D · across blocks](gradient-diagnostics/03-distributions.plan.md#d--ridgelines-across-transformer-blocks), matched runs, density, percentiles and individual histograms.
4. [Parameter updates and Spectrum analysis](gradient-diagnostics/04-updates.plan.md) — distinguish actual updates from gradients and investigate spectral scores using matched Full SFT measurements. Finish Research opt-in, separate Custom update choices and cross-mode acceptance.

Ship PR 01 independently. Review its usefulness and the cost of deeper instrumentation before continuing. Historical scalar logs cannot recover module distributions.

## Checkpoint 1.3 — Runpod and GPU comparison

[Runpod plan](runpod.plan.md) · Draft. Ship a read-only, multi-provider GPU comparison first. Add disposable Runpod training and separately confirmed HF evaluation only after independent expiry, ownership and cost checks pass.

## Foundation

[Section 1](overall-plan.md#1-how-i-would-position-gradient-gym) · [Section 4](overall-plan.md#4-how-i-would-architect-the-repository) · [Section 12](overall-plan.md#12-my-critical-assessment)

- [x] Create the Python package structure, configuration folders and local run exclusions.
- [x] Preserve the original plan and document the architecture.
- [x] [PR CI](../../.github/workflows/) probes core installation and worker compatibility on Python 3.11–3.13; Python 3.13 runs lint, typing and CPU tests. The dashboard has a separate test and build step.

## Phase 1 — Data and configuration

[Configuration](overall-plan.md#5-configuration-driven-experiments) · [Pipeline](overall-plan.md#6-the-automated-data-pipeline) · [Extension points](overall-plan.md#7-abstract-classes-and-interchangeable-modules)

- [x] Resolve strict [YAML recipes](../../src/gradient_gym/config/models/recipe.py) and validate supported actions against saved inputs. Reject incompatible native SFT loss settings before launch.
- [x] Load MBPP teacher traces and local JSONL, report rejected examples and duplicates, and check cross-partition leakage. See [pipeline tests](../../tests/integration/test_data_pipeline.py).
- [x] Verify seeded, order-independent [group splits](../../tests/unit/test_group_splits.py) including 90/10/0, 100/0/0 and 80/10/10. The course preset reserves no local test groups.
- [x] Expose validation, preparation and inspection. Check template masks, truncation, nonempty supervision and native TRL label parity on fixtures.
- [ ] Finish the [inspection walkthrough](certificate-1-checkpoint-1.plan.md#acceptance-checklist) on reference data, including invalid tool calls, repeated sessions, duplicate traces and collated padding.
- [ ] Add explicit deduplication policy and predefined split support. Duplicate reporting alone does not remove rows.
- [ ] Extend [loss resolution](../loss-functions.md#registry-and-factory) beyond native assistant-only TRL NLL. Validate provider options, target weights and reduction; test CLI errors with alternatives and task IDs.
- [ ] Validate the [evaluation recipe](../statistical-evaluation.md#11-yaml-configuration), including grouping, seeds, primary metric, test eligibility and decision margins before final testing.

## Phase 2 — First complete SFT experiment

- [x] Implement local GPU diagnostics, explicit CPU opt-in and device placement checks for a small probe.
- [ ] Verify the integrated trainer and HF Jobs placement checks on the reference GPU. Verify the prepared Qwen model, print the device and record it in the run manifest.

- [ ] Implement [dry-run checks](../loss-functions.md#validation-stages) and confirm no parameters change. Test finite gradients, zero denominators and invalid weights.
- [ ] Implement token-weighted cross-entropy and verify that unit weights reproduce native NLL and gradients.

- [ ] Implement the [loss registry](../architecture.md#loss-functions) with native SFT cross-entropy as the baseline. Test custom loss and gradient parity, including unequal target counts, masking and accumulation.

- [x] Save local [per-attempt Parquet records](../statistical-evaluation.md#12-one-architectural-decision-i-consider-essential) and a versioned manifest. Replay a comparison offline and reject missing or duplicate pairs.
- [x] Compute [paired task bootstrap intervals](../../src/gradient_gym/evaluation/comparison/paired.py) with deterministic draws, gain in percentage points and better/worse/tied counts.
- [ ] Extend to [cluster bootstrap](../statistical-evaluation.md#4-bootstrap-confidence-intervals). Check group integrity and report uncertainty scope, absolute and relative effects, wins, losses and ties.
- [ ] Verify [exact McNemar](../statistical-evaluation.md#5-statistical-significance-testing-and-p-values) against both 400-task examples. Expect p ≈ 0.007 and 0.236. Skip unsupported designs explicitly.
- [ ] Reproduce the [terminal report](../statistical-evaluation.md#example-terminal-report), forest plot and outcome matrix from saved scores. Verify that a positive interval spanning the minimum gain yields an inconclusive practical decision.

[Section 1](overall-plan.md#1-how-i-would-position-gradient-gym) · [Section 8](overall-plan.md#8-terminal-experience-and-experiment-tracking) · [Section 9](overall-plan.md#9-evaluation-should-be-a-first-class-feature)

- [x] Implement the fixed MBPP evaluator and record base and candidate scores. [Offline tests](../../tests/integration/test_evaluator.py) cover incomplete and duplicate results.
- [ ] Verify prediction retention requirements separately from recorded scores.
- [ ] Reproduce the [full SFT baseline](../certificate-1.md#full-sft-baseline) with pinned revisions and checkpoint reload. Record the official paired evaluation and [submission evidence](../certificate-1.md#evaluation-and-submission).
- [x] Connect CLI and dashboard to shared operations and local event history. See [Make targets](../../Makefile).
- [ ] Review remaining terminal progress needs and optional Trackio integration.
- [x] Save the resolved configuration, run manifest and paired Markdown comparison.
- [x] Reload the smaller local Quick checkpoint and reproduce the paired report. See [local walkthrough](../handbook/mbpp-sft.md).
- [ ] Complete the 1.7B development comparison (39 tasks, 117 attempts per model) and review regressions before the official run.

## Phase 3 — Preference optimization

- [ ] Summarize [training seeds](../statistical-evaluation.md#3-multiple-training-seeds) and [generation repetitions](../statistical-evaluation.md#6-repeated-inference-and-generation-seeds) separately. Test pass@k and consistency without inflating the independent task count.

[Section 5](overall-plan.md#5-configuration-driven-experiments) · [Section 6](overall-plan.md#6-the-automated-data-pipeline) · [Section 7](overall-plan.md#7-abstract-classes-and-interchangeable-modules) · [Section 10](overall-plan.md#10-what-would-make-this-an-excellent-portfolio-project)

- [ ] Construct preference pairs from training tasks. Reject ties, identical alternatives and inconsistent starting contexts.
- [ ] Implement standard DPO from an SFT checkpoint with a frozen reference. Test that reference weights remain unchanged.
- [ ] Extend existing parent IDs, status and recovery records to SFT → DPO retries.
- [ ] Interrupt and resume a tiny SFT → DPO run. Verify that SFT is reused and all three models have results for the same tasks.

## Phase 4 — Selective training study

- [ ] Compare Spectrum against several seeded random selections matched by module family and trainable parameter count. Keep loss and data fixed. Report selection overhead and training time separately.

- [ ] Manually validate [Checkpoint 1.2.14](new-run.plan.md) with offline draft and run fixtures.
- [ ] Manually validate [Checkpoint 1.2.13](#checkpoint-1213--lora-and-interactive-adapter-configuration), then compare Spectrum against full SFT and LoRA with the [same quality and efficiency measures](../certificate-1.md#experiment-record).

- [ ] Use [pilot disagreement and power analysis](../statistical-evaluation.md#d-statistical-power-analysis) to plan task counts and cost. Freeze comparison families and non-inferiority margins.
- [ ] Test Spectrum non-inferiority against the declared reference. Verify Holm and Benjamini–Hochberg adjustments on known examples and report the raw results alongside them.

[Section 3](overall-plan.md#3-the-vago-solutions-research-you-remembered) · [Section 10](overall-plan.md#10-what-would-make-this-an-excellent-portfolio-project)

Reuse the [1.2.5 selection and training checks](#checkpoint-125--model-analysis-and-selective-training) for scoring, random controls, parameter receipts and frozen-weight integrity.

Use the block-range selector from 1.2.5c for last-N comparisons.
- [ ] Run E0–E5 with matched controls and a compute-matched additional SFT run. Document whether E6 fits the budget.
- [ ] Report paired confidence intervals, regression cases, peak memory, GPU hours and cost. Document negative results.

## Phase 5 — Course case study

- [ ] Lock the validation-selected checkpoints before opening the test split and report the independent sampling units, seed counts and limits of inference.

[Section 2](overall-plan.md#2-how-well-does-it-fit-the-hugging-face-course) · [Section 10](overall-plan.md#10-what-would-make-this-an-excellent-portfolio-project)

- [ ] Recheck Unit 7 eligibility, permitted methods, model and evaluation requirements against the official course.
- [ ] Prepare an independent course recipe and a separate experimental DPO recipe.
- [ ] Reproduce the evaluation from a fresh checkout. Publish a reviewed recipe, technical report and model card when ready.

## Phase 6 — Reuse at work

- [ ] Add the remaining [report views](../statistical-evaluation.md#9-how-i-would-visually-present-the-results), including bootstrap distributions, seed dots, capability heatmaps, cost frontiers, learning curves, sample-size curves and consistency plots. Check exported tables against the terminal results.

[Section 7](overall-plan.md#7-abstract-classes-and-interchangeable-modules) · [Section 8](overall-plan.md#8-terminal-experience-and-experiment-tracking) · [Section 9](overall-plan.md#9-evaluation-should-be-a-first-class-feature) · [Section 11](overall-plan.md#11-how-this-relates-to-your-existing-tracepilot-idea)

- [ ] Register an external loader and evaluator from a private package.
- [ ] Verify that credentials and raw private examples stay out of public artifacts and default tracking.
- [ ] Add HTML comparison reports and test offline operation with remote tracking disabled.

## Dashboard implementation track

Use the [six-view UI sub-plan](dashboard-ui.plan.md) for shared styling, [module ownership](dashboard-ui.plan.md#proposed-module-ownership) and the [wider backlog](dashboard-ui.plan.md#delivery-and-acceptance). For overlapping UI 1–8 work the [seven 1.2.6 plans](#checkpoint-126--unified-experiment-workflows) own delivery and acceptance; do not duplicate their checklists. See the [architecture](../architecture.md#optional-training-dashboard) for shared Python boundaries.

| Milestones | Outcome | Start when |
|---|---|---|
| UI 1–4 | Navigation and help, model acquisition, dataset inspection and reviewed experiment setup | Phase 1 contracts emerge; develop against offline fixtures first. |
| UI 5–6 | Background execution, live metrics, checkpoint inventory and manual cleanup | Phase 2 supplies a runner, durable events and artifact ownership. |
| UI 7–8 | Saved-checkpoint evaluation, cloning and comparison | Phase 2 supplies persisted scores. Extend to DPO with Phase 3. |
| UI 9 | Advisory training memory estimates | Measured trainer peaks are available. |
| UI 10 | Extend 1.2.5 analysis for Phase 4 studies and opt-in retention automation | Phase 4 selection reports and verified dependency protection exist. |

HF worker monitoring shipped in [Checkpoint 1.2](huggingface-jobs.plan.md); the dashboard stays on loopback. Terminal-only experiments never require the dashboard. See [Experiment observability](#checkpoint-121--experiment-observability) for the Run Detail extensions.

## Later extensions

- [ ] Run [loss ablations](../loss-functions.md#verification-and-experiments) after the fixed-loss selector study. Extend compatibility tests for preference, distillation and mixed objectives.

- [ ] Validate [Multi-Bootstrap](../statistical-evaluation.md#7-combining-training-seeds-and-bootstrap-sampling) on simulated crossed seeds and tasks. Check interval coverage and preserve shared task draws. Explore Bayesian hierarchical models for sparse groups.

[Section 11](overall-plan.md#11-how-this-relates-to-your-existing-tracepilot-idea) · [Section 12](overall-plan.md#12-my-critical-assessment)

- [ ] Add distillation after a teacher and student pair has a defined evaluation.
- [ ] Explore RL when a verified environment and reward function are available.
- [ ] Connect TracePilot to the run manifest and event stream.
