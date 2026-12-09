# Benchmarks, Methodology, Scaling & Cost Analysis

This document explains **what we tested**, the **Decisions API methodology** behind `doppelskill`, **why Decisions API beats both cosine similarity and generative LLMs**, and **how to scale 1-skill checks across multiple marketplaces** with concrete per-run cost estimates.

---

## 1. What We Did in This Benchmark

To validate `doppelskill` on real-world agent skills rather than toy strings, we ran a live evaluation against the official [**`anthropics/skills`**](https://github.com/anthropics/skills) repository using Google's **Gemini Decisions API (`gemini-decision-1`)**:

1. **Cloned the real catalog:** Shallow-cloned `anthropics/skills` and ran `doppelskill scan`, discovering **20 production `SKILL.md` files** (`pptx`, `docx`, `pdf`, `xlsx`, `claude-api`, `mcp-builder`, `theme-factory`, `brand-guidelines`, `frontend-design`, `doc-coauthoring`, `webapp-testing`, etc.).
2. **Created two contrasting test skills:**
   - **Test A — Intently Close (`slide-deck-architect`):** Written with different phrasing (*"Design, build, and revise executive presentation decks and pitch slides (.pptx), including speaker notes, visual layouts, and slide-by-slide edits"*) to test whether `doppelskill` catches a functional duplicate of Anthropic's `pptx` skill.
   - **Test B — Not Intently Close / Vocabulary Trap (`finops-token-budget-forecaster`):** Deliberately packed with Anthropic-adjacent vocabulary (*"Anthropic and OpenAI accounts"*, *"token cost budgets"*, *"monthly AI spend"*, *"billing spikes"*) that typically fools embedding/cosine-similarity checks into flagging `claude-api` or `xlsx`, while having a completely distinct user intent (FinOps budget forecasting).
3. **Executed live single-pass Decisions API checks:** Ran `doppelskill check` for each test skill against all 20 Anthropic skills, capturing exact verdicts, calibrated probabilities, relationship classifications, rubric scores, API calls, and token counts.

### Reproduce Locally

```bash
git clone --depth 1 https://github.com/anthropics/skills.git /tmp/anthropic-skills
export GEMINI_API_KEY="your-api-key"

# Inspect discovered skills (offline, 0 API calls)
doppelskill scan /tmp/anthropic-skills

# Run intent duplicate check
doppelskill check path/to/your/SKILL.md /tmp/anthropic-skills --all --fail-on none
```

---

## 2. Methodology with the Decisions API

Instead of pairwise generative prompting or vector cosine distance, `doppelskill` models duplicate detection as a **batched closed-set decision problem**:

### Shared Input Prefix + 3 Complementary Typed Questions per Candidate

For each batch of candidate skills from a marketplace:
- **Shared `input` (sent once):** The full normalized target `SKILL.md` (name, plugin namespace, description, and instructions).
- **3 typed questions per candidate skill** (all evaluated in parallel in a single forward pass):

| Question Key | Decisions API Type | Output | What It Measures |
| :--- | :--- | :--- | :--- |
| `c{i}__dup` | `noul` (Yes/No) | Calibrated `P(dup) ∈ [0.01, 0.99]` + confidence | Whether both skills serve the same core user intent / activation trigger (explicitly ignoring superficial wording or shared domain keywords). |
| `c{i}__rel` | `choice` (5-way) | Winning class + full probability distribution | Exact intent relationship: `exact_duplicate`, `subset`, `superset`, `overlapping_trigger`, or `distinct`. |
| `c{i}__score` | `score` (0–3 rubric) | Expected continuous score `0.00–3.00` | Degree of user-intent overlap across 4 ordered levels (`0` no overlap → `3` full intent duplication). |

### Verdict Decision Rule

Each candidate is deterministically assigned a verdict from the three calibrated signals:
- **`DUPLICATE`**: `P(dup) >= duplicate_threshold` (default `0.70`), **or** `relationship == exact_duplicate` with `overlap_score >= 2.0`.
- **`OVERLAP`**: `P(dup) >= overlap_threshold` (default `0.40`), **or** `relationship ∈ {subset, superset, overlapping_trigger}`, **or** `overlap_score >= 1.5`.
- **`DISTINCT`**: Otherwise.

Because `gemini-decision-1` supports up to **1,000 questions per forward pass**, `doppelskill` automatically chunks candidates into batches (default `batch_size=50` skills = 150 questions/call; configurable up to `333` skills/call in 3-question mode).

---

## 3. Why Decisions API Over a Normal LLM (and Over Cosine Similarity)

| Dimension | Cosine Similarity (Embeddings) | Normal Generative LLM (e.g. Flash/Sonnet/GPT) | `doppelskill` (Decisions API) |
| :--- | :--- | :--- | :--- |
| **Catches different-wording duplicates** | Inconsistent (sensitive to length & phrasing) | Yes | **Yes** |
| **Avoids shared-vocabulary false positives** | **No** (same domain words = high cosine) | Yes | **Yes** |
| **Output tokens billed** | 0 | **High** (JSON/CoT output per candidate or pair) | **0 output tokens** |
| **Calibration** | Geometric distance (uncalibrated) | Uncalibrated text / self-reported numbers | **Natively calibrated probabilities & confidence** |
| **Schema reliability** | N/A | Requires JSON schema / retry / parsing | **Strict typed answers (`noul`, `choice`, `score`)** |
| **Batching efficiency** | Local vector dot product | Degrades in long multi-item prompts | **Up to 1,000 independent questions in 1 forward pass** |
| **Latency** | Milliseconds | Seconds to minutes (autoregressive decoding) | **~150–250ms per small pass / ~2–4s per 60-question pass** |

**Key takeaway:** A generative LLM wastes both latency and money *generating* output tokens (`{"duplicate": true, "reason": "..."}`) one token at a time, and its self-reported "confidence" numbers are not probability-calibrated. A Decisions API scores all questions directly from the forward pass with **0 output tokens** and **true calibrated probabilities**.

---

## 4. Live Benchmark Results (`gemini-decision-1`)

### Test A — Intently Close (`slide-deck-architect` vs. 20 Anthropic skills)

- **Findings:** `1 duplicate`, `2 overlaps`, `17 distinct`
- **Usage:** `1 API call` | `~4s` | `27,581 input tokens` | **`0 output tokens`**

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
- **Usage:** `1 API call` | `~4s` | `27,586 input tokens` | **`0 output tokens`**

| Verdict | `P(dup)` | Score | Relationship | Anthropic Skill | Notes |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **DISTINCT** | `0.01` | `0.65 / 3` | `distinct` | `claude-api` | Zero false positive despite sharing *Anthropic*, *tokens*, *pricing* |
| **DISTINCT** | `0.01` | `0.75 / 3` | `distinct` | `xlsx` | Zero false positive despite financial/budget context |
| **DISTINCT** | `0.01` | `0.20 / 3` | `distinct` | `pptx` | Clearly distinct |
| **DISTINCT** | `0.01` | `0.20 / 3` | `distinct` | `internal-comms` | Clearly distinct |

---

## 5. Scaling Strategy: 1 Skill vs. Multiple Marketplaces

When checking a new `SKILL.md` against **multiple marketplaces** (e.g., internal plugins + Anthropic + Vercel + Cloudflare + community registries = 100 to 5,000+ skills), you can scale cleanly along four axes:

### 1. Unified Multi-Marketplace Folder or Federated Scan
- Mount/clone all target marketplaces under a single root (e.g. `marketplaces/<vendor>/<plugin>/skills/*/SKILL.md`) and point `doppelskill check` at the root—`scanner.py` automatically traverses all nested marketplaces and preserves plugin namespaces.
- For remote marketplaces, run `IntentDuplicateAnalyzer` in parallel across marketplace shards (one thread/worker per batch) and merge `AnalysisReport.matches` sorted by `(verdict, -duplicate_probability, -overlap_score)`.

### 2. Batch Sizing & Concurrency
- **3-question deep mode (`noul` + `choice` + `score`):** Up to **333 skills per API call** (`999` questions). Using `batch_size=50–100` with 4–8 concurrent workers evaluates **500 skills in ~4–6 seconds wall-clock time**.

### 3. Two-Stage Coarse-to-Fine Funnel (for 1,000–10,000+ Skills)
At very large scale, running all 3 questions on every obviously unrelated skill is unnecessary:
- **Stage 1 — Fast Triage Pass (1 `noul` question/skill):**
  - Evaluates up to **1,000 skills per single API call** (only ~450 tokens/skill instead of ~1,350 tokens/skill — **~3× cheaper**).
  - Filters out everything with `P(dup) < 0.25` (typically eliminating **95–98%** of the catalog).
- **Stage 2 — Deep Intent Classification (3 questions/skill):**
  - Runs the full `noul` + `choice` + `score` suite only on the top 2–5% of surviving candidates to produce the exact relationship (`exact_duplicate` / `subset` / `superset` / `overlapping_trigger`) and rubric score.

### 4. CI/CD Incremental Gating
- In GitHub Actions, run `doppelskill check` only on `SKILL.md` files modified in a pull request, exiting non-zero (`--fail-on duplicate`) before a duplicate skill is ever merged into a marketplace.

---

## 6. Estimated Cost per Run (1 Skill vs. Multiple Marketplaces)

Grounded directly in our live `gemini-decision-1` measurements:
- **Observed 3-question deep footprint:** `~27,580` input tokens for 20 skills → **`~1,350` input tokens/skill** (plus ~500 tokens for the shared target `SKILL.md`).
- **1-question triage footprint:** **`~450` input tokens/skill** (one `noul` question per skill, up to 1,000 skills/call).
- **Gemini Decisions API pricing:** **~$0.10 per 1M input tokens**, **$0.00 output tokens**.

| Scenario | Marketplaces | Total Skills | Mode | API Calls | Est. Input Tokens | Output Tokens | Est. Cost / Run |
| :--- | :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| Small plugin repo *(measured)* | 1 | 3 | 3-Q deep | 1 | 2,118 | 0 | **$0.00021** |
| `anthropics/skills` *(measured)* | 1 | 20 | 3-Q deep | 1 | 27,581 | 0 | **$0.00276** |
| Multi-plugin workspace | 3–5 | 100 | 3-Q deep (`batch=50`) | 2 | ~136,000 | 0 | **~$0.0136** |
| Enterprise multi-marketplace | 10 | 500 | 3-Q deep (`batch=100`) | 5 | ~677,500 | 0 | **~$0.0678** |
| Enterprise multi-marketplace | 10 | 500 | **2-stage funnel** *(triage + top 20 deep)* | 2 | ~253,000 | 0 | **~$0.0253** |
| Large ecosystem | 25 | 1,000 | **2-stage funnel** *(triage + top 30 deep)* | 2 | ~491,000 | 0 | **~$0.0491** |
| Global marketplace index | 50+ | 5,000 | **2-stage funnel** *(5 triage + 1 deep)* | 6 | ~2,320,000 | 0 | **~$0.2320** |

### Cost Comparison vs. a Normal Generative LLM (500 Skills across 10 Marketplaces)

- **Normal generative LLM (pairwise JSON evaluation, ~1,500 input + ~150 output tokens/pair):**
  - 500 calls × (~1,500 input + ~150 output) = ~750k input + ~75k output tokens.
  - At typical mid-tier LLM pricing (~$1–$3 / 1M input, ~$5–$15 / 1M output): **~$1.10 to $3.40 per run** and significantly higher latency/rate-limit overhead.
- **`doppelskill` with Gemini Decisions API (`gemini-decision-1`):**
  - **~$0.068** (full 3-question) or **~$0.025** (2-stage funnel) — **~20× to 100× cheaper**, with **0 output tokens** and calibrated probabilities.
