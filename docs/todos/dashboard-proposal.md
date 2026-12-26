# Gradient Gym Dashboard

**Historical proposal.** The [consolidated six-view UI sub-plan](dashboard-ui.plan.md) supersedes the original navigation, folder sketch and eight-phase sequence below. Use its [ten milestones](dashboard-ui.plan.md#delivery-and-acceptance) for implementation. Examples are illustrative.

Absolutely. I would build a **Gradient Gym Dashboard** using React and TypeScript as a dedicated frontend for your training infrastructure.

You could start training from the terminal and simultaneously monitor everything through your browser.

```bash
gradient-gym run configs/experiments/sft-dpo.yaml
```

```bash
gradient-gym dashboard
```

The dashboard would be available locally at `localhost:3000`.

## 1. Dashboard pages

I would initially build five pages.

| Page | Purpose |
|---|---|
| **Overview** | All training runs, active experiments and recent results |
| **Live Training** | Real-time training and validation metrics |
| **Experiments** | Compare configurations and training methods |
| **Evaluation** | Confidence intervals, statistical tests and regressions |
| **Model Analysis** | Layer selection, trainable parameters and Spectrum analysis |

## 2. Live training dashboard

This would be the most important view during training.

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
│  Loss                                                    │
│  ┌────────────────────────────────────────────────────┐  │
│  │ ╲                                                  │  │
│  │  ╲  ╲                                              │  │
│  │   ╲   ╲___________          ··· Validation         │  │
│  │    ╲______________          ─── Training           │  │
│  └────────────────────────────────────────────────────┘  │
│                                                          │
│  Learning rate              Gradient norm                │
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

All graphs would update automatically as new metrics arrive.

### Metrics I would support

| Category | Metrics |
|---|---|
| Training | Training loss, validation loss, epoch, step |
| Optimization | Learning rate, gradient norm, weight norm |
| Hardware | GPU utilization, VRAM, temperature |
| Efficiency | Tokens per second, samples per second, estimated cost |
| DPO | Reward margin, reward accuracy, chosen/rejected rewards |
| Evaluation | Task success, accuracy, confidence intervals |

Training and validation loss would share the same chart. Validation observations would appear whenever an evaluation step completes, since validation typically runs less frequently than training logging.

## 3. How it would work technically

```mermaid
flowchart TD
    A["Gradient Gym CLI"] --> B["Python Training Pipeline"]
    B --> C["TRL / Transformers Trainer"]
    C --> D["Metrics Callback"]
    D --> E["Experiment Storage"]
    E --> F["FastAPI Backend"]
    F -->|"Live updates via SSE"| G["React + TypeScript Dashboard"]
    G --> H["Live Training"]
    G --> I["Run History"]
    G --> J["Statistical Evaluation"]
    G --> K["Experiment Comparison"]
```

Every time the trainer logs a metric, a callback captures it.

For example:

```json
{
  "run_id": "sft-spectrum-001",
  "step": 450,
  "epoch": 1.4,
  "timestamp": "2026-12-01T14:32:10Z",
  "train_loss": 0.846,
  "learning_rate": 0.000015,
  "gradient_norm": 0.41,
  "gpu_memory_gb": 34.2
}
```

The backend streams these events to the frontend, which appends them to the existing charts.

You could close the dashboard, reopen it later and recover the complete training history from storage. Training would continue independently of the frontend.

## 4. Recommended technology stack

| Component | Technology |
|---|---|
| Frontend | React + TypeScript |
| Build tooling | Vite |
| Styling | Tailwind CSS |
| UI components | shadcn/ui |
| Charts | Apache ECharts |
| Data fetching | TanStack Query |
| Live updates | Server-Sent Events (SSE) |
| Backend | FastAPI |
| Validation | Pydantic |
| Local storage | SQLite |
| Evaluation records | Parquet |
| Future shared infrastructure | PostgreSQL |

I would choose **Server-Sent Events over WebSockets** initially because our primary requirement is streaming metrics from the backend to the browser. SSE is well suited to that direction of communication.

For the charts, I particularly like Apache ECharts for this project because of zooming, tooltips, multiple series and large datasets.

## 5. Repository structure

I would keep the dashboard inside Gradient Gym as a monorepo.

```text
gradient-gym/
├── src/
│   └── gradient_gym/
│       ├── training/
│       ├── evaluation/
│       ├── tracking/
│       │   ├── callbacks.py
│       │   ├── events.py
│       │   └── storage.py
│       └── api/
│           ├── main.py
│           ├── routes/
│           └── streaming/
│
├── dashboard/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── charts/
│   │   ├── hooks/
│   │   ├── types/
│   │   └── api/
│   ├── package.json
│   └── vite.config.ts
│
├── configs/
├── experiments/
├── tests/
└── docs/
```

The Python training package should remain independently usable without installing Node.js or running a dashboard.

## 6. Experiment comparison

This is where things become particularly interesting for your statistical evaluation plans.

You could select multiple training runs and compare them side by side.

For example:

| Metric | SFT LoRA | SFT Spectrum | SFT + DPO |
|---|---:|---:|---:|
| Task success | 71.2% | 73.4% | **76.8%** |
| 95% CI | ±2.1 pp | ±1.9 pp | ±1.7 pp |
| Training cost | $14.80 | $9.20 | $17.40 |
| GPU memory | 28 GB | 34 GB | 31 GB |
| Training time | 42 min | 39 min | 58 min |

*Illustrative values.*

I would also support interactive:

- Training loss overlays across experiments.
- Forest plots with confidence intervals.
- Bootstrap distributions.
- Cost-performance scatterplots.
- Hyperparameter comparisons.
- Improved versus regressed task inspection.

## 7. Spectrum visualization

This could become one of the most distinctive pages of Gradient Gym.

Imagine visualizing the actual transformer architecture with every module coloured according to its SNR score and whether it was selected for training.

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

Clicking a module could reveal:

- Signal-to-noise ratio.
- Number of parameters.
- Trainable parameter percentage.
- Gradient statistics.
- Weight changes after training.

That would connect your VAGO-inspired research directly to the dashboard.

## 8. Why build this when Weights & Biases and Trackio exist?

This is the main question I would critically evaluate.

For basic live training monitoring, existing experiment tracking solutions are perfectly adequate.

The additional value of your own dashboard would come from integrating:

- Your dataset validation and splitting methodology.
- Your statistical evaluation framework.
- Your Spectrum parameter selection analysis.
- Your multi-stage SFT → DPO pipelines.
- Your specific experiment comparison workflows.
- Local and private deployment for professional use.

I would still support Trackio or Weights & Biases as optional tracking backends.

## 9. My recommended implementation order

| Phase | Feature |
|---|---|
| 1 | Define standardized training metric events |
| 2 | Persist training history locally |
| 3 | Implement FastAPI and live streaming |
| 4 | Build React dashboard with live loss curves |
| 5 | Add historical runs and comparisons |
| 6 | Integrate statistical evaluation |
| 7 | Add Spectrum layer visualization |
| 8 | Add remote training monitoring |

I would design the event and storage architecture early, even if we postpone building the frontend.

**My recommendation is to make the dashboard a planned component of Gradient Gym from day one.** It would turn the project into a complete ML experimentation platform and give you a visually compelling way to demonstrate your post-training research in interviews, portfolio demonstrations and professional settings.
