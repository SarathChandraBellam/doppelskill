# Methodology & Scaling Architecture

This document explains how `doppelskill` detects **intent-level duplicates** across AI agent skills (`SKILL.md`), why **Decisions APIs** outperform both cosine similarity and generative LLMs for this task, and how to scale checks from a single plugin folder to multiple marketplaces.

---

## 1. The Problem: Semantic Similarity ≠ Intent Equivalence

Standard duplicate detection embeds two `SKILL.md` files into vectors and computes **cosine similarity**. For AI agent skill routing, that breaks in two opposite ways:

- **False positives (shared vocabulary, distinct intent):** Two skills in the same ecosystem (e.g., `vercel-deployments` and `vercel-env-vars`, or `claude-api` and a FinOps budget forecaster mentioning Anthropic tokens) share dense keywords and score high on cosine similarity — even though they solve completely different user goals.
- **False negatives (different wording, same intent):** Two skills written in different styles (e.g., `slide-deck-architect` vs. `pptx`) may have modest lexical/embedding overlap, yet an AI agent router would trigger both on the exact same user request.

---

## 2. Decisions API Methodology (1-to-1 Pair Evaluation in Parallel)

`doppelskill` evaluates **1 target `SKILL.md` vs. each candidate `SKILL.md`** as a **batched closed-set decision problem** using Google's **Gemini Decisions API (`gemini-decision-1`)** (or any plugged-in `DecisionsProvider`).

### Shared Input Prefix + 3 Complementary Typed Questions per Pair

For every batch of candidate skills:
- **Shared `input` (sent once):** The normalized target `SKILL.md` (name, plugin namespace, description, and instructions).
- **3 typed questions per candidate skill** (all evaluated in parallel in a single forward pass):

| Question Key | Decisions API Type | Output | What It Evaluates for the Pair |
| :--- | :--- | :--- | :--- |
| `c{i}__dup` | `noul` (Yes/No) | Calibrated `P(dup) ∈ [0.01, 0.99]` + confidence | Whether both skills serve the same core user intent / activation trigger (ignoring superficial wording or shared domain keywords). |
| `c{i}__rel` | `choice` (5-way) | Winning class + full probability distribution | Exact intent relationship: `exact_duplicate`, `subset`, `superset`, `overlapping_trigger`, or `distinct`. |
| `c{i}__score` | `score` (0–3 rubric) | Continuous expected score `0.00–3.00` | Degree of user-intent overlap across 4 ordered levels (`0` no overlap → `3` full intent duplication). |

Because `gemini-decision-1` evaluates up to **1,000 questions** against a shared input in one forward pass, comparing 1 target skill against 20 catalog skills (`20 pairs × 3 questions = 60 questions`) executes in **1 single API call** with **0 output tokens**.

### Deterministic Verdict Rule

Each candidate pair is classified from all three calibrated signals:
- **`DUPLICATE`**: `P(dup) >= duplicate_threshold` (default `0.70`), **or** `relationship == exact_duplicate` with `overlap_score >= 2.0`.
- **`OVERLAP`**: `P(dup) >= overlap_threshold` (default `0.40`), **or** `relationship ∈ {subset, superset, overlapping_trigger}`, **or** `overlap_score >= 1.5`.
- **`DISTINCT`**: Otherwise.

---

## 3. Why Decisions API Over a Normal Generative LLM (and Cosine Similarity)

| Dimension | Cosine Similarity (Embeddings) | Normal Generative LLM (Flash / Sonnet / GPT) | `doppelskill` (Decisions API) |
| :--- | :--- | :--- | :--- |
| **Catches different-wording duplicates** | Inconsistent (length & phrasing sensitive) | Yes | **Yes** |
| **Avoids shared-vocabulary false positives** | **No** (same domain words = high cosine) | Yes | **Yes** |
| **Output tokens billed** | 0 | **High** (JSON / reasoning generated per pair) | **0 output tokens** |
| **Probability calibration** | Geometric distance (uncalibrated) | Uncalibrated self-reported scores | **Natively calibrated probabilities & confidence** |
| **Schema reliability** | N/A | Requires JSON mode, retries, and parsing | **Strict typed outputs (`noul`, `choice`, `score`)** |
| **Batching efficiency** | Local vector math | Quality degrades in huge multi-item prompts | **Up to 1,000 independent questions in 1 forward pass** |
| **Latency** | Milliseconds | Seconds to minutes (autoregressive decoding) | **Single forward pass (~2–4s for 60 questions)** |

---

## 4. Scaling Strategy: 1 Skill vs. Multiple Marketplaces

> **Implementation status:** Recursive nested-folder scanning and automatic chunked batching (`batch_size`) are **shipped in v0.1**. Native multi-marketplace `--catalog` flags, concurrent batch workers, and the `--two-stage` coarse-to-fine funnel are **planned for v0.2** (see the [Roadmap in README.md](../README.md#roadmap-whats-shipped-vs-whats-next)).

### 1. Unified Multi-Marketplace Folder (Shipped v0.1) → Federated `--catalog` (Planned v0.2)
- **Today (v0.1):** Place multiple marketplace repos under one root directory (e.g., `marketplaces/anthropic/`, `marketplaces/vercel/`, `marketplaces/cloudflare/`) and run `doppelskill check`. The scanner traverses all nested marketplaces and preserves plugin namespaces.
- **Coming in v0.2:** Pass multiple `--catalog` paths or remote Git/marketplace URLs directly, run concurrent workers per marketplace shard, and merge results into a single ranked `AnalysisReport`.

### 2. Chunked Batching & Concurrency
- **3-question deep mode:** Up to **333 skills per API call** (`999` questions). Using `batch_size=50–100` (shipped) with 4–8 concurrent workers (v0.2) evaluates **500 skills in ~4–6 seconds wall-clock time**.

### 3. Two-Stage Coarse-to-Fine Funnel (`--two-stage`, Planned v0.2)
For large ecosystems (500–5,000+ skills), asking all 3 questions for every obviously unrelated skill wastes ~67% of input tokens:
- **Stage 1 — Fast Filter (1 `noul` Yes/No question per skill):**
  - Fits up to **1,000 skills in 1 single API call** (~450 tokens/skill instead of ~1,350 — **~3× cheaper**).
  - Immediately drops unrelated skills scoring `P(dup) < 0.25` (typically **95–98%** of the catalog).
- **Stage 2 — Deep Check (3 questions per skill, shortlist only):**
  - Runs the full `noul` + `choice` + `score` suite only on the ~20–30 shortlisted candidates to determine the exact relationship (`exact_duplicate` / `subset` / `superset` / `overlapping_trigger`) and overlap score.

### 4. Incremental CI/CD Gating (Shipped v0.1)
- Run `doppelskill check` in CI only on `SKILL.md` files added or modified in a pull request, using `--fail-on duplicate` to block redundant skills before merge.

---

For live evaluation numbers and per-run cost tables across 3 to 5,000 skills, see [BENCHMARKS.md](BENCHMARKS.md).
