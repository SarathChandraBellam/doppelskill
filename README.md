# doppelskill

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![CI](https://github.com/SarathChandraBellam/doppelskill/actions/workflows/ci.yml/badge.svg)](https://github.com/SarathChandraBellam/doppelskill/actions/workflows/ci.yml)
[![Powered by Gemini Decisions API](https://img.shields.io/badge/Gemini-Decisions%20API-4285F4.svg?logo=google&logoColor=white)](https://aistudio.google.com/)
[![Output Tokens: 0](https://img.shields.io/badge/Output%20Tokens-0-00C853.svg)](docs/BENCHMARKS.md)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

**Open-source Python framework & CLI for intent-level duplicate detection of AI agent skills (`SKILL.md`), powered by Decisions APIs.**

Cosine similarity flags unrelated skills that share domain vocabulary and misses duplicates phrased differently; generative LLMs are slow and costly. `doppelskill` uses **Gemini Decisions API (`gemini-decision-1`)** to evaluate intent overlap in a single forward pass with **zero output tokens** and calibrated probabilities—free and open source under the **MIT License**.

---

## Quickstart

```bash
pip install git+https://github.com/SarathChandraBellam/doppelskill.git
export GEMINI_API_KEY="your-api-key"

# Check a SKILL.md against any marketplace or plugin folder
doppelskill check examples/candidate_skill/SKILL.md examples/marketplace
```

```python
from doppelskill import GeminiDecisionsProvider, IntentDuplicateAnalyzer

analyzer = IntentDuplicateAnalyzer(GeminiDecisionsProvider())
report = analyzer.analyze_paths("examples/candidate_skill/SKILL.md", "examples/marketplace")
```

---

## Documentation

| Guide | What's Inside |
| :--- | :--- |
| **[Developer Guide](docs/DEVELOPER_GUIDE.md)** | Python library API, CLI reference, CI/CD GitHub Actions gate, and custom `DecisionsProvider` plugins |
| **[Methodology & Scaling](docs/METHODOLOGY.md)** | Decisions API 3-question formulation (`noul` / `choice` / `score`), why Decisions beats LLMs & cosine similarity, and multi-marketplace scaling |
| **[Benchmarks & Cost Analysis](docs/BENCHMARKS.md)** | Live runs against `anthropics/skills` (20 skills, 1 API call, 27.6k input / 0 output tokens, $0.00276 actual cost/run) and multi-marketplace projections |
| **[Contributing](CONTRIBUTING.md)** | Local setup, tests, linting, and adding new Decisions providers |

---

## Roadmap

| Capability | Status |
| :--- | :---: |
| 1-to-N `SKILL.md` vs. plugin/marketplace folder (`doppelskill check` + Python SDK) | Shipped (v0.1) |
| Pluggable Decisions API providers (`gemini-decision-1` default, OpenAI `gpt-6-luna` adapter) | Shipped (v0.1) |
| CI/CD JSON output & threshold exit codes (`--json-out`, `--fail-on`) | Shipped (v0.1) |
| Two-Stage Coarse-to-Fine Funnel (`--two-stage`, up to 1,000 skills/call, ~3× cheaper) | Planned (v0.2) |
| Native Multi-Marketplace Federation (`--catalog` paths / remote Git URLs + concurrency) | Planned (v0.2) |
| PyPI release (`pip install doppelskill`) & N-to-N marketplace audit (`doppelskill audit`) | Planned (v0.2–v0.3) |

---

## License

Released under the [MIT License](LICENSE).
