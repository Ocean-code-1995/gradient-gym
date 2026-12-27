# Checkpoint 1.2 · Shared remote execution and Hugging Face Jobs

**Depends on [Checkpoint 1.1](experiment-artifacts.plan.md).** Reuse the writer, reader, UTC date layout, event identities and versioned manifests. Resolve IDs and paths once on the coordinator. Sync committed event ranges and verified artifacts, not live SQLite files. Publish immutable remote objects before their completion manifest; retries must not duplicate records.

**Merged in #3 · Offline checks passed. Live validation and user acceptance pending.** No live jobs, uploads or publication during offline verification.

### Implementation decisions

- Personal namespace only. Local HF login controls Jobs. Training requires a separate fine-grained `GG_HF_MODEL_TOKEN` scoped to a manually created empty private model repository. Probe and evaluation receive no secrets. Require readable credit balance and expiring confirmation per attempt.
- Use private per-attempt buckets for a read-only hashed bundle and durable event/report output. Retain for recovery; storage may incur charges. Poll from an open dashboard or CLI and backfill on return.
- Pin the Jobs UV Python 3.12 image by digest and supply CUDA via locked Linux PyTorch wheels. Run the pinned course script separately with inline dependencies. Verify compatibility in paid probes.
- Quick and development train only. Explicit Fundamentals scoring is distinct from local development scoring. Keep handbook gated on acceptance.

[Roadmap](README.md) · [Local Quick guide](../handbook/mbpp-sft.md) · [Checkpoint 1](certificate-1-checkpoint-1.plan.md) · [Architecture](../architecture.md) · [Dashboard](dashboard-ui.plan.md)

## Outcome

**Before #3:** Local Quick works with Qwen3-0.6B. Full Qwen3-1.7B ran out of memory on the 24 GB Apple M4. The remote doctor validates settings only. Model loading refuses remote execution, the runner starts local processes, and the development scorer needs Docker.

**Target workflow:** From the Mac, select a training GPU and an evaluation GPU, review cost, train Qwen3-1.7B with Gradient Gym and watch measured training and validation loss in the existing dashboard. Reopen a disconnected run, verify the private checkpoint and explicitly start the official paired evaluation without retraining. The same actions must work from the CLI without Node or a browser.

Keep the dashboard on loopback. No inbound connection to the Mac, permanent server, GitHub push or mandatory Trackio Space. No automatic provider fallback, distributed training, other cloud integrations, public uploads, certificate submission or automatic paid retries.

## Workflow and ownership

**Your Mac controls the run; Hugging Face executes it.** After account setup, the local dashboard is the place to select GPUs, start or cancel jobs, watch losses and review results. The local backend initiates all provider connections. Return arrows show data retrieved over those connections, not incoming connections to your Mac.

```mermaid
flowchart LR
    subgraph Mac["Your Mac"]
        UI["React dashboard"]
        API["Local API and experiment service"]
        DB["SQLite history and reports"]
        CLI["Terminal"]
        UI -->|Select GPU and confirm| API
        CLI --> API
        API -->|Save events| DB
        DB -->|Replay| API
        API -->|GPU options, live losses and results| UI
    end
    subgraph HF["Hugging Face"]
        Jobs["Jobs API"]
        Train["Training GPU"]
        Eval["Evaluation GPU"]
        Hub["Hub: pinned dataset and base model"]
        Model["Private trained model"]
        Logs["Logs, metrics journal and reports"]
        Jobs -->|Training job| Train
        Jobs -->|Separately approved job| Eval
        Hub --> Train
        Hub -->|Base model| Eval
        Train -->|Save| Model
        Model -->|Read-only| Eval
        Train --> Logs
        Eval --> Logs
    end
    API -->|Discover GPUs, submit or cancel| Jobs
    Jobs -->|Prices, availability and job status| API
    Logs -->|Stream and backfill| API
    Model -.->|Download on request| API
```

| Local dashboard action | What crosses the connection |
|---|---|
| Select **Hugging Face Jobs** | Refresh GPU availability and pricing. Selecting hardware does not reserve it or start billing. |
| **Confirm paid training** | Send the approved code bundle, configuration and pinned Hub references. The worker fetches weights and data directly from the Hub. Persist the returned job ID locally. |
| Watch **Metrics** or reopen the run | Stream measured training and validation loss through the local API to the chart. On reconnect, fetch status and missing events by job ID and cursor, not by relaunching the job. |
| **Cancel job** | Send a cancellation request for that job ID. Show pending until Hugging Face confirms the outcome. |
| **Review evaluation** | Show the saved model revision, evaluation GPU and quote. Only a separate confirmation starts evaluation. Sync the report and paired comparison back to the Mac. |
| **Download locally** | Fetch the selected checkpoint only on request, after checking disk space. Verify its revision and checksums. Remote evaluation never requires this download. |

