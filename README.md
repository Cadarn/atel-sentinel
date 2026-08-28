# 🌌 ATel-Sentinel: Autonomous Astronomy Agent for Real-Time Transients & Literature Intelligence

[![Python 3.14](https://img.shields.io/badge/python-3.14%2B-blue.svg)](https://www.python.org/downloads/)
[![uv](https://img.shields.io/badge/package%20manager-uv-green.svg)](https://github.com/astral-sh/uv)
[![Pydantic-AI](https://img.shields.io/badge/pydantic--ai-v2.35.1-purple.svg)](https://github.com/pydantic/pydantic-ai)
[![LanceDB](https://img.shields.io/badge/vector%20db-LanceDB-orange.svg)](https://lancedb.com/)
[![Memgraph](https://img.shields.io/badge/graph%20db-Memgraph-brightgreen.svg)](https://memgraph.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> **All Things Agentic Hackathon Submission | Track: The Taskmaster**  
> *An autonomous neuro-symbolic agent platform that monitors real-time astronomical transient announcements (Astronomer's Telegrams / GCNs / NASA ADS), resolves celestial entities and multi-catalog aliases, extracts standardized photometry and timing signals with zero-hallucination physics tools, and discovers emerging astrophysics phenomena via unsupervised semantic residual clustering.*

---

## 🌟 Why ATel-Sentinel?

In time-domain astrophysics, **speed and precision mean the difference between observing an unprecedented transient or missing it forever**. 

Every day, human astronomers and automated sky surveys publish hundreds of unstructured bulletins across the **Astronomer's Telegram (ATel)**, **GCN Circulars**, and preprints. Professional astronomers suffer from **severe alert fatigue**:
1. **Unstructured free-text**: Notices describe disparate photometric filters, timing periodicities, and survey-specific source designations without standard schemas.
2. **LLM Hallucinations in Physics**: Generic LLMs hallucinate coordinate conversions, round critical microsecond pulsar timing periods, and invent false spectral units.
3. **Delayed Taxonomy Updates**: Novel phenomena (e.g., *Fast Blue Optical Transients (FBOTs)*, *Odd Radio Circles (ORCs)*) emerge months or years before formal keyword classification systems (like the Unified Astronomy Thesaurus) establish dedicated tags.

**ATel-Sentinel** solves this with a **Governed, Neuro-Symbolic Agent Architecture**:
- **Semantic Understanding**: Google Gemini 3.7 Flash & local Gemma 4 for language comprehension.
- **Conversational Intelligence**: **Google ADK v2 & Gemini 3.7** interactive conversational agent with safe sandboxed Python scripting (**Code-as-Action / Pydantic Monty pattern**) to chain multi-step domain tools with 70%+ lower token overhead.
- **Generative Declarative UI**: Dynamic Prefab-style widget rendering in Reflex based on user query intent (transient cards, spatial sky maps, pulsar timing telemetry, and multi-catalog comparison matrices).
- **Symbolic & Physical Determinism**: Strict Astropy tool delegation for unit math, sexagesimal coordinate parsing, and Planck18 cosmology.
- **Dual Embedded Storage**: **DuckDB** for SQL analytical queries & **LanceDB** for dense vector semantic search and residual embeddings.
- **Knowledge Graph Streaming**: **Memgraph** for in-memory streaming Cypher graph traversals and visual exploration in Memgraph Lab.

---

## 🏗️ Architecture & System Dataflow

```mermaid
graph TD
    subgraph Data Ingestion & Watching
        LIVE[📡 Live ATel RSS Stream]
        HIST[📂 Historical ATel Archive]
    end

    subgraph Autonomous Agent Reasoning
        EXTRACT[🤖 Pydantic-AI Extractor Agent<br/>Gemini 3.7 Flash / Gemma 4]
        TOOLS[🛡️ Deterministic Astropy & SIMBAD Tools<br/>• SkyCoord Deg & HEALPix<br/>• Planck18 Cosmology L = 4π d_L² F<br/>• Dimensional Unit Conversion]
        ETD[🔬 Emerging Topic Discovery<br/>Semantic Residual Clustering]
    end

    subgraph Hybrid Persistence Engine
        DUCK[(🦆 DuckDB: OLAP, Photometry & Timing Tables)]
        LANCE[(⚡ LanceDB: Embedded Vector Store & Residuals)]
        MEMGRAPH[(🕸️ Memgraph: In-Memory Cypher Knowledge Graph)]
    end

    subgraph Triad User Interfaces
        CLI[🖥️ Typer CLI Interface]
        REFLEX[🌐 Reflex Full-Stack Web App]
        MARIMO[📓 Marimo Scientific Explorer]
        LAB[📊 Memgraph Lab Visualizer :3000]
    end

    LIVE --> EXTRACT
    HIST --> EXTRACT
    EXTRACT <--> TOOLS
    EXTRACT --> DUCK
    EXTRACT --> LANCE
    EXTRACT --> MEMGRAPH
    DUCK & LANCE --> ETD
    ETD --> MEMGRAPH

    DUCK & LANCE <--> CLI
    DUCK & LANCE <--> REFLEX
    DUCK & LANCE <--> MARIMO
    MEMGRAPH <--> LAB
```

---

## 🚀 Quickstart with `uv`

### 1. Installation & Environment Synchronization
```bash
# Clone the repository
git clone https://github.com/astronomy-agents/atel-sentinel.git
cd atel-sentinel

# Synchronize virtual environment with Python >= 3.14
uv sync
```

### 2. Configure Environment Secrets
Create `.env` based on `.env.example`:
```bash
cp .env.example .env
# Optional: Set GEMINI_API_KEY for cloud reasoning or use local Ollama Gemma 4 (default: gemma4:e2b-mlx)
```

### 3. (Optional) Launch Memgraph Platform with Docker Compose
To enable the live in-memory Cypher graph visualizer:
```bash
docker compose up -d
# Memgraph Bolt runs on port 7687, Memgraph Lab Web UI on http://localhost:3000
```

---

## 🖥️ Typer CLI Usage

The `atel-sentinel` CLI provides full headless automation:

```bash
# 1. Batch ingest benchmark telegrams into DuckDB, LanceDB & Knowledge Graph
uv run atel-sentinel ingest --limit 5

# 2. Ingest live from the real-time ATel RSS feed
uv run atel-sentinel ingest --live --limit 10

# 3. Start 24/7 background feed watcher daemon
uv run atel-sentinel watch --interval 300

# 4. Dense vector semantic search via LanceDB
uv run atel-sentinel search "fast evolving blue optical transient in spiral galaxy"

# 5. Discover emerging astrophysics concepts (e.g. FBOTs) via semantic residual clustering
uv run atel-sentinel discover --threshold 0.35

# 6. Evaluate multi-parameter pulsar spin & flux alert rules
uv run atel-sentinel alert --max-v-mag 15.0 --min-mcrab 100.0

# 7. Perform celestial spatial cone searches
uv run atel-sentinel cone --ra 210.91 --dec 54.31 --radius 30

# 8. Export or execute Cypher statements against Memgraph
uv run atel-sentinel cypher --export

# 9. Launch the Reflex full-stack web dashboard
uv run atel-sentinel web

# 10. Launch the interactive Marimo Scientific Explorer notebook
uv run atel-sentinel marimo --port 2718
```

---

## 🛡️ AI Governance & Anti-Hallucination Physics

All astronomical units, timing derivatives, and cosmological calculations are strictly offloaded to **Astropy**:
- **Astropy Units (`astropy.units`)**: 100% deterministic dimensional math ($1284\text{ MHz} \to 1.284\text{ GHz}$, $12.4\text{ Jy} \to 12,400\text{ mJy}$).
- **Astropy Coordinates (`astropy.coordinates.SkyCoord`)**: Sexagesimal string conversion to ICRS decimal degrees and HEALPix $NSIDE=64$ spatial indexing.
- **Planck18 Cosmology (`astropy.cosmology.Planck18`)**: Exact cosmological luminosity calculations ($L = 4\pi d_L^2 F$).
- **SIMBAD / CDS Multi-Tier Cache**: Resolves 10+ catalog aliases per source into canonical identifier nodes.

---

## 🧪 Running the Test Suite

```bash
uv run python -m unittest discover tests -v
```

All 22 unit tests validate coordinate parsing, regex measurement extraction, LanceDB vector storage, and Memgraph Cypher export.

---

## 📄 License

MIT License. Copyright (c) 2026 ATel-Sentinel Contributors.
