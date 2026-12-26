# Gradient Gym — Overall project plan

Gradient Gym will be a reusable piece of ML infrastructure for professional use and a portfolio project combining three areas of work.

- Reusable engineering infrastructure for post-training.
- Experimental research into which training strategies actually improve models.
- A concrete application through the Hugging Face final project.

The VAGO Solutions training procedure provides the starting point for the selective fine-tuning experiments.

## 1. How I would position Gradient Gym

I would describe the project as follows.

> **Gradient Gym — A configuration-driven framework for reproducible LLM post-training, dataset engineering, selective fine-tuning, and evaluation.**

The goal would be to start an experiment by providing a dataset and a configuration file.

```bash
gradient-gym run configs/qwen-sft-dpo.yaml
```

Everything else would happen automatically, within the capabilities supported by the framework.

```mermaid
flowchart TD
    A["YAML experiment configuration"] --> B["Configuration validation"]
    B --> C["Data ingestion"]
    C --> D["Validation and preprocessing"]
    D --> E["Dataset splitting"]
    E --> F["Base model evaluation"]
    F --> G["Parameter selection"]
    G --> H["Supervised fine-tuning"]
    H --> I["Intermediate evaluation"]
    I --> J["Direct preference optimization"]
    J --> K["Final evaluation"]
    K --> L["Experiment comparison"]
    L --> M["Report and model artifacts"]

    N["Experiment tracking"] -.-> H
    N -.-> J
    N -.-> K
```

You could also execute individual stages independently, resume interrupted experiments, reuse prepared datasets, and compare previous training runs.

That is a realistic engineering objective.

## 2. How well does it fit the Hugging Face course?

