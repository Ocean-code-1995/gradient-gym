# MBPP Quick · offline feasibility record

**Decision: stop before paid experiments.** This is a recipe review, not evidence of quality or speed. The historical full run `aa4ef5b0` is useful for timing context (54.58 training seconds, 16.04 GiB recorded peak). Its course evaluation `724aa14a` lacks attempt rows. Preserve the original summary. Do not subtract its interval from another report or retrain solely to replace missing observations.

## Reproduce the review

1. Start with the original Qwen/Qwen3-1.7B snapshot in the local Hugging Face cache. Use the full 40-character commit, not the historical prefix `70d244cc86cc` or a tuned checkpoint. In Model Analysis open a saved scan or run a local CPU scan. Inspect family ranks and the distinct parameter count including the embedding choice. Save an unedited Spectrum mask. Keep manual edits exploratory.
2. Copy [the design](../../../configs/studies/mbpp-quick.yaml) outside version control. Replace the four placeholders from the saved selection and resolved receipts. Keep the selection seed independent of the optimizer seed. Run from the project root with the same output root as the scan:

```sh
uv run --no-sync gradient-gym study /tmp/design.yaml /tmp/mbpp-review
```

3. Review `review.json`, `full.yaml`, `spectrum.yaml` and `random.yaml`. Use a new directory for each revision. Recipes are local; they neither authorize nor submit training. The profile is separate: explicitly select **Quick** (16 training groups, 8 validation, 10 updates, validate every 2). Random keeps the same family and tensor-size counts and fixed non-projection choices. Compare overlap as well as parameter counts.

## Evidence required before changing the decision

- Check the actual grouped split and ordered traces, labels, tokenizer, prompt, package versions, optimizer, steps and GPU against receipts. Reject mismatches for a controlled comparison. The design hashes describe intended inputs, not proof of execution.
- Prove a development scorer can retain sealed per-task attempts on the target hardware. The current HF course scorer produces aggregate evidence. If local scoring is infeasible, scope a remote development scorer separately. Keep the 257 official tasks out of tuning.
- In Experiment Explorer → Compare runs, choose one evaluation per checkpoint. Switch between full and random as reference. Save the JSON with source hashes, task IDs, bootstrap seed, draws and direction. Use the original paired report for trained vs base. A missing or incompatible task blocks a direct contrast.
- Record planned and actual costs separately for scan, GPU startup, training, upload, storage and evaluation. Do not combine estimates with invoices. Obtain separate approval, destinations and quotes before each paid operation.

## Result sheet · unmeasured

| Contrast | Question | Paired gain, 95% interval | Efficiency | Decision |
|---|---|---|---|---|
| Spectrum − random | Is ranking useful at equal budget? | Pending | Pending | Hold |
| Spectrum − full | Quality vs compute | Pending | Pending | Hold |
| Each trained − base | Did training help? | Pending | Pending | Hold |

Attach source IDs, failures, frozen checks, peak allocation, throughput and loss history. Predeclare the practical margin and primary contrast. Quick is diagnostic; replicate with matched training seeds and separate random draws before generalizing. Task intervals do not measure training variability.

Offline coverage: `make check` exercises recipe generation, deterministic control replay, revision rejection, direct contrasts and damaged observations. `make web` covers reference switching and missing metrics. Neither replaces live hardware or manual UI acceptance.
