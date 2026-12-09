# doppelskill

**Open-source intent-level duplicate detection for AI agent skills (`SKILL.md`), powered by Decisions APIs.**

## Why `doppelskill`? (Intent Analysis vs. Cosine Similarity)

Traditional duplicate checks embed two `SKILL.md` files and compute **cosine similarity**. That fails in both directions for AI agent skill marketplaces:

- **False positives (shared vocabulary, distinct intent):** `vercel-deployments` and `vercel-env-vars` share dense domain vocabulary ("Vercel", "preview", "production", "CLI") and score high on cosine similarity — yet they solve completely different user intents.
- **False negatives (different wording, same intent):** `ship-nextjs-app` ("publish builds, roll back broken releases") and `vercel-deployments` ("promote preview URLs, CI/CD rollbacks") may be phrased differently and vary in length, yet both compete for the exact same agent trigger.
- **Why not a generative LLM?** Asking a chat LLM to compare a `SKILL.md` pairwise against hundreds of marketplace skills is slow and expensive because of output token generation and fragile JSON parsing.

**`doppelskill` solves this with Decisions APIs** — defaulting to Google's **Gemini Decisions API (`gemini-decision-1`)**:

- **Zero output tokens billed:** Returns calibrated probabilities and confidence scores directly in a single forward pass.
- **Batched parallel evaluation:** Evaluates up to **1,000 typed closed-set questions** (`noul` yes/no, `choice` multi-class, `score` rubric) over your target `SKILL.md` in a single request.
- **Actionable intent taxonomy:** Classifies every candidate skill as `exact_duplicate`, `subset`, `superset`, `overlapping_trigger`, or `distinct`, alongside calibrated duplicate probability `P(dup)` and an overlap rubric score (`0.0–3.0`).
- **Pluggable provider architecture:** Ships with `gemini` (`gemini-decision-1`) as the default and an extensible `DecisionsProvider` interface (including an OpenAI `gpt-6-luna` adapter and custom provider registry).

---

## Installation

```bash
pip install -e .
```

Or with `uv`:

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

Set your Gemini API key:

```bash
export GEMINI_API_KEY="your-api-key"
```

---

## CLI Quickstart

### 1. Check a `SKILL.md` against a marketplace or plugin folder

```bash
doppelskill check examples/candidate_skill/SKILL.md examples/marketplace
```

### 2. CI/CD Gate (JSON output + exit code)

```bash
doppelskill check path/to/SKILL.md path/to/plugins \
  --threshold 0.70 \
  --fail-on duplicate \
  --json-out report.json
```

Exit codes:
- `0`: No findings matching `--fail-on` (`duplicate`, `overlap`, `any`, or `none`)
- `1`: Findings exceeded threshold (fails CI build)
- `2`: Configuration, provider, or runtime error

### 3. Inspect discovered skills offline (no API calls)

```bash
doppelskill scan examples/marketplace
```

### 4. List registered Decisions providers

```bash
doppelskill providers
```

---

## Python Library Usage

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
```

---

## Writing a Custom Decisions Provider

Implement `DecisionsProvider` and register it with `register_provider`:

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
        ...

register_provider("my-provider", MyDecisionsProvider)
```

You can also use the built-in OpenAI Luna Decisions adapter:

```bash
export OPENAI_API_KEY="your-api-key"
doppelskill check path/to/SKILL.md path/to/marketplace --provider openai --model gpt-6-luna
```

---

## Benchmarks, Methodology & Scaling Costs

Tested live against [**`anthropics/skills`**](https://github.com/anthropics/skills) (20 real skills, 60 typed questions in **1 single API call**, **0 output tokens**):

| Test Skill | Expected | Result (`gemini-decision-1`) | Input Tokens | Output Tokens | Est. Cost |
| :--- | :--- | :--- | :---: | :---: | :---: |
| `slide-deck-architect` *(close intent)* | Match `pptx` | **DUPLICATE** `pptx` (`P=0.83`), **OVERLAP** `theme-factory` (`P=0.13`) | 27,581 | 0 | ~$0.0028 |
| `finops-token-budget-forecaster` *(vocabulary trap)* | No match | **0 duplicates, 0 overlaps** (`claude-api` `P=0.01`) | 27,586 | 0 | ~$0.0028 |

**Multi-marketplace scaling (1 skill vs. N marketplaces):**
- **100 skills (3–5 marketplaces):** ~2 API calls, **~$0.014 / run**
- **500 skills (10 marketplaces, 2-stage funnel):** ~2 API calls, **~$0.025 / run** (~20×–100× cheaper than generative LLM pairwise prompting)
- **5,000 skills (50+ marketplaces, 2-stage funnel):** ~6 API calls, **~$0.23 / run**

See [docs/BENCHMARKS.md](docs/BENCHMARKS.md) for the full benchmark walkthrough, Decisions API methodology, why Decisions beats generative LLMs & cosine similarity, and multi-marketplace scaling architecture.

---

## Development

```bash
pytest
ruff check src tests
```

## License

MIT — see [LICENSE](LICENSE).
