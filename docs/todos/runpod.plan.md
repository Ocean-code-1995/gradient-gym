# Checkpoint 1.3 · Runpod and cross-provider GPU comparison

**Draft.** Design agreed; implementation and paid testing need separate approval. [Roadmap](README.md) · [Architecture](../architecture.md) · [1.1 Experiment records](experiment-artifacts.plan.md) · [1.2 Shared execution and HF Jobs](huggingface-jobs.plan.md)

## Outcome

Today the dashboard cannot compare remote offers. After 1.3, open **Compute → Compare GPUs**, click **Refresh all**, filter offers and apply one to training or evaluation without starting anything. A second, explicitly approved operation rents compute. Deliver the read-only comparison independently, even if safe Pod termination is not yet proven.

Ship one on-demand GPU per stage. Keep Hugging Face Jobs end to end for the first certificate. Support Runpod training plus Hugging Face evaluation as the first hybrid path. No spot bidding, multi-GPU scheduling, automatic cheapest-provider switching, management of unrelated Pods or automatic publication.

## One refresh, multiple providers

```mermaid
flowchart TD
    UI[Local dashboard: Refresh all] --> API[Loopback API]
    API --> C[Catalog service]
    CLI[CLI] --> C
    C -->|Parallel read| H[Hugging Face Jobs]
    C -->|Parallel read| R[Runpod Pods]
    C -. Optional adapter .-> X[Another provider]
    H --> N[Validate and normalize each response]
    R --> N
    X -.-> N
    N --> S[Timestamped provider snapshots]
    S --> V[Comparable offers and partial errors]
    V --> UI
    V --> CLI
```

