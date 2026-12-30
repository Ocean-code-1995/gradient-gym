# Gradient Gym handbook

Use this directory for guides converted from **verified, user-accepted plans**. For pending work, see the [implementation roadmap](../todos/README.md). The [project architecture](../architecture.md) includes proposed designs and is not a list of available features.

## How-to guides

- [Set up Hugging Face Jobs credentials and private repository permissions](huggingface-credentials.md) — token checkboxes, local configuration and access recovery.

- [Inspect MBPP traces, train a model and compare it with the base](mbpp-sft.md) — local Quick workflow using the dashboard or CLI.

## Publishing a guide

1. Confirm acceptance for the specific outcome. Check commands, defaults and limitations against the implementation and its tests.
2. Update the existing topic or create a page here by reader need: a how-to, an explanation or a reference. Replace future tense and checklists with working examples, expected results and known limitations.
3. Preserve useful design rationale, measurements and diagrams. Keep editable sources and previews in `assets/<page-stem>/` beside the page. Use synthetic or approved public examples.
4. Link the guide here and from its plan. Record acceptance and evidence in the plan, move outstanding work to the roadmap, and mark the plan complete. Keep historical experiments reproducible.
