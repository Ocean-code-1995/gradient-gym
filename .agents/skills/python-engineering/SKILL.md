---
name: python-engineering
description: "Write, test or review Python code in Gradient Gym, including typing, numerical behavior, errors and API design."
---

# Python Engineering

Annotate production functions and methods, including private helpers and return values. Use descriptive verbs such as validate_split_ratios. Give public modules, classes and functions Google-style docstrings documenting assumptions, units, returns and exceptions where relevant. Cite mathematical definitions.

Use strict Pydantic models for external contracts, frozen dataclasses for internal multi-field results, protocols for interchangeable boundaries, and functions for stateless calculations. Avoid a hierarchy for a single algorithm. Review modules around 300 lines and functions around 40–50 for mixed responsibilities, not mandatory splits.

Raise domain errors with a field path or task ID, reason and corrective action. CLI adapters render errors to stderr and return nonzero. Test observable contracts, empty inputs and invalid values. For numerical code check masks, shapes, dtype, device, denominators, finite values and reference parity including gradients where relevant.

Mirror source areas under tests/unit/, use tests/integration/ for workflows and tests/fixtures/ for tiny synthetic inputs. Inspect pyproject.toml and Makefile before invoking uv, Ruff, mypy or pytest. Report missing tooling instead of treating planned targets as installed.
