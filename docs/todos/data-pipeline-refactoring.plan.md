# Data pipeline refactoring — Reusable preparation

**Planned · design agreed, implementation deferred.** After PR 09 of the [engineering quality series](engineering-quality/README.md), before the [Evaluator refactor](evaluator-refactoring.plan.md). Recheck the merged code and confirm implementation scope before coding.

## Problem and decision

**Today:** [prepare()](../../src/gradient_gym/pipeline/preparation.py) coordinates validation, splitting, SFT encoding, MBPP question lookup and run-specific writes. [source()](../../src/gradient_gym/data/loaders/mbpp.py) mutates the caller’s recipe when resolving revisions. Reusing the transformations outside an experiment requires knowing the run layout.

**Target:** a lightweight `DataPipeline` coordinates the steps without requiring a run directory. A `Preprocessor` transforms selected examples for a training method. Start with `SFTPreprocessor`; keep validation, allocation, hashing and encoding as independently testable functions. The existing experiment adapter handles run storage for both local and Hugging Face workers.

```text
recipe + effective profile
  → load source and resolve revisions into a copy
  → validate examples and allocate whole task groups
  → check leakage and reviewed source identity
  → SFTPreprocessor → raw conversations + masked token sequences
  → join original MBPP validation tasks by ID, without teacher answers
  → PreparedDataset + quality report
      ├─ experiment adapter → persist and verify
      ├─ training → raw examples + token parity checks
      └─ evaluation → verified tasks + tools
```

## Proposed ownership

```text
src/gradient_gym/
├── data/
│   ├── contracts.py          # Resolved source, validation report, split assignments, prepared data
│   ├── pipeline.py           # DataPipeline: order steps and enforce gates
│   ├── loaders/
│   │   ├── mbpp.py           # Pinned course traces and original benchmark questions
│   │   └── jsonl.py          # Local path restrictions and source fingerprint
│   ├── validation/
│   │   ├── traces.py         # Apply existing Pydantic schemas and report rejected rows
│   │   └── integrity.py      # Cross-split leakage checks
│   ├── splitting/grouped.py  # Existing deterministic group allocation
│   ├── preprocessing/
│   │   └── sft.py            # SFTPreprocessor: conversation formatting and targets
│   ├── tokenization.py       # Token IDs, masks and truncation checks
│   ├── inspection.py         # Sample verified examples for display
│   └── prepared.py           # Verify persisted inputs before consumption
└── pipeline/preparation.py   # Run paths, persistence and CLI/worker integration
```

Keep dependencies one way: `pipeline/` calls `data/`. The preprocessor does not select splits, own run paths, load a model or persist artifacts. The training adapter still checks native TRL batches against prepared labels. Local JSONL remains MBPP-compatible, not arbitrary benchmark support.

## Example usage (proposed, not shipped)

```python
pipeline = DataPipeline(recipe=recipe, profile=effective_profile)
source = pipeline.load()
report = pipeline.validate(source)  # no tokenizer needed
splits = pipeline.split(source, report)
prepared = pipeline.prepare(splits, preprocessor=SFTPreprocessor(tokenizer))

# Alternative for automated runs: same checks, no manual steps.
prepared = pipeline.run(preprocessor=SFTPreprocessor(tokenizer))
```

The staged API must bind validation and splits to the same source fingerprint, recipe and profile. Reject stale or mismatched inputs. Production workers should defer tokenizer construction until validation succeeds. Keep fingerprints and persisted field names stable; avoid duplicating large payloads just to change their Python types.

For example, two teacher traces for task 42 must stay together regardless of row order. A validation task contributes its original question and tests to evaluation, never its teacher solution. For 100% training, there is no development comparison.

## Implementation checklist

- [ ] Capture existing behavior with synthetic fixtures for local and fake remote workers. Compare resolved revisions, split assignments, fingerprints, prepared payloads and inspection output.
- [ ] Define typed intermediate values. Return resolved metadata and a recipe copy; verify the caller’s recipe remains unchanged and downstream workers use pinned revisions.
- [ ] Extract loading and validation. Preserve JSONL path checks, rejection reports, grouped splits, Quick feasibility, reviewed revision/count checks and cross-split duplicate rejection. Validation-only must not initialize a tokenizer or model.
- [ ] Extract `SFTPreprocessor`. Test assistant-only labels, tool-output masking, truncation, empty targets, end markers and full native TRL parity. Sampling affects display only.
- [ ] Compose `DataPipeline` and test staged versus one-shot equivalence without run directories. Reject bypassed validation and mismatched source/split inputs.
- [ ] Adapt experiment preparation and inspection. Retain partial failure evidence, retention rules, integrity checks and existing CLI, dashboard and worker contracts. Test tampered prepared data and training-only execution.
- [ ] Hand off verified task and tool inputs to the Evaluator plan. Keep evaluation independent of SFT-specific label structures.
- [ ] Run focused offline fixtures, `make check` and `make web`. Record results and limitations. After acceptance, update [architecture](../architecture.md) and the [handbook](../handbook/README.md).

## Follow-up, not part of this refactor

When implementing DPO, introduce a shared `Preprocessor` protocol in `preprocessing/base.py` and a `DPOPreprocessor` in `preprocessing/dpo.py` for prompt/chosen/rejected examples. Confirm which validation and grouping rules genuinely apply to both. Do not introduce a registry, new YAML selectors, automatic data cleaning or a new storage format now.

**Open question:** which typed values need a public API beyond the verified dataset and report? Keep the rest internal until a second consumer needs them.

**Verification:** Planning only. Implementation and human acceptance pending.
