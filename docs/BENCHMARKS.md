# Benchmarks, Test Approach & Cost Analysis

This document records a live evaluation of `doppelskill` (powered by Google's **Gemini Decisions API**, `gemini-decision-1`) against the official [**`anthropics/skills`**](https://github.com/anthropics/skills) repository (20 real-world `SKILL.md` files).

---

## 1. Test Approach

To verify that intent-based duplicate detection solves both **false negatives** (different wording, same intent) and **false positives** (shared vocabulary, distinct intent — the classic cosine-similarity failure mode), we evaluate two synthetic candidate skills against all 20 skills in `anthropics/skills`:

1. **Intently Close (`slide-deck-architect`)**
   - *Goal:* Confirm `doppelskill` catches a functional duplicate even when phrased differently from Anthropic's `pptx` skill.
   - *Summary:* *"Design, build, and revise executive presentation decks and pitch slides (.pptx), including speaker notes, visual layouts, and slide-by-slide edits."*

2. **Not Intently Close — Vocabulary Trap (`finops-token-budget-forecaster`)**
   - *Goal:* Confirm `doppelskill` rejects a false positive that shares heavy domain vocabulary (`Anthropic`, `tokens`, `pricing`, `budgets`, `accounts`) with Anthropic's `claude-api` and `xlsx` skills while solving a completely different user intent.
   - *Summary:* *"Forecast quarterly cloud and AI spend, set department token cost budgets, alert finance teams on spend anomalies, and run chargeback allocation across teams."*

### How Each Check Runs

For a target `SKILL.md` checked against **20 catalog skills**:
- The target `SKILL.md` is passed **once** as the shared `input`.
- `doppelskill` batches **3 typed decision questions per candidate skill** (`20 × 3 = 60` questions):
  1. `noul` (Yes/No) — calibrated duplicate probability `P(dup) ∈ [0.01, 0.99]`
  2. `choice` (5-way) — `exact_duplicate | subset | superset | overlapping_trigger | distinct`
  3. `score` (0–3 rubric) — continuous probability-weighted intent overlap score
- All 60 questions execute in **1 single forward-pass API call** with **0 output tokens**.

### Reproduce Locally

```bash
git clone --depth 1 https://github.com/anthropics/skills.git /tmp/anthropic-skills
export GEMINI_API_KEY="your-api-key"

# Inspect discovered skills (offline)
doppelskill scan /tmp/anthropic-skills

# Run intent duplicate check
doppelskill check path/to/your/SKILL.md /tmp/anthropic-skills --all --fail-on none
```

---

## 2. Live Benchmark Results (`gemini-decision-1`)

### Test A — Intently Close (`slide-deck-architect` vs. 20 Anthropic skills)

- **Summary:** `1 duplicate`, `2 overlaps`, `17 distinct`
- **API Calls:** `1` | **Latency:** ~4s | **Input Tokens:** `27,581` | **Output Tokens:** `0`

| Verdict | `P(dup)` | Score | Relationship | Anthropic Skill | Notes |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **DUPLICATE** | `0.83` | `2.34 / 3` | `subset` | `pptx` | Correctly identified as a Next/pitch-deck subset of `pptx` |
| **OVERLAP** | `0.13` | `1.70 / 3` | `overlapping_trigger` | `theme-factory` | `theme-factory` explicitly styles slide decks |
| **OVERLAP** | `0.04` | `1.39 / 3` | `overlapping_trigger` | `brand-guidelines` | Brand styling can trigger alongside slide creation |
| **DISTINCT** | `0.05` | `0.99 / 3` | `distinct` | `doc-coauthoring` | Correctly separated |
| **DISTINCT** | `0.05` | `1.16 / 3` | `distinct` | `internal-comms` | Correctly separated |
| **DISTINCT** | `0.04` | `1.01 / 3` | `distinct` | `frontend-design` | Correctly separated |

### Test B — Vocabulary Trap (`finops-token-budget-forecaster` vs. 20 Anthropic skills)

- **Summary:** `0 duplicates`, `0 overlaps`, `20 distinct`
- **API Calls:** `1` | **Latency:** ~4s | **Input Tokens:** `27,586` | **Output Tokens:** `0`

| Verdict | `P(dup)` | Score | Relationship | Anthropic Skill | Notes |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **DISTINCT** | `0.01` | `0.65 / 3` | `distinct` | `claude-api` | Zero false positive despite sharing *Anthropic*, *tokens*, *pricing* |
| **DISTINCT** | `0.01` | `0.75 / 3` | `distinct` | `xlsx` | Zero false positive despite financial/budget context |
| **DISTINCT** | `0.01` | `0.20 / 3` | `distinct` | `pptx` | Clearly distinct |
| **DISTINCT** | `0.01` | `0.20 / 3` | `distinct` | `internal-comms` | Clearly distinct |

---

## 3. Cost Analysis

Gemini Decisions API (`gemini-decision-1`) bills **only input tokens** (at **~$0.10 per 1M input tokens**) and **0 output tokens**:

| Benchmark Run | Catalog Size | Questions Evaluated | API Calls | Input Tokens | Output Tokens | Est. Cost (at $0.10 / 1M input) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `examples/marketplace` | 3 skills | 9 | 1 | 2,118 | 0 | **$0.00021** |
| `anthropics/skills` (Test A) | 20 skills | 60 | 1 | 27,581 | 0 | **$0.00276** |
| `anthropics/skills` (Test B) | 20 skills | 60 | 1 | 27,586 | 0 | **$0.00276** |
| **Projected 100-skill marketplace** | 100 skills | 300 | 2 (`batch_size=50`) | ~138,000 | 0 | **~$0.0138** |

> **Why this scales cleanly for CI/CD:** Running `doppelskill` on every pull request in a 20-skill marketplace costs **less than a third of a cent ($0.0028)** with zero output-token overhead, deterministic calibrated probabilities, and single-pass latency.

### Comparison of Approaches

| Approach | Catches Different-Wording Duplicates? | Avoids Shared-Vocabulary False Positives? | Output Tokens Billed | Calibrated Probabilities |
| :--- | :---: | :---: | :---: | :---: |
| **Cosine Similarity (Embeddings)** | Inconsistent | No (high false positives) | 0 | No (raw geometric distance) |
| **Generative LLM Pairwise Prompting** | Yes | Yes | High (costly & slow) | No |
| **`doppelskill` (Decisions API)** | **Yes** | **Yes** | **0** | **Yes (`noul`, `choice`, `score`)** |
