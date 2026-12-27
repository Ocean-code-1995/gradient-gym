---
name: python-engineering
description: "Write, test or review Python code in Gradient Gym, including typing, numerical behavior, errors and API design."
---

# Python Engineering

## Signatures and contracts

Annotate production parameters and returns, including positional-only, keyword-only, variadic, nested and private functions, callbacks and constructors (`-> None`). Omit implicit `self` and `cls`. Type yielded values with `Iterator[T]` or `AsyncIterator[T]` as appropriate. Keep framework signatures compatible and runtime-resolvable where FastAPI or Pydantic inspects them.

Use strict Pydantic models for external validation, frozen dataclasses for internal results, `TypedDict` for stable dictionary shapes, `Literal` for closed choices and protocols for interchangeable behavior. Prefer read-only collection interfaces when callers need not supply mutable containers. Keep generic JSON at serialization boundaries; justify `Any` at dynamic SDK edges instead of hiding uncertainty with casts or new heavy imports.

## Google-style docstrings

Cover public modules, classes, functions and methods. Apply the [ownership test](../repo-architecture/SKILL.md#document-ownership-at-the-boundary). Start functions with an imperative summary. Explain significant side effects, assumptions and corrective actions. Use `Args:`, `Returns:` or `Yields:`, `Raises:` and `Attributes:` as needed. Do not repeat type hints, implicit receivers or obvious None returns. Document construction once on the class. For numerical routines, include relevant shapes, units, denominators, edge cases, interpretation and references for mathematical definitions.

Empty package markers need no filler. An unchanged inherited contract or trivial framework callback need not repeat the original documentation; document changed semantics and user-visible routes. Keep private helpers concise. Type test fixtures, helpers and returns; explain subtle scenarios or invariants, not self-explanatory test names. These are review standards, not claims of complete lint coverage.

## Implementation

Use descriptive verbs such as `validate_split_ratios`. Prefer functions for stateless calculations. Avoid a hierarchy for a single algorithm. Apply the [ownership rubric](../repo-architecture/SKILL.md#dependency-review) to functions around 40–50 lines. Keep SDK-specific types at the adapter edge; validate values before passing typed results inward.

Follow the [algorithm naming convention](../../../docs/architecture.md): spell out concrete methods such as `SupervisedFineTuning`; keep `sft` for the YAML identifier and module. A stage is a workflow step, not an algorithm. In [sft.py](../../../src/gradient_gym/training/sft.py), keep TRL configuration and trainer construction as separate helpers on the same method: both implement one algorithm and configuration can be tested without initializing a trainer. Move shared cancellation and prepared-input checks to their domain owners rather than splitting the class by size.

Raise domain errors with a field path or task ID, reason and corrective action. CLI adapters render errors to stderr and return nonzero. Test observable contracts, empty inputs and invalid values. For numerical code check masks, shapes, dtype, device, denominators, finite values and reference parity including gradients where relevant.

Mirror source areas under tests/unit/, use tests/integration/ for workflows and tests/fixtures/ for tiny synthetic inputs. Inspect pyproject.toml and Makefile before invoking uv, Ruff, mypy or pytest. Report missing tooling instead of treating planned targets as installed.
