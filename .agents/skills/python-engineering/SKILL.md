---
name: python-engineering
description: "Write, test or review Python code in Gradient Gym, including typing, numerical behavior, errors and API design."
---

# Python Engineering

Annotate production functions and methods, including private helpers and return values. Use descriptive verbs such as validate_split_ratios. Give public modules, classes and functions Google-style docstrings documenting assumptions, units, returns and exceptions where relevant. Cite mathematical definitions.

Use strict Pydantic models for external contracts, frozen dataclasses for internal multi-field results, protocols for interchangeable boundaries, and functions for stateless calculations. Avoid a hierarchy for a single algorithm. Apply the [ownership rubric](../repo-architecture/SKILL.md#dependency-review) to functions around 40–50 lines. Keep SDK-specific types at the adapter edge; validate values before passing typed results inward.

Follow the [algorithm naming convention](../../../docs/architecture.md): spell out concrete methods such as `SupervisedFineTuning`; keep `sft` for the YAML identifier and module. A stage is a workflow step, not an algorithm. In [sft.py](../../../src/gradient_gym/training/sft.py), keep TRL configuration and trainer construction as separate helpers on the same method: both implement one algorithm and configuration can be tested without initializing a trainer. Move shared cancellation and prepared-input checks to their domain owners rather than splitting the class by size.

Raise domain errors with a field path or task ID, reason and corrective action. CLI adapters render errors to stderr and return nonzero. Test observable contracts, empty inputs and invalid values. For numerical code check masks, shapes, dtype, device, denominators, finite values and reference parity including gradients where relevant.

Mirror source areas under tests/unit/, use tests/integration/ for workflows and tests/fixtures/ for tiny synthetic inputs. Inspect pyproject.toml and Makefile before invoking uv, Ruff, mypy or pytest. Report missing tooling instead of treating planned targets as installed.
