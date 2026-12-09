# Contributing to doppelskill

Contributions are welcome!

## Local Setup

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

## Running Tests & Linting

```bash
.venv/bin/pytest
.venv/bin/ruff check src tests
```

## Adding a Decisions Provider

1. Subclass `doppelskill.providers.base.DecisionsProvider`.
2. Implement `evaluate(shared_input, questions) -> DecisionBatchResult`.
3. Register the provider in `doppelskill.providers.__init__` or via `register_provider(...)`.
4. Add unit tests with mocked transport in `tests/`.