I checked the [official Training Agents course](https://huggingface.co/learn/training-agents-course/unit0/introduction), including its expanded curriculum.

| Unit | Course content | Gradient Gym application |
|---|---|---|
| 0 | Setup and onboarding | Environment management |
| 1 | Agent foundations and evaluation | Baseline evaluator |
| 2 | SFT on agent traces | SFT training module |
| 3 | Distillation | Distillation module |
| 4 | GRPO | Optional future extension |
| 5 | RL environments | Environment and evaluation interfaces |
| 6 | Agent harnesses and scaling | Execution infrastructure |
| 7 | Final project | End-to-end framework application |

The course introduction specifies that the final project involves training `Qwen/Qwen3.5-2B` on data-analysis tasks and demonstrating an improvement against the base model on hidden evaluation tasks.

**One qualification:** Hugging Face currently lists Units 5–7 as forthcoming. The introduction describes the intended final project, but the complete submission rules are not yet available. DPO is also outside the explicitly advertised core methods, so I would keep a course-compliant SFT experiment available independently of your DPO extension.

[Source — Hugging Face course curriculum and certification](https://huggingface.co/learn/training-agents-course/unit0/introduction)

The final project would make an excellent first real application of Gradient Gym.

## 3. The VAGO Solutions research you remembered

I found it. The technique is called **Spectrum Fine-Tuning**.

VAGO Solutions applied it to their SauerkrautLM models, including a training procedure remarkably similar to what you're proposing.

Their published [SauerkrautLM-v2-14b-DPO model card](https://huggingface.co/VAGOsolutions/SauerkrautLM-v2-14b-DPO) describes the following training schedule.

| Training phase | Method | Targeted layers | Training tokens |
|---|---|---:|---:|
| Phase 1 | SFT | 25% | 600M |
| Phase 2 | SFT | 20% | 600M |
| Phase 3 | DPO | 15% | 80M |

Their DPO stage focused on English performance, preserving German capabilities, and improving the handling of irrelevant function calls.

The underlying research is available here:

- [Spectrum — Targeted Training on Signal to Noise Ratio](https://arxiv.org/abs/2406.06623)
- [Spectrum implementation](https://github.com/cognitivecomputations/spectrum)
- [VAGO Solutions — SauerkrautLM-v2-14b-SFT](https://huggingface.co/VAGOsolutions/SauerkrautLM-v2-14b-SFT)
- [VAGO Solutions — SauerkrautLM-v2-14b-DPO](https://huggingface.co/VAGOsolutions/SauerkrautLM-v2-14b-DPO)

### How Spectrum works

Spectrum analyzes the pretrained weight matrices and uses a signal-to-noise ratio to rank modules. Selected modules remain trainable, while the others are frozen.

One important conceptual distinction is that Spectrum provides a heuristic for selecting modules to update. It does not establish precisely where particular knowledge is stored or where new knowledge should be compressed.

This distinction actually creates an interesting research opportunity for your project.

You could implement parameter selection as an independent component supporting:

| Strategy | Behaviour |
|---|---|
| Full fine-tuning | Update all parameters |
| LoRA | Train low-rank adapters |
| QLoRA | Train adapters over a quantized base |
| Spectrum | Select modules according to their estimated SNR |
| Last-N layers | Train a specified number of final layers |
| Random selection | Experimental control for targeted training |

I would treat adapter strategy and module selection as separate configuration dimensions where compatible.

This would allow you to investigate whether Spectrum provides a meaningful advantage over simpler selection strategies at comparable parameter budgets.

That is a much more interesting portfolio research question than simply demonstrating that you can launch an SFT trainer.

## 4. How I would architect the repository

I would make Gradient Gym an installable Python package with a terminal interface.

```text
gradient-gym/
├── src/
│   └── gradient_gym/
│       ├── cli/
│       ├── config/
│       ├── schemas/
│       ├── data/
│       │   ├── loaders/
│       │   ├── preprocessing/
│       │   ├── validation/
│       │   ├── splitting/
│       │   └── preferences/
│       ├── models/
│       ├── selection/
│       │   ├── spectrum.py
│       │   ├── random.py
│       │   └── last_n.py
│       ├── training/
│       │   ├── sft.py
│       │   ├── dpo.py
│       │   └── distillation.py
│       ├── evaluation/
│       │   ├── evaluators/
│       │   ├── metrics/
│       │   └── comparison/
│       ├── tracking/
│       ├── reporting/
│       └── pipeline/
│
├── configs/
│   ├── models/
│   ├── datasets/
│   ├── training/
│   ├── evaluation/
│   └── experiments/
│
├── experiments/
├── examples/
├── tests/
├── docs/
├── Makefile
├── pyproject.toml
├── uv.lock
└── README.md
```

The most important architectural decision would be keeping the following concepts independent.

- **Data** determines what the model learns from.
- **Training method** determines the optimization objective.
- **Parameter selection** determines which modules can change.
- **Evaluation** determines whether the resulting model improved.
- **Execution** determines where and how the experiment runs.

You should be able to change any one of these without rewriting the rest of the workflow.

## 5. Configuration-driven experiments

This is where I think your YAML idea becomes particularly powerful.

An illustrative experiment could look like this:

```yaml
experiment:
  name: qwen-agent-sft-dpo
  seed: 42

model:
  name: Qwen/Qwen3.5-2B
  dtype: bfloat16

data:
  source: local
  path: data/agent_traces.jsonl

  validation:
    schema: agent_trace
    strict: true
    deduplicate: true

  split:
    strategy: grouped
    group_by: task_id
    train: 0.8
    validation: 0.1
    test: 0.1

pipeline:
  - name: supervised
    method: sft

    dataset: successful_traces

    selection:
      strategy: spectrum
      fraction: 0.25

    training:
      learning_rate: 0.00002
      epochs: 2
      batch_size: 4
      gradient_accumulation: 8

  - name: preference
    method: dpo

    initialize_from: supervised
    reference_model: supervised
    dataset: preference_pairs

    selection:
      strategy: spectrum
      fraction: 0.15

    training:
      learning_rate: 0.000005
      beta: 0.1
      epochs: 1

evaluation:
  checkpoints:
    - base
    - supervised
    - preference

  evaluator: agent_tasks

  metrics:
    - task_success
    - tool_accuracy
    - invalid_tool_calls
    - latency
    - token_usage

tracking:
  backend: trackio

reporting:
  terminal: true
  markdown: true
  json: true
```

This is a proposed configuration contract. The numeric values are illustrative and would require experimental validation.

You could then create additional configurations for other studies.

```text
configs/experiments/
├── baseline.yaml
├── sft-lora.yaml
├── sft-spectrum.yaml
├── sft-full.yaml
├── sft-dpo.yaml
├── sft-dpo-spectrum.yaml
└── distillation.yaml
```

That would make controlled experimentation considerably easier.

## 6. The automated data pipeline

Personally, I think this is where you could create the most immediate value for professional use.

Training a model is relatively straightforward once the data is correctly prepared. Getting reliable training and evaluation datasets from production traces is often substantially more complicated.

I would support the following pipeline.

```text
Raw data
    ↓
Schema validation
    ↓
Normalization
    ↓
Quality filtering
    ↓
Deduplication
    ↓
Group-aware splitting
    ↓
Training example construction
    ↓
Tokenization and masking checks
    ↓
Versioned prepared dataset
```

### Pydantic schemas

Your Pydantic idea makes a lot of sense here.

```python
class PreferenceExample(BaseModel):
    prompt: list[Message]
    chosen: list[Message]
    rejected: list[Message]
```

Alongside this, you could define:

```text
Message
ToolCall
ToolResponse
AgentTrace
SFTExample
PreferenceExample
EvaluationExample
DatasetConfig
TrainingConfig
ExperimentConfig
```

The framework would validate the data before allocating expensive GPU resources.

### Dataset splitting

I checked your existing [Hugging Face SFT training script](../../../hf-agent-post-training-lab-series/upstream/training-agents/tutorials/01-sft-on-traces/train_sft.py) (line 605 in the sibling course checkout).

It currently shuffles individual examples before splitting them. Because a single agent trajectory can produce multiple training examples, related turns could end up in both training and evaluation.

Gradient Gym could improve on that immediately.

| Splitting strategy | Appropriate use |
|---|---|
| Random | Independent examples |
| Stratified | Preserving category distributions |
| Grouped | Agent trajectories, documents, customers |
| Temporal | Production data collected over time |
| Predefined | Official benchmarks and existing splits |

For agent training, I would make grouped splitting the default when reliable group identifiers exist.

Split the original tasks before generating derived SFT examples and preference pairs. Persist the assignments so every model is evaluated against the same unseen tasks.

### Automatically constructing DPO datasets

This could become another particularly valuable feature.

Imagine you collect several trajectories for the same task.

| Trajectory | Outcome | Tool calls | Preference |
|---|---|---:|---|
| A | Correct | 3 | Chosen |
| B | Incorrect | 5 | Rejected |
| C | Correct | 12 | Lower priority |

You could construct preference pairs automatically using configurable rules.

```yaml
preferences:
  strategy: outcome_based

  require_same_prompt: true
  require_same_environment: true

  ranking:
    - task_success
    - policy_compliance
    - tool_efficiency

  exclude_ties: true
```

The difficult part is determining whether a preference is trustworthy. Two apparently successful trajectories may differ in ways your automatic evaluator misses.

For tool-using agents, you also need to preserve the shared conversation context and ensure that externally generated tool responses are handled correctly during training.

TRL already provides [DPO support for tool-calling datasets](https://huggingface.co/docs/trl/dpo_trainer). Gradient Gym could provide the preparation, quality checks, and evaluation around it.

## 7. Abstract classes and interchangeable modules

I agree with your architectural direction here.

I would introduce a small number of interfaces where you genuinely expect interchangeable implementations.

```python
class TrainingMethod(ABC):

    @abstractmethod
    def train(self, context: RunContext) -> TrainingResult:
        ...
```

```python
class Evaluator(ABC):

    @abstractmethod
    def evaluate(
        self,
        model: ModelArtifact,
        dataset: EvaluationDataset,
    ) -> EvaluationResult:
        ...
```

```python
class ParameterSelector(ABC):

    @abstractmethod
    def select(self, model: nn.Module) -> SelectionResult:
        ...
```

The YAML configuration would resolve implementations through a registry. These examples show the intended mappings; the live training registry uses lazy factories and currently supports only `sft`.

```python
TRAINING_METHODS = {
    "sft": SupervisedFineTuning,
    "dpo": DirectPreferenceOptimization,  # planned
}

SELECTORS = {
    "spectrum": SpectrumSelector,
    "random": RandomSelector,
}

EVALUATORS = {
    "agent_tasks": AgentEvaluator,
    "classification": ClassificationEvaluator,
}
```

The benefit is that you could implement a company-specific evaluator while reusing the existing training pipeline.

I would use Pydantic for configuration and data contracts, abstract classes or Python protocols for interchangeable behaviour, and ordinary functions for straightforward transformations.

Avoid creating a framework so abstract that adding a new training method becomes a project in itself.

## 8. Terminal experience and experiment tracking

I would invest real effort into this because it serves both practical usage and portfolio presentation.

The terminal could display something like the following illustrative run.

```text
╭────────────────── GRADIENT GYM ───────────────────╮
│ Experiment   qwen-agent-sft-dpo                  │
│ Model        Qwen3.5-2B                          │
│ Device       NVIDIA A100                         │
│ Stage        2 / 3 · Supervised Fine-Tuning      │
╰───────────────────────────────────────────────────╯

  ✓ Configuration validated
  ✓ Dataset prepared
  ✓ Leakage checks passed
  ✓ Baseline evaluation completed
  ✓ Parameter selection completed

  TRAINING
  ━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━━━━  68%

  Epoch              1.36 / 2
  Steps              680 / 1000
  Training loss      0.842
  Validation loss    0.917
  Learning rate      1.2e-5
  GPU memory         31.4 / 80 GB
  Throughput         2,184 tokens/s
  ETA                00:14:32
```

For the implementation, I would start with the following stack.

| Component | Recommendation |
|---|---|
| CLI | Typer |
| Terminal visualization | Rich |
| Configuration | YAML + Pydantic |
| Training | PyTorch + Transformers + TRL |
| Parameter-efficient training | PEFT |
| Dataset processing | Hugging Face Datasets + PyArrow |
| Tracking | Trackio initially |
| Evaluation | Inspect AI and custom evaluators |
| Dependency management | uv |
| Testing | pytest |
| Developer shortcuts | Makefile |

I would make the CLI the primary entry point and the Makefile a convenient wrapper.

```bash
make validate CONFIG=configs/experiments/sft-dpo.yaml

make prepare CONFIG=configs/experiments/sft-dpo.yaml

make train CONFIG=configs/experiments/sft-dpo.yaml

make evaluate RUN=experiment-001

make compare RUNS="experiment-001 experiment-002"
```

And for complete automation:

```bash
gradient-gym run configs/experiments/sft-dpo.yaml
```

## 9. Evaluation should be a first-class feature

I would give evaluation the same architectural importance as training.

Every experiment should produce a standard set of artifacts.

```text
runs/
└── qwen-sft-dpo-001/
    ├── resolved-config.yaml
    ├── manifest.json
    ├── dataset-report.json
    ├── split-manifest.json
    ├── parameter-selection.json
    ├── training-metrics.jsonl
    ├── evaluation/
    │   ├── base.json
    │   ├── sft.json
    │   └── dpo.json
    ├── comparison.md
    └── report.html
```

The framework should distinguish three categories of metrics.

| Category | Examples |
|---|---|
| Training diagnostics | Loss, gradient norm, learning rate, DPO reward margin |
| Model behaviour | Task success, tool correctness, policy compliance |
| Computational efficiency | GPU hours, peak memory, throughput, cost |

An automatically generated comparison could look like this, using hypothetical values.

| Metric | Base | SFT | SFT + DPO |
|---|---:|---:|---:|
| Task success ↑ | 54% | 68% | 74% |
| Correct tool selection ↑ | 71% | 84% | 89% |
| Invalid tool calls ↓ | 14% | 7% | 4% |
| Average tool calls ↓ | 6.2 | 5.1 | 4.7 |
| General capability retention ↑ | 100% | 97% | 96% |

I would also include paired confidence intervals, individual failure examples, and regression analysis.

A model that improves task success by six percentage points while significantly damaging another capability deserves investigation.

## 10. What would make this an excellent portfolio project?

I would build the portfolio around a concrete research question.

> **Can selective parameter training combined with supervised fine-tuning and preference optimization improve small-model agent performance while reducing computational cost and preserving general capabilities?**

You could investigate that question through controlled experiments.

| Experiment | Training strategy | Research purpose |
|---|---|---|
| E0 | Base model | Establish baseline |
| E1 | SFT + LoRA | Establish practical baseline |
| E2 | SFT + Spectrum | Evaluate selective training |
| E3 | SFT + random selection | Control for parameter selection |
| E4 | SFT + Spectrum → DPO | Measure preference optimization benefit |
| E5 | SFT + LoRA → DPO | Compare complete approaches |
| E6 | Full SFT, if affordable | Higher-cost reference |

Keep the training data, evaluation tasks, decoding settings, and relevant budgets comparable. For the clearest Spectrum comparison, match the number and types of trainable parameters against the random-selection control.

For DPO, initialize from the SFT checkpoint and use a frozen copy of that checkpoint as the reference model for the standard experiment.

I would also include an additional SFT run with a comparable compute budget to investigate whether improvements come from DPO specifically or simply additional training.

This demonstrates experimental judgement, ML engineering, statistics, and practical post-training knowledge.

## 11. How this relates to your existing TracePilot idea

I also reviewed your existing [portfolio-project.md](../../../hf-agent-post-training-lab-series/portfolio-project.md), which now describes **TracePilot**, your proposed agent post-training console.

I think these ideas complement each other extremely well.

```mermaid
flowchart TD
    A["Hugging Face Learning Repository"] --> B["Gradient Gym"]
    C["Work-specific datasets and evaluators"] --> B
    D["TracePilot · Optional future UI"] --> B

    B --> E["Dataset preparation"]
    B --> F["Training orchestration"]
    B --> G["Evaluation and reporting"]

    E --> H["Experiment artifacts"]
    F --> H
    G --> H
```

Gradient Gym could become the execution engine underneath TracePilot.

TracePilot could eventually provide the dashboard, interactive dataset curation, experiment configuration, and assistant interface.

I would build Gradient Gym first. It offers substantial standalone value and allows you to finish a meaningful project before investing in a frontend.

For professional use, I'd keep company-specific datasets, credentials, business rules, and private evaluators in separate private packages that depend on Gradient Gym.

## 12. My critical assessment

There is one significant risk with this project. You could easily spend six months building training infrastructure before completing a meaningful training experiment.

Existing tools such as TRL already support substantial portions of the training workflow. Your strongest differentiators would be:

- Automated, validated training data preparation.
- Leakage-resistant dataset splitting.
- Multi-stage training with explicit checkpoint lineage.
- Configurable parameter selection.
- Consistent evaluation across training stages.
- Reproducible experiment comparisons.
- A well-designed terminal experience.

I would build it incrementally.

| Phase | Deliverable |
|---|---|
| 1 | Configuration, schemas, dataset preparation and splitting |
| 2 | End-to-end SFT, baseline evaluation and reporting |
| 3 | DPO, preference construction and checkpoint chaining |
| 4 | Spectrum and controlled parameter-selection experiments |
| 5 | Hugging Face final project integration |
| 6 | Additional evaluators, reporting and professional integrations |
| Later | Distillation, RL, TracePilot integration |

**Gradient Gym will live in its own GitHub repository as the primary engineering portfolio project.** The Hugging Face final project will serve as its first substantial case study, followed by the VAGO-inspired SFT → DPO approach as an original research extension.

The project will produce three deliverables from the same body of work: a reusable Python package, a trained and evaluated model, and a technical research report documenting the findings.