### Module responsibilities

| Boundary | Responsibility |
|---|---|
| `config/models/` | Strict local vs Hugging Face options, stage hardware, timeouts, budget, output destination and protocol. Preserve local YAML. |
| `pipeline/` | Resolve recipes and stage dependencies. Persist intent before dispatch. Coordinate preparation, training, evaluation and replay outside HTTP handlers. |
| `execution/providers/` | Small typed provider interface: list hardware, estimate, submit, inspect, stream logs, cancel. Local adapter preserves subprocess behavior. Hugging Face adapter wraps the SDK, including account and availability checks. |
| `execution/deployment/`, `execution/worker/` | Package approved inputs, verify hashes and CUDA runtime, then invoke shared data and training code. The worker executes a stage; it never recursively submits another job. |
| `tracking/`, `artifacts/` | Normalize events, reconcile history, verify private outputs and synchronize small reports. Do not download model weights by default. |
| `evaluation/evaluators/` | Separate development scoring from a pinned course evaluator. Never assume nested Docker is available. |
| `dashboard/src/` | Compute selector and review in features; typed transport and subscription hooks outside components; reuse the run detail, loss chart and comparison views. |

Keep provider location separate from accelerator placement. Resolve CUDA on the actual worker, not on the submitting Mac. Refactor the local-only guards at the orchestration boundary; do not simply remove them. The remote training stage must not require the local evaluation Docker image.

## Shared contracts for Checkpoint 1.3

