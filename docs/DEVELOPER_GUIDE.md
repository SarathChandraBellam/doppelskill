# Developer Guide

This guide covers using `doppelskill` as a **Python library**, running the **CLI** in local workflows and CI/CD, extending it with **custom Decisions API providers**, and developing locally.

---

## 1. Installation

### As a Python Library / CLI (from GitHub)

```bash
pip install git+https://github.com/SarathChandraBellam/doppelskill.git
```

### Local Development Setup (`uv`)

```bash
git clone https://github.com/SarathChandraBellam/doppelskill.git
cd doppelskill
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

Set your API key:

```bash
export GEMINI_API_KEY="your-api-key"
```

---

## 2. Python Library Usage

### Check a `SKILL.md` Against a Marketplace or Plugin Folder

```python
from doppelskill import GeminiDecisionsProvider, IntentDuplicateAnalyzer

provider = GeminiDecisionsProvider(model="gemini-decision-1")
analyzer = IntentDuplicateAnalyzer(
    provider,
    duplicate_threshold=0.70,
    overlap_threshold=0.40,
    batch_size=50,
)

report = analyzer.analyze_paths(
    "examples/candidate_skill/SKILL.md",
    "examples/marketplace",
)

for match in report.matches:
    print(
        f"{match.verdict.value:10s} "
        f"P(dup)={match.duplicate_probability:.2f} "
        f"score={match.overlap_score:.2f}/3 "
        f"rel={match.relationship.value:20s} "
        f"{match.candidate_name}"
    )

print("Input tokens:", report.usage.total_input_tokens)
print("Output tokens:", report.usage.total_output_tokens)  # 0
```

### Programmatic Parsing & Scanning

```python
from doppelskill import parse_skill_file, scan_catalog

target = parse_skill_file("examples/candidate_skill/SKILL.md")
catalog = scan_catalog("examples/marketplace", exclude_paths={target.path})
```

---

## 3. Writing a Custom Decisions Provider

`doppelskill` is provider-agnostic. Subclass `DecisionsProvider` and register it with `register_provider`:

```python
from doppelskill import (
    DecisionBatchResult,
    DecisionQuestion,
    DecisionsProvider,
    register_provider,
)

class MyDecisionsProvider(DecisionsProvider):
    name = "my-provider"
    model = "my-decision-model"
    max_questions_per_call = 500

    def evaluate(
        self,
        shared_input: str,
        questions: dict[str, DecisionQuestion],
    ) -> DecisionBatchResult:
        # Call your Decisions endpoint and map responses to DecisionAnswer objects
        ...

register_provider("my-provider", MyDecisionsProvider)
```

### Built-in Providers

| Provider | Default Model | Environment Variable |
| :--- | :--- | :--- |
| `gemini` *(default)* | `gemini-decision-1` | `GEMINI_API_KEY` |
| `openai` | `gpt-6-luna` | `OPENAI_API_KEY` |

Using the OpenAI Luna adapter from CLI:

```bash
export OPENAI_API_KEY="your-api-key"
doppelskill check path/to/SKILL.md path/to/marketplace --provider openai --model gpt-6-luna
```

---

## 4. CLI Reference & CI/CD Integration

### Commands

```bash
# Check a SKILL.md against a marketplace/plugin folder
doppelskill check examples/candidate_skill/SKILL.md examples/marketplace

# Show all skills (including distinct) and write JSON report
doppelskill check path/to/SKILL.md path/to/plugins \
  --threshold 0.70 \
  --overlap-threshold 0.40 \
  --batch-size 50 \
  --all \
  --json-out report.json

# Inspect discovered skills offline (0 API calls)
doppelskill scan examples/marketplace

# List registered Decisions API providers
doppelskill providers
```

### CI/CD Exit Codes

Control CI failure behavior with `--fail-on duplicate|overlap|any|none` (default: `duplicate`):
- `0`: No matching findings
- `1`: Findings exceeded threshold
- `2`: Provider, configuration, or runtime error

### GitHub Actions Example

```yaml
- name: Check for intent-duplicate skills
  env:
    GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
  run: |
    pip install git+https://github.com/SarathChandraBellam/doppelskill.git
    doppelskill check path/to/new/SKILL.md ./plugins --fail-on duplicate --json-out doppelskill-report.json
```

---

## 5. Testing & Linting

```bash
.venv/bin/pytest -v
.venv/bin/ruff check src tests
```
