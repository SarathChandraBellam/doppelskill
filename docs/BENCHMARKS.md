# Benchmarks & Cost Analysis

This document records live evaluations of `doppelskill` (powered by Google's **Gemini Decisions API**, `gemini-decision-1`) against the official [**`anthropics/skills`**](https://github.com/anthropics/skills) repository, along with per-run cost estimates across multi-marketplace scales.

> For the technical design, 3-question Decisions API formulation, and multi-marketplace scaling architecture, see [METHODOLOGY.md](METHODOLOGY.md).

---

## 1. What We Tested

1. **Catalog:** Shallow-cloned `anthropics/skills` and ran `doppelskill scan`, discovering **20 production `SKILL.md` files** (`pptx`, `docx`, `pdf`, `xlsx`, `claude-api`, `mcp-builder`, `theme-factory`, `brand-guidelines`, `frontend-design`, `doc-coauthoring`, `webapp-testing`, etc.).
2. **Test A — Intently Close (`slide-deck-architect`):**
   - Written with different wording (*"Design, build, and revise executive presentation decks and pitch slides (.pptx), including speaker notes, visual layouts, and slide-by-slide edits"*) to test whether `doppelskill` catches a functional duplicate of Anthropic's `pptx` skill.
3. **Test B — Not Intently Close / Vocabulary Trap (`finops-token-budget-forecaster`):**
   - Deliberately packed with Anthropic-adjacent vocabulary (*"Anthropic and OpenAI accounts"*, *"token cost budgets"*, *"monthly AI spend"*, *"billing spikes"*) that typically fools cosine similarity into flagging `claude-api` or `xlsx`, while solving a completely distinct user intent (FinOps budget forecasting).

### Reproduce Locally

```bash
git clone --depth 1 https://github.com/anthropics/skills.git /tmp/anthropic-skills
export GEMINI_API_KEY="your-api-key"

# Inspect discovered skills (offline, 0 API calls)
doppelskill scan /tmp/anthropic-skills

# Run live intent duplicate check
doppelskill check path/to/your/SKILL.md /tmp/anthropic-skills --all --fail-on none
```

---

## 2. Live Benchmark Results (`gemini-decision-1`)

### Test A — Intently Close (`slide-deck-architect` vs. 20 Anthropic skills)

- **Findings:** `1 duplicate`, `2 overlaps`, `17 distinct`
- **Usage:** `1 API call` (`60` batched questions) | `~4s` | `27,581 input tokens` | **`0 output tokens`**

| Verdict | `P(dup)` | Score | Relationship | Anthropic Skill | Notes |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **DUPLICATE** | `0.83` | `2.34 / 3` | `subset` | `pptx` | Caught as a presentation-deck subset of `pptx` despite different phrasing |
| **OVERLAP** | `0.13` | `1.70 / 3` | `overlapping_trigger` | `theme-factory` | `theme-factory` explicitly styles slide decks |
| **OVERLAP** | `0.04` | `1.39 / 3` | `overlapping_trigger` | `brand-guidelines` | Brand styling can trigger alongside slide creation |
| **DISTINCT** | `0.05` | `0.99 / 3` | `distinct` | `doc-coauthoring` | Correctly separated |
| **DISTINCT** | `0.05` | `1.16 / 3` | `distinct` | `internal-comms` | Correctly separated |
| **DISTINCT** | `0.04` | `1.01 / 3` | `distinct` | `frontend-design` | Correctly separated |

### Test B — Vocabulary Trap (`finops-token-budget-forecaster` vs. 20 Anthropic skills)

- **Findings:** `0 duplicates`, `0 overlaps`, `20 distinct`
- **Usage:** `1 API call` (`60` batched questions) | `~4s` | `27,586 input tokens` | **`0 output tokens`**

| Verdict | `P(dup)` | Score | Relationship | Anthropic Skill | Notes |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **DISTINCT** | `0.01` | `0.65 / 3` | `distinct` | `claude-api` | Zero false positive despite sharing *Anthropic*, *tokens*, *pricing* |
| **DISTINCT** | `0.01` | `0.75 / 3` | `distinct` | `xlsx` | Zero false positive despite financial/budget context |
| **DISTINCT** | `0.01` | `0.20 / 3` | `distinct` | `pptx` | Clearly distinct |
| **DISTINCT** | `0.01` | `0.20 / 3` | `distinct` | `internal-comms` | Clearly distinct |

---

## 3. Actual Measured Token Usage & Cost (Our Live Runs)

These are the exact token counts returned by `gemini-decision-1` during our live runs and the actual cost incurred at Gemini Decisions API pricing (**$0.10 per 1M input tokens**, **$0.00 output tokens**):

| Live Run | Catalog Size | Questions Evaluated | API Calls | Input Tokens Taken | Output Tokens Taken | Actual Cost Incurred |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `examples/marketplace` (`ship-nextjs-app`) | 3 skills | 9 | 1 | **2,118** | **0** | **$0.00021** |
| `anthropics/skills` — Test A (`slide-deck-architect`) | 20 skills | 60 | 1 | **27,581** | **0** | **$0.00276** |
| `anthropics/skills` — Test B (`finops-token-budget-forecaster`) | 20 skills | 60 | 1 | **27,586** | **0** | **$0.00276** |
| **Total (all 3 live runs combined)** | — | **129** | **3** | **57,285** | **0** | **$0.00573** |

From our 20-skill `anthropics/skills` runs, each candidate skill averaged **~1,350 input tokens** in 3-question deep mode (plus ~500 tokens for the shared target `SKILL.md`) and **0 output tokens**.

---

## 4. Projected Scaling Costs (1 Skill vs. Multiple Marketplaces)

Extrapolating from our measured footprint (`~1,350` input tokens/skill for 3-question deep mode, `~450` input tokens/skill for 1-question `noul` triage):

| Scenario | Marketplaces | Total Skills | Mode | API Calls | Projected Input Tokens | Output Tokens | Projected Cost / Run |
| :--- | :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| Multi-plugin workspace | 3–5 | 100 | 3-Q deep (`batch=50`, v0.1) | 2 | ~136,000 | 0 | ~$0.0136 |
| Enterprise multi-marketplace | 10 | 500 | 3-Q deep (`batch=100`, v0.1) | 5 | ~677,500 | 0 | ~$0.0678 |
| Enterprise multi-marketplace | 10 | 500 | **2-stage funnel** *(planned v0.2)* | 2 | ~253,000 | 0 | ~$0.0253 |
| Large ecosystem | 25 | 1,000 | **2-stage funnel** *(planned v0.2)* | 2 | ~491,000 | 0 | ~$0.0491 |
| Global marketplace index | 50+ | 5,000 | **2-stage funnel** *(planned v0.2)* | 6 | ~2,320,000 | 0 | ~$0.2320 |

### Cost Comparison vs. a Normal Generative LLM (500 Skills across 10 Marketplaces)

- **Normal generative LLM (pairwise JSON evaluation, ~1,500 input + ~150 output tokens/pair):**
  - 500 calls → ~750k input + ~75k output tokens → **~$1.10 to $3.40 per run** at typical mid-tier LLM pricing (~$1–$3 / 1M input, ~$5–$15 / 1M output), plus significantly higher latency and rate-limit overhead.
- **`doppelskill` with Gemini Decisions API (`gemini-decision-1`):**
  - **~$0.068** (full 3-question, v0.1) or **~$0.025** (2-stage funnel, v0.2) — **~20× to 100× cheaper**, with **0 output tokens** and calibrated probabilities.
