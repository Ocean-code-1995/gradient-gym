# Gradient Gym

Gradient Gym runs full-weight supervised fine-tuning on MBPP tool-use traces, then compares the saved model against its untouched base on the same held-out tasks. Use the CLI or the local React dashboard. DPO and remote jobs are planned.

## Try Checkpoint 1

From the repo root, with uv, Node 22 and npm:

```sh
make install
make web
make dashboard
```

Open [the workspace](http://127.0.0.1:8765) and start **Smoke** for an offline synthetic replay. For real training, use **Quick → Use local Quick** (Qwen3-0.6B, Adafactor, 10 updates). Start Docker first. The same workflow from the terminal:

```sh
docker pull python:3.11-slim
uv run --no-sync gradient-gym doctor
uv run --no-sync gradient-gym run configs/experiments/mbpp-local-quick.yaml --profile quick
```

Real runs download public weights and data and require a local MPS or CUDA GPU. Generated Python runs in isolated Docker containers. Quick checks the pipeline, not model quality. The [reference recipe](configs/experiments/mbpp-sft.yaml) uses Qwen3-1.7B and AdamW and requires more memory. See [profiles and acceptance checks](docs/todos/certificate-1-checkpoint-1.plan.md).

Runs stay under `runs/` (ignored by Git). Use `gradient-gym evaluate --run ID --compare-base` to score saved weights again or `gradient-gym report --evaluation ID` to recompute the paired interval offline.

## Documentation

[Handbook](docs/handbook/README.md) · [Checkpoint 1](docs/todos/certificate-1-checkpoint-1.plan.md)

[First experiment · Hugging Face Fundamentals](docs/certificate-1.md)

[Project plan](docs/todos/overall-plan.md) · [Architecture](docs/architecture.md) · [Implementation roadmap](docs/todos/README.md)

## Resources

- [Spectrum](https://github.com/QuixiAI/spectrum) — Select which model modules to fine-tune using their signal-to-noise ratios.
- [Hugging Face Training Agents Course](https://huggingface.co/learn/training-agents-course/en/unit0/introduction) — The course behind Gradient Gym’s first planned case study.
