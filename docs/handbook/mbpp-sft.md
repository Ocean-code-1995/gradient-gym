# Inspect MBPP traces, train a model and compare it with the base

Use the local **Quick** profile to run ten real full-weight SFT updates on Qwen3-0.6B. You'll inspect which tokens contribute to loss, watch training and validation, and compare the saved model with its untouched base on eight Python programming tasks. This checks the workflow, not certificate readiness or general model quality.

## 1. Start the dashboard

Use a terminal in the Gradient Gym repository root. You'll need uv, Node.js 22, npm, Docker Desktop (or a running Docker Engine) and a supported Apple MPS or NVIDIA CUDA GPU. Allow network access for the first downloads and Hugging Face revision checks. No paid job is submitted.

On a fresh checkout, install the Python environment and build the UI once:

```sh
make install
make web
```

Start Docker. Pull the evaluation image if it isn't already installed, then start the dashboard:

```sh
docker pull python:3.11-slim
make dashboard
```

Leave the terminal open and visit [Gradient Gym](http://127.0.0.1:8765). On subsequent visits, run just `make dashboard` if the server isn't already running. Stop the server with Ctrl+C. Closing the browser does not cancel a training job; use **Cancel** on its run page.

## 2. Select the Mac-friendly recipe

1. Click **New experiment** and select **Quick**.
2. Click **Use local Quick · 0.6B · Adafactor, batch 1**. **Quick alone changes the run length, not the model.** The reference 1.7B model ran out of memory on a 24 GB Apple M4 with both AdamW and Adafactor.
3. Open **Advanced settings & YAML**. Compare the settings with the [local Quick recipe](../../configs/experiments/mbpp-local-quick.yaml): Qwen3-0.6B, Adafactor, microbatch 1, accumulation 1, learning rate 0.00001, assistant-only NLL and 10% validation. Quick overrides the YAML epoch and validation schedule with ten updates and validation every two steps.
4. Click **Doctor**. On Apple Silicon, look for `mps:0` and a successful forward/backward probe. On NVIDIA, expect CUDA. This tests a tiny model, not full-run memory capacity. Real training does not fall back to CPU.

**Smoke** is a synthetic replay with no training. **Development** uses the full configured training partition and three attempts per validation task. Stick with Quick for this walkthrough.

## 3. Validate, prepare and inspect the dataset

Click **Validate** and confirm. This checks the [MBPP teacher traces](https://huggingface.co/datasets/training-agents-course/mbpp-teacher-traces), including message order, tool calls, arguments and matching responses. It does not train a model. The verified release had 1,380 traces, 385 unique tasks, no duplicate traces and no rejected rows.

Return to **New experiment**, check that the local Quick settings are still selected, then click **Prepare** and confirm. Preparation includes validation, so you can skip the separate validation job on later runs.

Gradient Gym keeps every solution to a given task in the same partition. Otherwise, it could train on one solution and evaluate on another solution to the same problem.

| Partition | Default split | Quick subset | Quick traces |
|---|---:|---:|---:|
| Training | 346 tasks | 16 tasks | 56 |
| Validation | 39 tasks | 8 tasks | 32 |

Quick selects whole groups from the existing split. It does not use the official course test set. The 56 training traces are the available pool, not the number consumed in ten single-example updates.

When preparation succeeds, click **Inspect labels**. Expand a training example and a validation example. Each line reads `input ID → label  token`. The sample limits what you see, not which examples get checked.

```text
Illustrative trace                     Role in training
User: Write a reversing function.      Context only (−100)
Assistant: run_python(...code...)      Prediction target
Tool: Execution successful.            Context only (−100)
Assistant: The function is ready.      Prediction target
```

A label of `-100` means the model can read the token but isn't scored on predicting it. Check that assistant code is supervised and tool output isn't. The supervised percentage tells you how much of the example contributes to loss. Before training, Gradient Gym checks prepared IDs and labels against native TRL.

## 4. Run the comparison

From the completed preparation page, click **Train from prepared data** and then **Confirm resume**. Here, “resume” means reuse the prepared inputs and start from the original base weights, not restore an optimizer checkpoint.

```mermaid
flowchart LR
    A[Score untouched base] --> B[Train from original weights]
    B --> C[Save and reload candidate]
    C --> D[Score same tasks]
    D --> E[Compare paired scores]
```

Two alternatives:

- **Pause after baseline:** From **New experiment**, select the same preset, click **Baseline** and confirm. Inspect the score, then click **Train from prepared data** on that baseline job. A complete baseline is reusable only when the evaluation protocol matches.
- **Run unattended:** From the configured experiment, click **Review quick → Confirm run** to prepare, score, train and compare without pausing.

## 5. Watch the live loss chart

During base scoring, expect an attempt counter rather than a loss curve. Training then adds ten training observations and five validation measurements at steps 2, 4, 6, 8 and 10. Check **Device** and expand **Event history** for learning rate and gradient norm. Reopen the job from **Run history** if you close the tab.

Single-example training loss is noisy. A falling training loss with rising validation loss can suggest overfitting, but ten updates are too few to diagnose a trend reliably. Validation loss measures prediction of assistant tokens. The next stage tests whether generated code actually works.

## 6. Read and reproduce the result

Gradient Gym reloads the saved candidate in a fresh process. Both models receive the same original MBPP problems, not teacher solutions. Generated Python runs in isolated Docker containers. Passing two of three tests earns 2/3 for that attempt. The comparison averages attempts within each task, then weights tasks equally.

Under **Paired comparison**, expand the improved/regressed/tied summary to inspect individual tasks. Click **Export report** to save the Markdown summary.

| Measured local Quick example | Result |
|---|---:|
| Base → SFT | 29.17% → 37.50% |
| Change | +8.33 percentage points |
| Paired 95% interval | 0.00 to +25.00 percentage points |
| Improved / regressed / tied | 1 / 0 / 7 |
| Training through save, including validation | 86.1 seconds on Apple M4 |

These are observations, not expected targets. The interval comes from 5,000 bootstrap resamples of paired task differences. It includes zero, and only one task improved. This run does not establish a reliable improvement or measure variability across training seeds.

- **Evaluate saved weights** scores the candidate again without training and reuses a compatible baseline when available.
- **Refresh both models** repeats inference for both models without retraining.
- **Offline replay** recomputes the statistics from saved attempts without inference. Use the evaluation ID, which differs from the original training ID after re-evaluation.

## Evaluate a saved checkpoint independently

Open **Checkpoints → Evaluate model** or use the same button on a completed training run.
The reference defaults to the pinned original; the candidate shows model, method, strategy,
seed and run ID. Spectrum’s selection percentage is not the share of trainable parameters.
Swap reverses the sign: gain is always candidate minus reference. Changing architectures
or using an unknown starting revision is exploratory, not a controlled training effect.

1. Choose **Standard** for single-turn MBPP Python generation. Quick uses the first 8 sorted
   test IDs once, Full the first 257 three times. The first example is shown and scored.
   Avoid tuning on test data. For the course, only use **Fundamentals** on eligible
   Jobs checkpoints; it uses the pinned course script and returns aggregate evidence.
2. For Standard, install the training dependencies, start Docker locally and have
   `python:3.11-slim` available before review. Local GPU requires downloaded weights.
   Jobs requires accessible Hub models. Both need the public MBPP data; model metadata
   checks may contact the Hub. The optional prior reference must match the protocol,
   compute, revisions and verified evidence. Disable reuse if any differ.
3. Review the revisions and timeout estimate. **Stop before confirmation for a dry run.**
   Jobs stages generated answers in the private bucket. Keep the dashboard open or return
   to sync. GPU completion is followed by scoring in isolated local Docker containers.
   Keep Docker running. The portable result records scores and seeds, not answers.
4. Open **Evaluation → View results**. Check the gain interval, task outcomes and robustness.
   Use Statistics for offline analysis; Quick is diagnostic. No individual task scores
   or new resampling can be recovered from historical aggregate course summaries.
   In existing Parquet columns, base means reference and sft means candidate.

## Terminal equivalents

The dashboard also shows CLI-started runs. The following commands were exercised during local verification; replace the example IDs with those printed on your machine. The first command starts a **new** training run.

```sh
uv run --no-sync gradient-gym run configs/experiments/mbpp-local-quick.yaml --profile quick
uv run --no-sync gradient-gym evaluate --run <run-id> --compare-base
uv run --no-sync gradient-gym report --evaluation <evaluation-id>
```

For the last two commands, replace the entire placeholder, including angle brackets, before running. The verified run and re-evaluation IDs are in the [verification record](../todos/certificate-1-checkpoint-1.plan.md#verification-record--local-quick). Those files exist only on the machine that produced them.

## Find artifacts and troubleshoot

Under `runs/<experiment>/runs/YYYY-MM-DD/HHMMSS_<name>_<short-id>/`, inspect `manifest.json` for the full ID, `config/resolved.json` for pinned revisions, `data/split.json` for assignments, `data/quality.json` for token statistics, `logs/events.jsonl` for events, `training/performance.json` for timings and `checkpoints/final/` for retained weights. Under `evaluations/YYYY-MM-DD/HHMMSS_<name>_<short-id>/`, look for `protocol.json`, `attempts.parquet`, `comparison.json` and `report.md`. Runs are ignored by Git; back them up separately if needed.

| Symptom | What to do |
|---|---|
| Dashboard unavailable or blank | Check the server terminal. If the UI build is missing, run `make web` and restart `make dashboard`. |
| Data actions disabled | Switch from Smoke to Quick and select the local preset. |
| Scorer image missing | Start Docker and run `docker pull python:3.11-slim` in the active Docker context. |
| GPU unavailable or out of memory | Check Doctor, close other GPU-heavy apps and verify the 0.6B preset. Use a larger GPU for the reference recipe. |
| Local worker busy | Wait for the active job to finish or cancel it from its run page before retrying. |
