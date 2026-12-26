---
name: prompt-versioning
description: "Change, compare or roll back saved training prompts, evaluation instructions, tool descriptions or chat templates. Excludes skill and documentation edits."
---

# Prompt Versioning

Locate the effective text and its selection in the recipe, tokenizer revision or evaluation harness. Include composition order, system messages, tool schemas, special tokens and generation prefixes. Distinguish train-time formatting from inference-time prompting.

Create a new immutable version for changed repository-owned runtime text, even a typo. Never overwrite a version referenced by a run. For upstream templates pin the revision and record a digest of the resolved template. Do not create versions per dataset row. Record the selected versions, composition, hashes and rollback selection in the experiment record without saving private rendered messages.

Keep candidates isolated from shared defaults. Compare old and new rendering on identical synthetic multi-turn fixtures; check placeholders, token IDs, assistant masks, truncation and end markers. Invalidate affected cached artifacts when effective inputs change. For evaluation changes, re-score comparable models under the same protocol or flag incomparability. Record evidence and obtain acceptance before switching shared defaults. Roll back the complete selection, not just the base prompt.
