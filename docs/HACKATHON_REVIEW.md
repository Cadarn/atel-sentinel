# ATel-Sentinel — Hackathon Submission Review & Gap Analysis

## Overall Verdict

> [!IMPORTANT]
> **You have a strong, differentiated submission.** The domain is unusual and compelling, the neuro-symbolic architecture is genuinely novel, and the codebase is well-structured. But there are several concrete gaps that would cost you marks against a polished competitor. This document identifies them in priority order.

---

## 🟢 What's Working Well (Your Competitive Advantages)

### 1. Genuinely Novel Domain & Pitch
Most hackathon entries are "chatbot + RAG over docs" or "code assistant". A **real-time astronomy transient intelligence agent** is immediately memorable and technically defensible. The pitch narrative in [`PITCH_AND_NARRATIVE.md`](file:///Users/adam.hill/scratch/atel-sentinel/docs/PITCH_AND_NARRATIVE.md) articulates the zero-hallucination governance angle well.

### 2. Neuro-Symbolic Architecture Is Real, Not Marketing
The agent genuinely delegates physics to Astropy tools — unit conversion, coordinate parsing, Planck18 cosmology — rather than letting the LLM approximate. This is a credible, demonstrable anti-hallucination strategy. Judges can verify it.

### 3. Dual-Model Resilience
The Gemini → Ollama/Gemma 4 → deterministic-fallback cascade in [`extractor.py`](file:///Users/adam.hill/scratch/atel-sentinel/atel_sentinel/agents/extractor.py) is a genuine production pattern. The deterministic fallback at [line 155](file:///Users/adam.hill/scratch/atel-sentinel/atel_sentinel/agents/extractor.py#L155-L222) means the system never fails silently.

### 4. Emerging Topic Discovery (ETD) Is the "Wow" Feature
The semantic residual clustering in [`trend_agent.py`](file:///Users/adam.hill/scratch/atel-sentinel/atel_sentinel/agents/trend_agent.py) — projecting document embeddings onto UAT concept centroids, computing the residual, and clustering anomalous documents — is mathematically elegant and genuinely useful. This is the feature that distinguishes you from "just another extraction pipeline".

### 5. Solid Engineering Foundations
- Clean Pydantic models across 5 files in [`models/`](file:///Users/adam.hill/scratch/atel-sentinel/atel_sentinel/models/)
- Proper DuckDB schema with [6 normalised tables](file:///Users/adam.hill/scratch/atel-sentinel/atel_sentinel/storage/duckdb_store.py#L22-L82)
- 4,734 lines of purposeful Python across 25+ modules
- Triad interface (CLI + Web + Notebook) all sharing the same backend

---

## 🔴 Critical Gaps That Would Cost You the Win

### Gap 1: README Has a Wrong Git Clone URL

```bash
# Line 41 of README.md currently says:
git clone https://github.com/AlexGidiotis/Document-Classifier-LSTM.git atel-sentinel
```

This points to someone else's unrelated LSTM repo. **A judge who tries to clone and run your project will immediately hit a wall.** This is a submission-killing bug.

---

### Gap 2: No Demo Video (The #1 Submission Deliverable)

Your [checklist](file:///Users/adam.hill/scratch/atel-sentinel/docs/HACKATHON_SUBMISSION_CHECKLIST.md#L39) shows the demo video is unchecked. For most hackathons — and especially Devpost — **the video IS the submission**. Many judges watch only the video. You have a solid [3-minute storyboard](file:///Users/adam.hill/scratch/atel-sentinel/docs/HACKATHON_SUBMISSION_CHECKLIST.md#L46-L51) but it needs to be recorded.

---

### Gap 3: Test Coverage Is Minimal (6 Tests for 4,734 LOC)

[`test_dashboard_data.py`](file:///Users/adam.hill/scratch/atel-sentinel/tests/test_dashboard_data.py) has 6 unit tests covering only coordinate parsing, Aitoff projection, and SIMBAD otype mapping. There are **zero tests** for:
- The measurement parser (your most complex regex module — 181 lines)
- The timing signal extractor
- The TNS designation parser
- The ETD residual calculation
- The DuckDB save/query round-trip
- The RSS poller deduplication logic (beyond checking it returns a `set`)

Judges who look at the repo will see a `tests/` directory with a single file. This signals "demo-ware, not production".

---

### Gap 4: The README Is Incomplete for a Hackathon

Missing sections that judges expect:
- **Screenshots / GIFs** of the Reflex dashboard in action
- **Feature matrix** (you mention it at line 39 of the checklist but it's not in the README)
- **Live RSS ingestion** and **`watch` command** are not documented in the CLI section
- No mention of the Reflex web dashboard launch command (`uv run reflex run`)
- No "What makes this different" section aimed at non-astronomers
- The Architecture mermaid diagram is good but the README ends abruptly after the AI Governance section

---

### Gap 5: `atel_sentinel.py` Is a 1,754-Line Monolith

The entire Reflex frontend — state management, all 5 page views, every component, the Aitoff SVG projection, the knowledge graph inspector — is in [a single file](file:///Users/adam.hill/scratch/atel-sentinel/atel_sentinel/atel_sentinel.py). This makes it:
- Hard for judges to navigate
- Fragile to edit
- A signal of "built fast, not built well"

For hackathon judging this is less critical than the README and video, but for "production readiness" scoring it matters.

---

### Gap 6: No Dockerfile or Deployment Story

The checklist mentions Docker/Cloud Run as optional, but having a `Dockerfile` (even a simple one) signals production intent. Judges evaluating "can this actually run somewhere" will notice its absence.

---

## 🟡 Medium-Priority Improvements

| Area | Issue | Impact |
|:---|:---|:---|
| **`streamlit` in dependencies** | [`pyproject.toml` line 31](file:///Users/adam.hill/scratch/atel-sentinel/pyproject.toml#L31) lists `streamlit>=1.62.0` but there is no Streamlit code anywhere. Unnecessary bloat and confusion. | Low but sloppy |
| **`google-adk` in dependencies** | Listed but never imported anywhere in the codebase. Dead dependency. | Same |
| **RSS route not using new `ingest_live_feed`** | [`api/routes.py` line 64](file:///Users/adam.hill/scratch/atel-sentinel/atel_sentinel/api/routes.py#L64) still calls the old `poll_recent_telegrams` directly instead of the new `ingest_live_feed` helper with dedup. | Inconsistency |
| **Knowledge graph is in-memory only** | `graph_builder` in [`graph_store.py`](file:///Users/adam.hill/scratch/atel-sentinel/atel_sentinel/storage/graph_store.py) holds a `nx.DiGraph()` in RAM. Restarting the process loses the graph. The DuckDB `raw_json` column could reconstruct it, but there's no hydration path on startup. | Data loss on restart |
| **No error handling on SIMBAD network calls** | [`simbad_resolver.py`](file:///Users/adam.hill/scratch/atel-sentinel/atel_sentinel/tools/simbad_resolver.py) makes live HTTP calls to CDS. In a demo, if CDS is slow or down, the entire ingestion blocks. | Demo risk |
| **Marimo explorer graph relies on `graph_builder` being populated** | The Marimo app imports `graph_builder` but since Marimo runs as a separate process, the in-memory graph will be empty. The knowledge graph cell will always show "empty". | Feature doesn't work in Marimo |

---

## 🎯 Prioritised Action Plan (Ranked by Impact on Winning)

### Tier 1: Must-Fix Before Submission (< 2 hours)

| # | Action | Why |
|:--|:---|:---|
| **1** | Fix the README clone URL and expand it with screenshots, feature list, all CLI commands (including `--live`, `watch`, `reflex run`), and a "Why This Matters" section for non-astronomers | Judges read the README first |
| **2** | Record the 3-minute demo video following your existing storyboard | The video IS the submission |
| **3** | Remove `streamlit` and `google-adk` from `pyproject.toml` | Clean dependencies signal care |

### Tier 2: High-Impact Polish (2-4 hours)

| # | Action | Why |
|:--|:---|:---|
| **4** | Add 10-15 targeted tests for measurement_parser, timing extraction, TNS parser, and DuckDB round-trip | Demonstrates engineering rigour |
| **5** | Add a simple `Dockerfile` with `uv sync && uv run reflex run` | "Production readiness" scoring |
| **6** | Hydrate the knowledge graph from DuckDB `raw_json` on startup so Marimo and Reflex always have graph data | Fixes a broken feature |

### Tier 3: Nice-to-Have (if time allows)

| # | Action | Why |
|:--|:---|:---|
| **7** | Split `atel_sentinel.py` into `state.py`, `components/`, `pages/` | Cleaner architecture |
| **8** | Add a LICENSE file (you badge MIT but there's no LICENSE file) | Legal completeness |
| **9** | Add a GIF/screenshot to the top of README showing the dashboard | Visual hook for GitHub visitors |

---

## 📊 Competitive Assessment

| Criterion | Current Score | After Tier 1+2 Fixes |
|:---|:---:|:---:|
| **Innovation & Novelty** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| **Technical Depth** | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| **Demo & Presentation** | ⭐⭐ (no video) | ⭐⭐⭐⭐⭐ |
| **Production Readiness** | ⭐⭐⭐ | ⭐⭐⭐⭐ |
| **Documentation** | ⭐⭐⭐ | ⭐⭐⭐⭐ |
| **Code Quality** | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ |

> [!TIP]
> The biggest delta between "good submission" and "winning submission" right now is **the demo video and README polish**. The code and architecture are already strong. The presentation layer is what's holding you back.
