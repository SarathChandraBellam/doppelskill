# doppelskill

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![CI](https://github.com/SarathChandraBellam/doppelskill/actions/workflows/ci.yml/badge.svg)](https://github.com/SarathChandraBellam/doppelskill/actions/workflows/ci.yml)
[![Powered by Gemini Decisions API](https://img.shields.io/badge/Gemini-Decisions%20API-4285F4.svg?logo=google&logoColor=white)](https://aistudio.google.com/)
[![Output Tokens: 0](https://img.shields.io/badge/Output%20Tokens-0-00C853.svg)](docs/BENCHMARKS.md)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

**Open-source Python framework & CLI for intent-level duplicate detection of AI agent skills (`SKILL.md`), powered by Decisions APIs.**

Free and open source under the **MIT License**. Use `doppelskill` either as a **Python library** in your own agent/marketplace pipelines or as a **standalone CLI** in local development and CI/CD.

---

## Why `doppelskill`? (Intent Analysis vs. Cosine Similarity)

Traditional duplicate checks embed two `SKILL.md` files and compute **cosine similarity**. That fails in both directions for AI agent skill marketplaces:

- **False positives (shared vocabulary, distinct intent):** `vercel-deployments` and `vercel-env-vars` share dense domain vocabulary ("Vercel", "preview", "production", "CLI") and score high on cosine similarity — yet they solve completely different user intents.
- **False negatives (different wording, same intent):** `ship-nextjs-app` ("publish builds, roll back broken releases") and `vercel-deployments` ("promote preview URLs, CI/CD rollbacks") are phrased differently, yet both compete for the exact same agent trigger.
- **Why not a generative LLM?** Asking a chat LLM to compare a `SKILL.md` pairwise against hundreds of marketplace skills is slow and costly because of output token generation and fragile JSON parsing.

**`doppelskill` solves this with Decisions APIs** — defaulting to Google's **Gemini Decisions API (`gemini-decision-1`)**:

- **Zero output tokens billed:** Returns calibrated probabilities and confidence scores directly in a single forward pass.
- **Batched parallel evaluation:** Evaluates up to **1,000 typed closed-set questions** (`noul` yes/no, `choice` multi-class, `score` rubric) over your target `SKILL.md` in a single request.
- **Actionable intent taxonomy:** Classifies every candidate skill as `exact_duplicate`, `subset`, `superset`, `overlapping_trigger`, or `distinct`, alongside calibrated duplicate probability `P(dup)` and an overlap rubric score (`0.0–3.0`).
- **Pluggable provider architecture:** Ships with `gemini` (`gemini-decision-1`) as the default and an extensible `DecisionsProvider` interface (including an OpenAI `gpt-6-luna` adapter and custom provider registry).

---

## Installation (Python Library & CLI)

Install directly from GitHub with `pip`:

```bash
pip install git+https://github.com/SarathChandraBellam/doppelskill.git
```

Or install locally for development with `uv`:

```bash
git clone https://github.com/SarathChandraBellam/doppelskill.git
cd doppelskill
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

Set your Gemini API key:

```bash
export GEMINI_API_KEY="your-api-key"
```

---

## Python Framework / Library Usage

Import `doppelskill` directly in Python to integrate intent duplicate detection into skill registries, agent routers, or evaluation pipelines:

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

### Writing a Custom Decisions Provider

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

## Benchmarks, Methodology & Scaling Costs

Tested live against [**`anthropics/skills`**](https://github.com/anthropics/skills) (20 real skills, 60 typed questions in **1 single API call**, **0 output tokens**):

| Test Skill | Expected | Result (`gemini-decision-1`) | Input Tokens | Output Tokens | Est. Cost |
| :--- | :--- | :--- | :---: | :---: | :---: |
| `slide-deck-architect` *(close intent)* | Match `pptx` | **DUPLICATE** `pptx` (`P=0.83`), **OVERLAP** `theme-factory` (`P=0.13`) | 27,581 | 0 | ~$0.0028 |
| `finops-token-budget-forecaster` *(vocabulary trap)* | No match | **0 duplicates, 0 overlaps** (`claude-api` `P=0.01`) | 27,586 | 0 | ~$0.0028 |

See [docs/METHODOLOGY.md](docs/METHODOLOGY.md) for the Decisions API methodology, why Decisions beats generative LLMs & cosine similarity, and the multi-marketplace scaling architecture, and [docs/BENCHMARKS.md](docs/BENCHMARKS.md) for full benchmark tables and per-run cost breakdowns.

---

## Roadmap: What's Shipped vs. What's Next

| Capability | Status | Details |
| :--- | :---: | :--- |
| **1-to-N `SKILL.md` vs. folder check** | Shipped (v0.1) | Batched 3-question (`noul` + `choice` + `score`) analysis against any local plugin/marketplace folder |
| **Pluggable Decisions API providers** | Shipped (v0.1) | `gemini-decision-1` default, OpenAI `gpt-6-luna` adapter, and `register_provider()` hook |
| **CI/CD JSON report & exit codes** | Shipped (v0.1) | `--json`, `--json-out`, and `--fail-on duplicate\|overlap\|any\|none` |
| **Two-Stage Coarse-to-Fine Funnel (`--two-stage`)** | Planned (v0.2) | Stage 1 fast `noul`-only triage (up to 1,000 skills/call) → Stage 2 deep 3-question check on shortlist (~3× cheaper for 500–5,000+ skills) |
| **Native Multi-Marketplace Federation (`--catalog` / remote URLs)** | Planned (v0.2) | Pass multiple local directories or Git/marketplace URLs directly, run concurrent batch workers per marketplace, and merge unified reports |
| **N-to-N Full Marketplace Audit (`doppelskill audit`)** | Planned (v0.3) | Scan an entire marketplace to detect all internal duplicate skill clusters |
| **PyPI Package Release (`pip install doppelskill`)** | Planned (v0.2) | Publish official wheel & sdist releases to PyPI |

---

## Development

```bash
pytest
ruff check src tests
```

## Contributing & License

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

Released under the [MIT License](LICENSE) — free to use, modify, and distribute in open-source and commercial projects.