Build the first remote adapter against [the Runpod comparison requirements](runpod.plan.md#one-refresh-multiple-providers), without provisioning Runpod in 1.2. Use a registry of capabilities, not provider conditionals in UI components. Separate read-only catalog discovery from execution permissions.

- Resolve training and evaluation provider overrides before the global default. Start with local and HF adapters. Reject unsupported combinations before dispatch. Never inherit a different provider’s hardware ID or credentials. Keep the first certificate path HF-only.
- Return typed offers with provider, SKU, scope, tier, GPU variant/count, per-device VRAM, currency, rate basis, billing increment, raw and normalized stock, timestamp and expiry. Include per-source failures and unknown values. Expose one backend service to both UI and CLI.
- Share the pinned CUDA worker, deployment bundle, run and attempt IDs, monitoring and 1.1 artifact store contracts. Model storage need not match compute. Distinguish execution completion from confirmed resource release; persist both.

## Configuration and cost review

See the [complete remote recipe](../../configs/experiments/mbpp-hf.yaml). Overlay on [the reference recipe](../../configs/experiments/mbpp-sft.yaml). Keep preset defaults editable. Show resolved values and CLI equivalent before confirmation.

```yaml
execution:
  provider: huggingface
  device: auto
  require_gpu: true
  training:
    hardware: a100-large
    timeout: 30m
  evaluation:
    hardware: l4x1
    timeout: 1h
  budget:
    max_estimated_cost_usd: 3.00
artifacts:
  save: {prepared_dataset: false}
  model:
    repository: YOUR_USERNAME/qwen3-1.7b-mbpp-sft
    visibility: private
evaluation:
  protocol: hf_training_agents_fundamentals
```

Selecting a protocol does not authorize a benchmark run. Preserve existing `provider: local` defaults. Reject remote MPS, CPU fallback, unsupported multi-GPU flavors and invalid method/loss combinations before submission.

1. Authenticate locally via `hf auth login`. Check account, billing namespace, Jobs permissions, private artifact access and positive [credit balance](https://huggingface.co/settings/billing). Show unavailable information as unknown, not zero. Never purchase credits automatically.
2. Read the live catalog via `list_jobs_hardware()`. Show identifier, VRAM per GPU, CPU, RAM, storage, hourly price, availability and refresh time. Mark tested, estimated, unsuitable and unknown configurations separately. Never switch GPUs silently.
3. Show estimated runtime cost and timeout-based exposure separately. Example only: A100 at $2.50/h × 30 minutes plus L4 at $0.80/h × 60 minutes = $2.05 for one attempt each. This is not a billing cap. Include startup, rounding and possible storage charges in the review. Refresh stale quotes; block unavailable hardware, missing prices or estimates over budget.
4. Dry run is read-only: no bucket sync, repo creation, secret forwarding or job launch. Paid confirmation binds the exact stage, account, recipe and bundle hashes, output, GPU, timeout and price. Changes invalidate confirmation. Require a new review for retries or follow-up jobs. An offline coordinator cannot start the next stage.

## Local dashboard

Illustrative wireframes, not live prices or measurements. Extend [the existing design system](dashboard-ui.plan.md#design-system). Hide cloud controls when Local is selected.

```text
New experiment / Compute                  [Local] [Hugging Face Jobs ✓]
Account    personal · connected            Credits: unavailable   [Refresh]
Training   A100 · 80 GB    $2.50/h   ▾      Timeout 30 min   ⓘ
Evaluation L4   · 24 GB    $0.80/h   ▾      Timeout 60 min   ⓘ
Output     YOUR_USERNAME/qwen3-1.7b-mbpp-sft · private
[Check compatibility]  [Preview CLI]  [Review training cost →]

Review training only · A100 · 30 min · one attempt
Estimate ~$0.50    Timeout estimate $1.25    Evaluation not authorized
[Back]                                      [Confirm paid training]
```

```text
MBPP / Full SFT     Running · A100      [Open HF job ↗]   [Cancel job]
Step 50 / 156       Elapsed 06:42       Peak VRAM 28.4 GB   Est. $0.28
Loss ⓘ              ━ Train 0.48        ◆ Validation 0.51
    │╲
    │ ╲    ◆      ◆      ◆
    │  ╲____________________
    └─────────────────────── step
Connected · last event 2 s ago              [Metrics] [Logs] [Artifacts]

After training · Private checkpoint verified · revision 7a93f…
[Open on Hub ↗]  [Download locally]  [Review evaluation →]
```

Use live, stage-local steps. Keep raw losses and show validation only at measured steps. A 100/0 run has no validation series; explain why. Distinguish waiting, stale, disconnected, cancelled and failed. Show actual device, precision, learning rate, throughput and stage progress when available. Use typed ⓘ help, accessible summaries, keyboard navigation, both themes, reduced motion and narrow layouts. Never rely on color alone.

## Deployment and recovery

- Build a minimal allowlisted wheel or package bundle, resolved recipe and dependency manifest; hash each. Record the source revision when available and a content digest even for uncommitted changes. Exclude credentials, caches, runs, local datasets, virtual environments and UI dependencies. Preview files, destination and size before transfer. Use a private read-only input mount and pinned Linux CUDA image; verify Linux wheels independently of the Mac environment.
- Fetch approved public inputs by pinned revision. Record dataset, tokenizer, chat template, prompts, tools, seeds, split assignments and effective trainer settings. Check prepared labels against native TRL, supervised tokens and longest batch before updating weights. Record actual hardware, trainable modules, peak memory, timing, throughput and finite weight changes.
- Use fine-grained credentials. Keep job-control credentials on the local backend. Grant only required private output access to the trusted training worker via secrets. No tokens in YAML, frontend, logs or manifests. Never pass a write token to generated code.
- Upload safetensors, tokenizer and sanitized model metadata to a new private destination. Check visibility before writing, verify immutable revision and reload before declaring success. Persist redacted metrics, reports and checksums separately. A missing upload is an incomplete run, not success. Report partial results, never silently retrain.
- Persist run, stage, attempt, request key and provider job ID. Label submissions with the request key. After an ambiguous response, reconcile against provider history before allowing another submission. If unresolved, stop for manual review. Cancellation remains pending until confirmed by the provider. Never equate a lost connection with cancellation.
- Emit versioned structured events to logs and a private durable journal. Local monitor validates and redacts, persists once to SQLite, then serves history plus SSE. Deduplicate by run/stage/attempt/event ID, **not step**. Use cursors, backfill gaps and reject unsupported versions. Preserve separate training and validation observations at the same step. Reconcile terminal state and artifact hashes even if logs have expired.
- Closing the tab or sleeping the Mac must not terminate an already submitted job. After restart, recover job status and missing measurements before resuming live updates. While disconnected, do not promise live delivery. Stop old subscriptions on run switches; ignore late responses.

## Experiment boundaries

| Mode | Purpose and required evidence |
|---|---|
| Remote Quick | Qwen3-1.7B, full AdamW SFT, 16 training groups, 8 validation groups, 10 updates, validation every 2. Verify five validation points and ten train points. No certificate claim. |
| Development | Default 346/39 task split. Keep validation loss and development scoring separate. Compare base and candidate on the same 39 IDs, 3 attempts per task, using a verified isolated scorer. Block remote development scoring until isolation is proven; never silently substitute the course benchmark. |
| Course reproduction | Separate preset using all 1,380 published traces, no validation scheduling. Compare effective batch, gradient accumulation, precision, optimizer and dependency versions against the pinned Unit 2 script. Do not label a modified recipe an exact reproduction. |
| Frozen Fundamentals evaluation | After candidate selection, run the pinned Unit 1 evaluator on a separate GPU. Fresh base first and candidate second **in the same job**, base tokenizer, 257 tasks × 3 attempts per model. No cached baseline. Keep hidden grading and publication outside this workflow. |

Use our trainer and the published teacher traces. For the official evaluator, mount the verified candidate read-only, check the revision, omit credentials from the evaluation process and use its dedicated coding environment. Preserve the original `[compare]` line, scorer revision, command and logs. Retain per-task data when available; do not reconstruct attempts from summaries. Verify any additional instrumentation against unmodified scoring. Compare mean fractions passed per task, paired differences and the 5,000-draw, seed-0 bootstrap interval. Never infer training-seed uncertainty or a certificate pass from this interval.

## Decisions to resolve before enabling paid runs

- Verify private bucket permissions, retention, upload recovery, storage cost and cleanup for deployment bundles and journals. Decide whether to use a private Hub repository for small reports instead.
- Prove the pinned Linux runtime can load the saved checkpoint in the course vLLM environment. Resolve dependency differences before claiming parity.
- Choose an isolated development scorer compatible with the remote environment. Keep the local Docker path available. Do not expose the host Docker socket or run generated Python directly on the training host.

## Implementation and acceptance checklist

Each paid step requires its own explicit authorization. Record commands, versions, job IDs, costs and measured outcomes separately from user acceptance.

- [x] **1 · Offline provider contract.** Implement typed requests, provider adapters, hardware discovery and quote review. Test with fake SDK responses: missing permissions, insufficient balance, price changes, missing VRAM, unavailable GPU, over-budget requests and invalid settings. Prove CLI and UI resolve identical requests and dry runs cause no writes.
- [ ] **2 · Delivery and monitoring.** Test bundle exclusions, secret redaction, immutable manifests, invalid uploads, duplicate clicks, uncertain submission, cancellation races and offline recovery. Exercise strict TypeScript parsing, zero vs missing metrics, out-of-order and malformed events, sparse validation, stale streams and switching runs. Run Python checks and dashboard build plus browser tests. Preserve local Quick and CLI-only operation.
- [ ] **3 · Authorized CUDA probe.** From the Mac select an A100, review a five-minute timeout and confirm one probe. Verify CUDA, BF16, framework imports, actual placement, tiny forward/backward and private artifact round trip. Compare provider identity and billed time to the preview. A dry run is not this test.
- [ ] **4 · Authorized remote Quick.** Start from the UI, observe both losses while the job runs, close and reopen the tab, disconnect and restart the monitor. Confirm one job, no duplicate points, correct ID, verified private weights and fresh reload. Confirm the GPU selector reflects the provider catalog and the local history recovers all ten training and five validation measurements. Verify that reconnecting neither submits evaluation nor downloads weights. Test the explicit download and checksum check with a small fixture. Repeat observation from CLI. Verify failure states and cancellation with fixtures before any paid cancellation test.
- [ ] **5 · Development and official comparison.** Verify the 39-task path separately from the frozen benchmark. After approval, train the chosen recipe, select the evaluation GPU locally and confirm a separate paired job. Check original output against imported results and offline replay where raw records exist. Confirm no model publication or certificate submission.
- [ ] **6 · Handoff.** Present evidence and unresolved limitations. After user acceptance only, write the Hugging Face Jobs handbook how-to, link it from the handbook index and this plan, update the roadmap and close the milestone.

Before handing off to 1.3, test the registry with a second fake provider: stage overrides, partial catalog failure, price changes and provider-specific cleanup must not alter the local or HF training implementation.

## Verification record and next run

The following evidence is from the original implementation. Later [recovery tests](../../tests/integration/test_job_recovery.py) and [dashboard tests](../../dashboard/src/features/) expand offline coverage. Keep the delivery checklist open until the full set of scenarios is confirmed. Do not infer live GPU readiness from simulated jobs.

- Ran `HF_HUB_OFFLINE=1 UV_OFFLINE=1 make check` (47 tests plus lint, format, typing and lock check) and `make web` (clean install, four React tests, type check and production build; non-blocking bundler warnings). Earlier smoke check: local CLI in temporary storage.
- [Worker tests](../../tests/integration/test_hf_worker.py) exercise the packaged recipe, preparation, SFT orchestration and private upload with synthetic traces, a CPU layer, simulated CUDA, trainer and Hub. The worker keeps the reviewed provider and selects CUDA separately. Interrupted uploads produce no receipt.
- If the provider completes before the receipt appears, monitoring shows **Synchronizing artifacts**. Sync checks again without resubmission, using a persisted five-minute grace period from the first missing receipt. A corrupt receipt fails immediately. [React tests](../../dashboard/src/features/Compute.test.tsx) cover stream replay, switching runs, failed cancellation and synchronization, price changes and expiry.
- [Offline SDK fixtures](../../tests/integration/test_jobs.py) cover review and declined CLI confirmation, control-token rejection, missing billing access, timeout exposure, stale and changed quotes, unavailable hardware, private mounts, partial catalog failure, duplicate submission, ambiguous response reconciliation, cancellation races, observation gaps, incomplete receipts, explicit download and a separate course evaluation. No raw attempt reconstruction.
- Chromium with an offline fake SDK: reviewed probe and training, invalidated approval by editing timeout, confirmed only simulated jobs, observed a same-step zero validation loss after reload, saw pending cancellation, checked light/dark and 375 px width. Separate simulated walkthrough covered completed training, download, evaluation review and confirmation, score display and report export after reload.
- Anonymous read-only hardware discovery parsed 22 NVIDIA offers, including the A100 and L4 presets. Pinned the UV container by registry digest and [the course evaluator](https://github.com/huggingface/training-agents-course/blob/65b2aa74e5b3e6bb1abaea2228ee7cdb3220a4c1/scripts/unit1/evaluate.py) by revision and SHA-256. A Linux x86-64 Python 3.12 torch wheel is listed in the lock; neither Linux installation nor CUDA execution has been verified.
- Remaining: authenticated permission checks, real mounts and bucket flush timing, recovery across an actual outage, GPU placement and memory, vLLM and course compatibility, measured cost and cleanup. Job listing is a read-access check, not proof of launch permission. The remote development scorer remains blocked. The course script fetches its benchmark using its own defaults. Exact course reproduction, certificate submission and publication are not implied.

### Operator sequence

Run from the repository checkout after installing the locked extras. Authenticate locally using `hf auth login`. Use a personal account with Jobs, bucket and billing read access plus sufficient credits. Review the actual machines and timeout charge before confirming. The dashboard uses the same operations under **New experiment → Hugging Face Jobs**.

```bash
# Read-only: no reservation, upload or submission
uv run gradient-gym jobs catalog
uv run gradient-gym jobs review configs/experiments/mbpp-hf.yaml --stage probe
```

For the first live check, change `review` to `start` only with explicit authorization. The five-minute probe requires typing the displayed phrase or pressing the paid confirmation button. Setup time counts toward the timeout. Inspect the job ID and verified CUDA receipt before considering training.

For training, copy the preset, replace YOUR_USERNAME and choose an empty private model repo you own. Supply a separate fine-grained model write token as `GG_HF_MODEL_TOKEN` to the local backend, never in the recipe. The coordinator rejects a missing or identical token; the operator must verify the actual scope. Use `jobs review <recipe> --profile quick`, then a separate confirmation via `jobs start`. Reopen the run or use `jobs watch <run-id>` to poll. Use `jobs sync <run-id>` for one update and `jobs cancel <run-id>` to request cancellation. Closing the dashboard does not stop billing.

Only after successful training: `jobs download <run-id>` is optional. `jobs review <run-id> --stage evaluation` previews a separate evaluation. The course job mounts pinned weights and the base read-only, without the model-write credential. Reopen its report via `gradient-gym report --evaluation <evaluation-run-id>`. Keep the named private bucket for recovery until local verification; review storage charges and remove unneeded buckets manually.

## References to recheck before deployment

[Course setup](https://huggingface.co/learn/training-agents-course/en/unit0/setup) · [Unit 2 SFT](https://huggingface.co/learn/training-agents-course/unit2/hands-on) · [Unit 2 evaluation](https://huggingface.co/learn/training-agents-course/unit2/evaluate) · [Fundamentals rules](https://github.com/huggingface/training-agents-course/blob/main/units/en/unit4/certificate.mdx)

[Jobs SDK](https://huggingface.co/docs/huggingface_hub/guides/jobs) · [Configuration and volumes](https://huggingface.co/docs/hub/jobs-configuration) · [Pricing](https://huggingface.co/docs/hub/jobs-pricing) · [Training script](https://github.com/huggingface/training-agents-course/blob/main/scripts/unit2/train_sft.py) · [Evaluator](https://github.com/huggingface/training-agents-course/blob/main/scripts/unit1/evaluate.py)
