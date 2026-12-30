# Gradient Gym

Gradient Gym runs full-weight supervised fine-tuning on MBPP tool-use traces, then compares the saved model against its untouched base on the same held-out tasks. Use the CLI or the local React dashboard. Hugging Face Jobs is supported with offline tests; paid CUDA runs and official course acceptance are still pending.

## Try it offline

From the repo root with uv and Make, install dependencies and run a synthetic comparison:

```sh
make install
make smoke
uv run --no-sync gradient-gym list
```

Smoke needs no GPU, Docker or Hub credentials. The run starts with “Synthetic • no training or inference”. Report replay says “diagnostic only”; the scores are simulated, not evidence of model quality. Substitute the printed run UUID for `ID`:

```sh
uv run --no-sync gradient-gym verify ID
uv run --no-sync gradient-gym report --evaluation ID
```

For the dashboard, use Node 22 and npm. Run `make web`, then `make dashboard`. Open [the workspace](http://127.0.0.1:8765) and select the saved run or start **Smoke**.

## Train locally

For real training, use **Quick → Use local Quick** (Qwen3-0.6B, Adafactor, 10 updates). Start Docker first. The same workflow from the terminal:

```sh
docker pull python:3.11-slim
uv run --no-sync gradient-gym doctor
uv run --no-sync gradient-gym run configs/experiments/mbpp-local-quick.yaml --profile quick
```

Real local runs download public weights and data and require a local MPS or CUDA GPU. Generated Python runs in isolated Docker containers. Quick checks the pipeline, not model quality. The [reference recipe](configs/experiments/mbpp-sft.yaml) uses Qwen3-1.7B and AdamW and requires more memory. See [profiles and acceptance checks](docs/todos/certificate-1-checkpoint-1.plan.md).

Runs stay under `runs/` (ignored by Git). Use `gradient-gym evaluate --run ID --compare-base` to score saved weights again or `gradient-gym report --evaluation ID` to recompute the paired interval offline.

## Remote training

Start with [Hugging Face token permissions and private repository setup](docs/handbook/huggingface-credentials.md).

Run `uv run --no-sync gradient-gym doctor --remote` to validate settings only, or `uv run --no-sync gradient-gym jobs --help` to explore the CLI. Neither submits work. [Hugging Face Jobs](docs/todos/huggingface-jobs.plan.md) requires separate approval for each paid stage. Runpod, DPO, distillation and Spectrum selection are [future work](docs/todos/README.md).

## Documentation

[Python hardware import migration](docs/architecture.md#hardware-diagnostics)


[Handbook](docs/handbook/README.md) · [Checkpoint 1](docs/todos/certificate-1-checkpoint-1.plan.md)

[First experiment · Hugging Face Fundamentals](docs/certificate-1.md)

[Project plan](docs/todos/overall-plan.md) · [Architecture](docs/architecture.md) · [Implementation roadmap](docs/todos/README.md)

## Resources

- [Spectrum](https://github.com/QuixiAI/spectrum) — Select which model modules to fine-tune using their signal-to-noise ratios.
- [Hugging Face Training Agents Course](https://huggingface.co/learn/training-agents-course/en/unit0/introduction) — The course behind Gradient Gym’s first case study.
