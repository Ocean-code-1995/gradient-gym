# Statistical evaluation in Gradient Gym

> Original design discussion. The implementation status and final note reflect the time of writing. See the [current roadmap](todos/README.md) for progress.

I would make statistical evaluation one of the defining features of Gradient Gym. It could become one of the strongest differentiators of the project, particularly if you intend to use it professionally.

Most importantly, I would design the evaluation framework around answering three separate questions.

1. **Did the trained model improve?**
2. **How confident are we that the improvement is reproducible?**
3. **Is the improvement large enough to justify the additional training and inference costs?**

Your suggestions regarding different seeds, subsampling, confidence intervals and significance testing are all relevant. I would combine them into a systematic evaluation methodology.

## 1. What other researchers and frameworks are doing

I investigated how established evaluation frameworks and research papers approach this problem.

| Source | Statistical methodology |
|---|---|
| [Hugging Face Training Agents](https://huggingface.co/learn/training-agents-course/en/unit1/evaluating-agents) | Paired bootstrap, confidence intervals, repeated generations, improvements and regressions |
| [Inspect AI](https://inspect.aisi.org.uk/metrics.html) | Standard errors, Student's t intervals, bootstrap confidence intervals, cluster-aware estimation |
| [MultiBERTs](https://arxiv.org/abs/2106.16163) | Multiple independently trained models and joint bootstrapping over models and test examples |
| [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640) | Statistical inference, paired comparisons, uncertainty estimation and experimental power |
| [Exploring Variation of Results from Different Experimental Conditions](https://aclanthology.org/2023.findings-acl.172/) | Variation across random seeds, runtime environments and dependency versions |

Interestingly, **Hugging Face is already doing something very similar to what you are proposing in Unit 1.**

Their evaluation implementation:

- Evaluates models on the same problems.
- Calculates the performance difference for each problem.
- Performs 5,000 bootstrap resamples.
- Calculates a 95% confidence interval for the improvement.
- Records how frequently the bootstrap draws favour the trained model.
- Counts improved, regressed and unchanged problems.

Their published example reports an improvement of 15.82 percentage points, with a 95% interval ranging from 12.19 to 19.58 percentage points.

[Source — Hugging Face, Evaluating agents](https://huggingface.co/learn/training-agents-course/en/unit1/evaluating-agents)

I would adopt their methodology as our starting point and extend it to include training variability, statistical testing and practical significance.

## 2. Understanding the different sources of uncertainty

This is arguably the most important conceptual distinction for Gradient Gym.

There are several independent reasons why an evaluation result might change.

| Source of uncertainty | Example | How we measure it |
|---|---|---|
| Training randomness | Different weight initialization or data ordering | Multiple training seeds |
| Dataset sampling | Different selection of test problems | Bootstrap resampling |
| Generation randomness | Different sampled model responses | Multiple inference seeds |
| Training data composition | Different training examples | Repeated training subsets |
| Environment variability | Different tool responses or environments | Controlled environment repetitions |
| Evaluation variability | An LLM judge scores differently | Repeated or independent assessments |

These sources capture different properties of the system.

You could train a model once, evaluate it on 10,000 test examples and obtain an extremely narrow confidence interval. Nevertheless, training the model again with a different seed might produce substantially different results.

That is why I would explicitly distinguish **checkpoint performance** from **training method performance**.

## 3. Multiple training seeds

Your first suggestion is absolutely worth implementing.

Suppose we want to compare:

- Base model
- SFT with LoRA
- SFT with Spectrum
- SFT followed by DPO

We could configure five independent training runs for each training method.

An illustrative result might look like this.

| Training seed | SFT LoRA | SFT Spectrum | SFT → DPO |
|---|---:|---:|---:|
| 42 | 71.2% | 72.8% | 76.1% |
| 123 | 69.8% | 71.9% | 75.4% |
| 456 | 72.1% | 73.1% | 77.2% |
| 789 | 68.9% | 72.3% | 74.8% |
| 2026 | 71.5% | 72.5% | 76.5% |
| **Mean** | **70.7%** | **72.5%** | **76.0%** |

For each method, we could calculate:

- Mean performance
- Standard deviation across training runs
- Median performance
- Minimum and maximum performance
- Confidence interval for the mean across training runs

I would implement different experiment profiles depending on the available compute budget.

| Profile | Training seeds | Intended use |
|---|---:|---|
| Smoke test | 1 | Verify implementation |
| Development | 1–2 | Explore configurations |
| Experiment | 3–5 | Preliminary comparison |
| Research | 10+ | Investigate training stability |

These are suggested starting points. The appropriate number depends on observed variability, cost and the size of the improvement you want to detect.

With only three or five seeds, I would always show the individual observations. Confidence intervals over so few training runs can be unstable.

## 4. Bootstrap confidence intervals

Your idea of repeatedly taking subsamples from the test set is closely related to **bootstrapping**.

This would be my default method for estimating evaluation uncertainty.

Imagine we have 1,000 independent test tasks.

| Model | Task success |
|---|---:|
| Base model | 65% |
| Fine-tuned model | 70% |
| Difference | +5 pp |

We want to assess how sensitive that observed improvement is to the particular tasks in our benchmark.

The procedure would be:

1. Evaluate both models on all 1,000 tasks.
2. Save the individual outcomes for every task.
3. Randomly sample 1,000 task IDs **with replacement**.
4. Calculate the performance difference using those same sampled IDs for both models.
5. Repeat 10,000 times.
6. Calculate the 2.5th and 97.5th percentiles of the resulting differences.

This produces a paired bootstrap confidence interval.

The particularly attractive engineering property is that **the bootstrap requires no additional model inference** once the individual predictions have been saved.

We could therefore perform thousands of statistical comparisons relatively cheaply.

### Why paired evaluation matters

Consider two hypothetical experiments, each evaluating 400 independent tasks and each observing an improvement of four percentage points.

In the first experiment, the trained model fixes 24 previously failed tasks and breaks eight previously successful ones.

In the second, it fixes 88 and breaks 72.

The aggregate improvement is identical, but the evidence supporting that improvement differs considerably.

![Change in task success on 400 simulated tasks. Both gains are +4 percentage points. The 95% intervals are +1.25 to +6.75 for 24 wins and 8 losses, and −2 to +10 for 88 wins and 72 losses.](assets/paired-gains.svg)

The horizontal intervals show simulated 95% paired bootstrap confidence intervals from 10,000 resamples.

The first experiment provides substantially stronger evidence of improvement. The second admits both meaningful improvement and possible regression.

This is why Gradient Gym should always retain individual evaluation results and compute the confidence interval of the **difference between models**.

Comparing the overlap of two separately calculated confidence intervals is insufficient for this purpose.

### Cluster-aware bootstrapping

For agent evaluation, I would go one step further.

Suppose our evaluation dataset contains 1,000 questions derived from 100 different CSV files.

Questions concerning the same CSV file may share characteristics and dependencies. Treating every question as independent could underestimate uncertainty.

Instead, we should consider resampling entire files together.

| Dataset type | Potential independent sampling unit |
|---|---|
| Coding benchmark | Programming problem |
| Data-analysis agent | Source dataset or independent task family |
| Customer support | Customer or conversation |
| Document processing | Source document |
| Agent trajectories | Original task or session |

This is particularly relevant to your Hugging Face final project and potential professional applications.

## 5. Statistical significance testing and p-values

I would include formal hypothesis testing, with confidence intervals and effect sizes taking priority in the default report.

The appropriate statistical test depends on the metric and experimental design.

| Metric | Recommended statistical method |
|---|---|
| Binary task success | Exact McNemar's test |
| Correct versus incorrect classification | McNemar's test |
| Continuous per-task scores | Paired permutation test |
| Mean score differences | Paired t-test where assumptions are justified |
| F1, precision and recall | Paired bootstrap or suitable randomization test |
| Latency and token consumption | Paired bootstrap, potentially on ratios |
| Multiple training seeds | Seed-level analysis or joint resampling |
| Correlated task groups | Cluster-aware resampling or suitable mixed-effects models |

### McNemar's test

For binary agent task success, this is particularly useful.

Consider the following comparison.

| | Fine-tuned success | Fine-tuned failure |
|---|---:|---:|
| Base success | 252 | 8 |
| Base failure | 24 | 116 |

The model improved on 24 tasks and regressed on eight.

McNemar's test evaluates whether the imbalance between these two types of changes is consistent with the null hypothesis of equal marginal success rates.

For this example, the exact two-sided test gives:

**p ≈ 0.007**

The result provides evidence against equal performance, assuming independent task pairs.

For the second example from the previous visualization, with 88 improvements and 72 regressions:

**p ≈ 0.236**

Despite the same four-percentage-point improvement, the evidence is much weaker.

[Reference — Statsmodels McNemar implementation](https://www.statsmodels.org/dev/generated/statsmodels.stats.contingency_tables.mcnemar.html)

I would only apply this straightforward version when there is one binary outcome per model per independent task. Repeated generations and clustered tasks require additional handling.

### How I would interpret p-values

A p-value of 0.007 describes how unusual the observed imbalance, or a more extreme one, would be under the null hypothesis.

It does not mean there is a 99.3% probability that the trained model is better.

Similarly, the proportion of bootstrap draws above zero used by Hugging Face should remain a separately labelled descriptive statistic.

## 6. Repeated inference and generation seeds

For an LLM agent, training randomness is only part of the picture.

If you evaluate a model with a temperature above zero, it can produce different answers to exactly the same task.

I would support multiple evaluation modes.

| Mode | Generations per task | Purpose |
|---|---:|---|
| Greedy | 1 | Reproducible reference behaviour |
| Sampled | 1 | Typical single-attempt behaviour |
| Repeated | 3–10 | Estimate expected success and consistency |
| Pass@k | Multiple | Estimate success with a retry budget |

For instance:

```yaml
generation:
  temperature: 0.7
  top_p: 0.95
  max_new_tokens: 2048

  repetitions: 5
  seeds: [42, 123, 456, 789, 2026]
```

We could calculate additional metrics such as:

- Expected single-attempt success
- Pass@k
- Fraction of tasks always solved
- Fraction of tasks never solved
- Fraction of tasks with inconsistent outcomes
- Performance variance across generations

I find the consistency metrics especially interesting for professional applications.

A model that solves a particular task reliably may be preferable to another model that achieves similar average accuracy through more erratic behaviour.

For statistical inference, we should preserve the grouping of repeated generations within each task. Five generations of the same question do not produce five independent test questions.

## 7. Combining training seeds and bootstrap sampling

This would be the more advanced research feature of Gradient Gym.

The [MultiBERTs paper](https://arxiv.org/abs/2106.16163) introduces a methodology called **Multi-Bootstrap**, designed to account for uncertainty arising from independently trained models and finite test data.

It is remarkably close to what you have in mind.

Imagine the following evaluation structure.

```text
Training method
│
├── Training seed 42
│   ├── Test task 001
│   │   ├── Generation 1
│   │   ├── Generation 2
│   │   └── Generation 3
│   ├── Test task 002
│   └── ...
│
├── Training seed 123
│   ├── Test task 001
│   ├── Test task 002
│   └── ...
│
└── Training seed 456
    └── ...
```

We have three sources of variability:

- Which model was obtained through training.
- Which tasks were included in the benchmark.
- Which output was generated for each task.

Because training seeds and test tasks are crossed, the same tasks should be retained across the compared training runs when resampling.

I would eventually provide three statistical evaluation modes.

| Mode | Source of uncertainty |
|---|---|
| `task_bootstrap` | Test dataset sampling |
| `seed_analysis` | Training variability on a fixed benchmark |
| `multi_bootstrap` | Training variability and task sampling |

Generation variability could additionally be incorporated through appropriately designed within-task resampling.

For the first implementation, I would start with paired task bootstrapping and separate training-seed summaries. I would implement Multi-Bootstrap once we have enough independently trained checkpoints to validate it properly.

## 8. Other statistical techniques I would add

### A. Effect sizes and practical significance

Statistical significance alone will not answer whether we should deploy a model.

Imagine these hypothetical results.

| Metric | Base | Fine-tuned |
|---|---:|---:|
| Accuracy | 85.0% | 85.4% |
| p-value | — | 0.002 |
| Inference cost | $0.01 | $0.04 |
| Average latency | 1.2 s | 3.8 s |

With enough evaluation examples, a very small improvement can become statistically significant.

Would we accept four times the inference cost for this improvement?

That depends on the business application.

I would allow users to define a **minimum practically important difference** before running the experiment.

```yaml
decision:
  minimum_improvement: 0.03
  maximum_latency_increase: 0.10
  maximum_cost_increase: 0.15
  maximum_capability_regression: 0.02
```

We could distinguish:

- Evidence of improvement above zero.
- Evidence of improvement exceeding the practical threshold.
- Inconclusive evidence.
- Evidence of regression.

For example, an improvement of five percentage points with a 95% interval of +1 to +9 points supports an improvement above zero. It still leaves uncertainty about whether the true improvement exceeds a three-point business threshold.

### B. Equivalence and non-inferiority testing

This is particularly relevant to your Spectrum experiments and the VAGO Solutions approach.

Suppose Spectrum training achieves nearly the same performance as full fine-tuning while consuming substantially less GPU memory.

Our research question could become:

> Can Spectrum achieve performance within two percentage points of full fine-tuning while reducing computational cost?

That is a **non-inferiority** question.

| Method | Accuracy | Peak GPU memory |
|---|---:|---:|
| Full fine-tuning | 78.4% | 72 GB |
| Spectrum | 78.0% | 38 GB |

We could establish a non-inferiority margin of two percentage points and evaluate whether the lower confidence bound of Spectrum's performance difference exceeds −2 points.

A conventional non-significant difference would be insufficient to demonstrate equivalence.

I would find this particularly compelling for your portfolio because it connects statistical methodology with a concrete ML engineering decision.

### C. Multiple hypothesis correction

Imagine comparing:

- Five training methods.
- Three datasets.
- Ten metrics.

That gives us up to 150 comparisons, depending on the design.

With many tests, some apparently significant results will occur by chance.

I would support:

- **Holm correction** for a predefined family of confirmatory comparisons.
- **Benjamini–Hochberg correction** for exploratory analyses where false discovery rate control is appropriate.

[Reference — Statistical multiple-testing corrections](https://www.statsmodels.org/stable/generated/statsmodels.stats.multitest.multipletests.html)

We should also define one primary evaluation metric before running an experiment. Secondary metrics provide additional evidence and diagnostic information.

### D. Statistical power analysis

This is something I would particularly like to see in Gradient Gym.

Before spending money on training and evaluation, we could estimate how many independent test tasks are needed to distinguish a meaningful improvement.

For example:

```yaml
power_analysis:
  enabled: true
  alpha: 0.05
  target_power: 0.80
  minimum_detectable_effect: 0.03
```

For paired binary comparisons, we would additionally estimate the expected disagreement rate between models from pilot data.

The framework could then estimate:

- Required evaluation sample size.
- Minimum detectable effect for an existing dataset.
- Approximate evaluation cost.
- Whether additional independent tasks or repeated generations would be more valuable.

I would use simulation-based power analysis for more complex agent experiments involving clustered tasks and repeated generations.

This is also discussed in [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640), which I would definitely add to the project's reading list.

## 9. How I would visually present the results

I would create a standardized evaluation report for every experiment.

The following visualizations would be particularly valuable.

| Visualization | Question it answers |
|---|---|
| Forest plot with confidence intervals | Which training method improves performance and by how much? |
| Bootstrap distribution | How uncertain is the estimated improvement? |
| Seed-level dot plot | How sensitive is training to randomness? |
| Paired outcome matrix | Which tasks improved or regressed? |
| Performance heatmap | Which capabilities benefited from training? |
| Cost-performance frontier | Which models offer the best efficiency? |
| Learning curves with uncertainty bands | How consistently does training converge? |
| Sample-size versus uncertainty curve | Is the evaluation dataset sufficiently large? |
| Per-task consistency distribution | How reliable are repeated generations? |

### Example terminal report

I would integrate the statistics directly into the terminal experience.

The following is an illustrative report using the first simulated comparison.

```text
╭────────────────── GRADIENT GYM ───────────────────╮
│ Statistical Evaluation                           │
│                                                  │
│ Baseline     Qwen3.5-2B                          │
│ Candidate    Qwen3.5-2B-SFT-DPO                  │
│ Test tasks   400                                 │
│ Confidence   95%                                 │
╰───────────────────────────────────────────────────╯

  PRIMARY METRIC
  ─────────────────────────────────────────────────
  Task success

  Baseline             65.00%
  Candidate            69.00%

  Absolute gain        +4.00 pp
  Relative gain        +6.15%

  95% bootstrap CI     [+1.25, +6.75] pp
  McNemar p-value      0.0070

  PAIRED OUTCOMES
  ─────────────────────────────────────────────────
  Improved             24
  Regressed             8
  Unchanged           368

  DECISION
  ─────────────────────────────────────────────────
  Statistical improvement       PASS
  Minimum gain of 3 pp          INCONCLUSIVE

  Uncertainty scope             Test tasks only
  Training seeds                1
  Bootstrap samples             10,000
```

The last lines are important. Anyone reading the report should understand exactly which sources of uncertainty are represented.

For deeper analysis, I would generate an interactive HTML report with downloadable tables and publication-quality plots.

## 10. How I would extend the Gradient Gym architecture

I checked our existing [architecture document](architecture.md). We already anticipated paired evaluation and uncertainty estimation, so this extension fits naturally into the design.

I would expand the evaluation package as follows.

```text
src/gradient_gym/
├── evaluation/
│   ├── evaluators/
│   │   ├── agent.py
│   │   ├── classification.py
│   │   └── generation.py
│   │
│   ├── metrics/
│   │   ├── accuracy.py
│   │   ├── tool_calling.py
│   │   ├── consistency.py
│   │   └── efficiency.py
│   │
│   ├── statistics/
│   │   ├── bootstrap.py
│   │   ├── multi_bootstrap.py
│   │   ├── confidence.py
│   │   ├── significance.py
│   │   ├── effect_sizes.py
│   │   ├── non_inferiority.py
│   │   ├── corrections.py
│   │   └── power.py
│   │
│   ├── comparison/
│   │   ├── paired.py
│   │   ├── regression.py
│   │   └── seed_analysis.py
│   │
│   └── decisions/
│       ├── thresholds.py
│       └── policies.py
│
└── reporting/
    ├── terminal/
    ├── plots/
    ├── html/
    └── markdown/
```

I would use established scientific Python libraries for the statistical calculations.

| Library | Purpose |
|---|---|
| NumPy | Vectorized resampling and numerical calculations |
| SciPy | Bootstrap, permutation tests and distributions |
| Statsmodels | McNemar, statistical tests and multiple comparisons |
| Polars or Pandas | Evaluation record processing |
| Matplotlib | Static research figures |
| Plotly | Interactive evaluation reports |
| Rich | Terminal summaries |

The framework's responsibility would be choosing the appropriate statistical procedures, applying them consistently and documenting their assumptions.

## 11. YAML configuration

This is how I imagine the complete evaluation configuration.

```yaml
evaluation:
  name: agent-performance-study

  dataset:
    split: test
    group_by: task_id

  checkpoints:
    - base
    - sft
    - sft_dpo

  generation:
    temperature: 0.7
    repetitions: 3
    seeds: [42, 123, 456]

  metrics:
    primary: task_success

    secondary:
      - tool_accuracy
      - invalid_tool_calls
      - token_usage
      - latency
      - inference_cost

  statistics:
    confidence_level: 0.95

    bootstrap:
      enabled: true
      method: paired
      resamples: 10000
      sampling_unit: task_id
      seed: 42

    training_variability:
      enabled: true
      seeds: [42, 123, 456, 789, 2026]
      report_individual_runs: true

    significance:
      enabled: true
      test: auto
      alpha: 0.05
      correction: holm

    effect_sizes:
      absolute_difference: true
      relative_difference: true

    power_analysis:
      enabled: true
      target_power: 0.80
      minimum_detectable_effect: 0.03

  comparison:
    baseline: base
    paired: true
    include_regressions: true
    include_improvements: true

  decision:
    minimum_improvement: 0.03
    maximum_cost_increase: 0.20
    maximum_regression: 0.02

  reporting:
    terminal: true
    markdown: true
    html: true

    plots:
      - forest_plot
      - bootstrap_distribution
      - seed_variability
      - outcome_matrix
      - cost_performance
      - capability_heatmap
```

The Pydantic configuration should enforce statistical compatibility. For instance, `test: auto` should only select an implemented test when the observed data meets its requirements. Otherwise, it should explain why a formal test was skipped.

## 12. One architectural decision I consider essential

**Store every individual evaluation result, including unsuccessful attempts.**

For example:

```json
{
  "experiment_id": "sft-dpo-001",
  "checkpoint": "sft_dpo",
  "training_seed": 42,
  "generation_seed": 123,
  "task_id": "analysis_0042",
  "group_id": "dataset_007",
  "attempt": 1,
  "success": true,
  "tool_calls": 3,
  "invalid_tool_calls": 0,
  "input_tokens": 1240,
  "output_tokens": 342,
  "latency_ms": 1840,
  "cost_usd": 0.0021
}
```

Save these records in Parquet alongside the evaluation manifest, including the dataset version, evaluator version, generation configuration and model revision.

This would allow you to return six months later and perform entirely new statistical analyses without rerunning the expensive model evaluation, provided the required observations were recorded.

You could expose commands such as:

```bash
gradient-gym evaluate --run sft-dpo-001

gradient-gym compare --runs base sft sft-dpo

gradient-gym statistics --experiment spectrum-study

gradient-gym report --experiment spectrum-study --format html
```

## 13. What I would implement first

I would prioritize the following features.

| Feature | Priority | Complexity |
|---|---|---|
| Individual evaluation records | Essential | Low |
| Paired bootstrap confidence intervals | Essential | Low |
| Group-aware bootstrap | Essential | Medium |
| Absolute and relative effect sizes | Essential | Low |
| Improved/regressed task analysis | Essential | Low |
| McNemar's test | High | Low |
| Training seed variability | High | Medium |
| Repeated generation evaluation | High | Medium |
| Forest plots | High | Low |
| Practical significance thresholds | High | Low |
| Multiple-testing correction | High | Low |
| Non-inferiority testing | High | Medium |
| Statistical power analysis | Medium | Medium |
| Multi-Bootstrap | Research extension | Higher |
| Bayesian hierarchical modelling | Future extension | Higher |

One additional discipline I would enforce throughout the project is keeping the final test set untouched during configuration selection. Hyperparameter tuning, checkpoint selection and exploratory comparisons should happen on validation data. Repeatedly choosing the best model based on the test set will eventually compromise the meaning of the reported confidence intervals.

---

## My overall assessment

I think this could elevate Gradient Gym considerably as a portfolio project.

Especially when combined with the VAGO-inspired experiments, you could investigate questions such as:

- Does Spectrum significantly outperform randomly selecting the same number of parameters?
- Is Spectrum statistically non-inferior to full fine-tuning?
- Does DPO produce a reproducible improvement over SFT across training seeds?
- Does DPO improve task success while introducing regressions in unrelated capabilities?
- How much GPU memory and training cost can we save while maintaining acceptable performance?
- How many evaluation examples are necessary to detect a three-percentage-point improvement?

Those are substantial research and engineering questions.

I would position Gradient Gym around three core pillars:

**Reproducible training. Automated dataset engineering. Statistically rigorous evaluation.**

The third pillar could become the project's most distinctive contribution. It would demonstrate that you understand how to train a model, design controlled experiments, quantify uncertainty and make evidence-based decisions about whether a resulting model is actually worth deploying.

I have kept this as an analysis and design proposal. No repository files have been modified yet.