1. Return cached snapshots on open with each source's last successful UTC refresh. **Refresh all** queries enabled providers concurrently through the local backend. **Retry** queries one. Coalesce clicks, bound concurrency, set independent timeouts, respect rate limits and ignore late responses from older requests. No background polling by default.
2. Use [HF hardware discovery](https://huggingface.co/docs/hub/en/jobs-configuration) via `list_jobs_hardware()`. Preserve available, low and not available. For Runpod verify the supported SDK/API against the documented [GPU catalog](https://docs.runpod.io/runpodctl/reference/runpodctl-gpu) and [datacenter inventory](https://docs.runpod.io/runpodctl/reference/runpodctl-datacenter). Pinned CLI JSON is a fallback if necessary; never scrape the pricing page. Keep credentials server-side.
3. Return one outcome per provider: fresh, stale, not configured or failed, with observation time, last success, expiry and sanitized reason. Keep successful rows visible if another source fails. Show stale rows separately, never as current bargains. Show unknown for missing values. Do not interpret an empty response as zero-priced capacity.
4. Preserve exact provider SKU, tier, location or scope, accelerator variant, GPU count, VRAM per GPU, CPU, host RAM, storage, currency, rate basis, billing increment, raw stock signal and normalized availability. Preserve native codes; never infer a regional quote by combining a global minimum price with stock in a different tier. Runpod aggregate availability can mean **either** cloud. Label broad signals and require matching scope for “available only”.
5. Compare like-for-like on-demand offers using decimal USD per allocated machine-hour. Distinguish per-GPU from total rates. Group similar hardware separately from exact matches. Expose price, freshness, capacity and workload compatibility independently. Selecting a row changes only the draft. Recheck exact offer, funds, permissions, price, projected storage and budget before dispatch. Block unknown price, stale/unavailable offers and unsupported combinations. A changed quote requires fresh consent; no substitution.

Proposed CLI parity: `gradient-gym compute compare --refresh --min-vram-gb 48 --gpu-count 1`. Share filters, quote identity and validation with the UI. Discovery never uploads files, creates a Pod, reserves capacity or launches Jobs.

## Pricing comparison

Illustrative USD/hour snapshot from [HF Jobs](https://huggingface.co/docs/hub/jobs-pricing) and [Runpod Pods](https://www.runpod.io/pricing), not hardcoded prices or availability guarantees. Compare Pod on-demand rates, not Serverless. Savings = (HF − Runpod) / HF.

| GPU | VRAM | HF | Runpod | Lower hourly rate |
|---|---:|---:|---:|---:|
| L4 | 24 GB | $0.80 | $0.69 | 13.8% |
| L40S | 48 GB | $1.80 | $1.09 | 39.4% |
| A100 PCIe vs HF A100 | 80 GB | $2.50 | $2.09 | 16.4% |
| A100 SXM vs HF A100 | 80 GB | $2.50 | $2.19 | 12.4% |

HF does not specify the A100 variant in that table. These are family comparisons, not throughput claims. Additional 48 GB Runpod candidates: A40 $0.59/h, RTX A6000 $0.69/h and RTX 6000 Ada $1.09/h. Validate fit and speed before recommending them.

Using the course’s [12-minute A100 training](https://huggingface.co/learn/training-agents-course/unit2/hands-on) and [30-minute paired L4 evaluation](https://huggingface.co/learn/training-agents-course/unit2/evaluate), with published teacher traces and **equal assumed billable time**, not measured Runpod timings:

| Path | Training | Evaluation | Total |
|---|---:|---:|---:|
| HF only | $0.500 | $0.400 | $0.900 |
| Runpod PCIe + HF evaluation | $0.418 | $0.400 | $0.818 |
| Runpod only, hypothetical | $0.418 | $0.345 | $0.763 |

The last scenario saves $0.137 per run (~15.2%, $13.70 per 100), before startup differences, idle time and storage. Against $0.50 training, break-even allocated minutes = 60 × 0.50 / rate: A40 50.8, RTX A6000 43.5, L40S 27.5, A100 PCIe 14.4, SXM 13.7. Two extra paid minutes on the PCIe nearly erase its training advantage.

HF bills starting/running minutes. [Runpod billing](https://docs.runpod.io/pods/pricing) uses seconds for Pod compute and requires credit for at least an hour of the chosen on-demand configuration. At the reviewed rates, container disk costs $0.10/GB/month while running, volume disk $0.10 running or $0.20 stopped, and network volume $0.09 independently. Verify current terms at review. Stopping is not deletion. Eight idle-inclusive hours at $2.09/h cost $16.72 before storage.

## Dashboard wireframes

Illustrative data only. Follow the [dashboard design system](dashboard-ui.plan.md#design-system). The comparison page works alone or returns to the calling experiment draft.

```text
Compute / Compare GPUs                                     [Refresh all]
HF Jobs   Updated 10:04 UTC        Runpod   Updated 10:04 UTC    [Retry]
[All providers ▾] [Cloud / region ▾] [Min VRAM 48 GB] [1 GPU] [Available only]
Provider     GPU          GB   USD/h    Stock scope       Fit ⓘ
Runpod       A40          48    0.59    Global only       Untested
Runpod       L40S         48    1.09    Available         Estimated
HF Jobs      L40S         48    1.80    Low               Estimated
Runpod       A100 PCIe    80    2.09    Unknown           Untested
HF Jobs      A100         80    2.50    Available         Course reference
L40S difference: $0.71/h · 39.4%    [Offer details] [Use for training →]

Partial failure: Runpod timed out · last known prices 09:30 UTC
[Show stale offers] [Retry Runpod]       HF Jobs results remain usable.
```

```text
New experiment / Compute                              [Compare GPUs]
Training     Runpod ▾    L40S · 48 GB ▾       $1.09/h    45 min
Evaluation   HF Jobs ▾   L4 · 24 GB ▾         $0.80/h    60 min
Output       Private Hub checkpoint · verified revision required
Training timeout estimate $0.82 + storage     Evaluation not authorized
[Preview CLI]  [Review training →]            No GPU reserved

Run / Resources       Pod ID · elapsed · last heartbeat · est. spend
[Loss curves] [Logs] [Artifacts] [Cancel and release owned Pod]
Cleanup pending · billing may continue               [Check status]
```

Use strict runtime validation, per-provider query state, keyboard-accessible sorting and ⓘ explanations. Render narrow layouts, both themes, reduced motion and textual stock labels. Display unconfigured, empty, partial, stale and offline states. Do not confuse an offer with a measured GPU or an estimated price with a bill.

## Execution and storage

```mermaid
flowchart TD
    A[Review stage and cost] --> B[Confirm Runpod training]
    B --> C[Owned disposable Pod with independent expiry]
    C --> D[Shared CUDA worker and SFT trainer]
    D --> E[Verify private Hub checkpoint and journal]
    E --> F[Terminate Pod and confirm release]
    C -->|Failure or cancel| G[Bounded diagnostic recovery]
    D -->|Failure| G
    E -->|Upload failure| G
    G --> F
    W[Independent watchdog] -->|Deadline| F
    F -->|Verified checkpoint only| H[Review HF evaluation separately]
    H -->|Confirm| I[Fresh base and candidate in one HF Job]
    I --> J[Local comparison and replay]
```

Proposed hybrid overlay, not executable today. Hardware strings below are internal aliases; resolve exact provider IDs and location before confirmation.

```yaml
execution:
  provider: huggingface
  require_gpu: true
  training:
    provider: runpod
    hardware: l40s-48gb
    timeout: 45m
  evaluation:
    hardware: l4x1
    timeout: 1h
  budget:
    max_estimated_cost_usd: 3.00
artifacts:
  model:
    provider: huggingface
    repository: YOUR_USERNAME/qwen3-1.7b-mbpp-sft
    visibility: private
```

- Extend `execution/providers/registry.py` and `execution/routing.py` from 1.2. Add `providers/runpod/` for client, catalog/pricing, Pod operations and lifecycle. Share deployment, CUDA preflight, trainer, monitoring and [1.1 writer/reader](experiment-artifacts.plan.md). Use one SFT implementation. Provider overrides apply only to the named stage. Storage is independent.
- Prefer disposable storage. Verify private output permissions, revision, hashes and reload compatibility. No local weight transfer required. Preserve dated artifacts, redacted journals and live loss replay. Keep the Runpod control key outside the worker, browser and artifacts. Limit upload access to the target. No credentials in generated-code execution.
- Before provisioning, establish an independent maximum lifetime that survives laptop sleep and worker crashes. If unavailable, **disable paid Runpod execution**. Persist ownership, request key, provider ID, deadline and quoted rate. Reconcile uncertain submissions; never blindly retry. Release only resources created by this run, never pre-existing research Pods or shared volumes.
- On success, verify uploads before normal termination. On failure or timeout, bound recovery, report incomplete artifacts and prioritize the expiry deadline. Verify termination through [Pod management](https://docs.runpod.io/pods/manage-pods), separately inventory retained storage and warn about outstanding charges. Cancellation is pending until acknowledged. No automatic paid retry.
- Preserve the [1.2 official evaluation contract](huggingface-jobs.plan.md#experiment-boundaries). Runpod-only evaluation is a development option only after isolation is verified. Never pass off estimated costs as a verified compatible evaluation.

## Research follow-up

Compare A100, L40S and A40 on matched full SFT, then LoRA when implemented. Hold revisions, data split, precision, effective batch, seeds and evaluation fixed. Repeat runs; record setup, idle and training time, tokens/s, peak memory, billed cost, cost per million tokens and paired score uncertainty. Show cost versus quality and highlight non-dominated choices. Only predict from comparable historical runs; show sample size and uncertainty. Recommendations never provision compute.

## Decisions and acceptance

Open questions: which supported Runpod interface provides a tier-specific quote and inventory together? Which independent expiry mechanism and durable log transport pass disconnect tests? Can the course evaluator reload the exact remote checkpoint? Keep unsupported capabilities disabled.

- [ ] **1 · Contract fixtures.** Test normalization, price units, variants, count, location, tier, missing values, stale quotes and incompatible protocols. Add a fake third provider without changing UI logic.
- [ ] **2 · Read-only page.** Verify one click queries both sources, duplicate clicks coalesce, late responses are ignored and one failure leaves the other usable. Exercise keyboard, mobile, CLI parity, retry and draft restoration. Assert zero provisioning or upload calls. With permission, compare timestamped results to both provider consoles.
- [ ] **3 · Lifecycle simulation.** Test insufficient funds, price change, duplicate requests, orphan detection, failed upload, watchdog expiry, lost connectivity, cancellation, retained volumes and unrelated Pod protection. Run Python checks, dashboard build and browser fixtures.
- [ ] **4 · Separately authorized probe.** Verify the requested CUDA worker, budget review, live telemetry, controlled expiry while disconnected and final resource state. Record actual charges and any remaining storage.
- [ ] **5 · Authorized hybrid walkthrough.** Select Runpod training, recover both loss series after reconnect, verify private weights and termination. Separately confirm HF evaluation, compare imported and original results and replay offline. Do not publish or submit.
- [ ] **6 · Handoff.** Record commands, evidence, costs and limitations. After explicit acceptance, publish `docs/handbook/runpod.md`, link the handbook and update the roadmap.
