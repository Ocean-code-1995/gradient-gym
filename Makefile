.PHONY: install format lint typecheck test test-cov check web dashboard smoke
PY := uv run --no-sync
install:
	uv sync --locked --all-extras
format:
	$(PY) ruff format src tests
lint:
	$(PY) ruff check src tests
	$(PY) ruff format --check src tests
typecheck:
	$(PY) mypy src --follow-imports=silent
test:
	$(PY) pytest -q
test-cov:
	$(PY) pytest --cov=gradient_gym --cov-report=term-missing
check: lint typecheck test
	uv lock --check --offline
web:
	npm --prefix dashboard ci
	npm --prefix dashboard test
	npm --prefix dashboard run build
dashboard:
	$(PY) gradient-gym dashboard
smoke:
	$(PY) gradient-gym run configs/experiments/mbpp-sft.yaml --profile smoke
