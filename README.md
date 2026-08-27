# 🌌 ATel-Sentinel: Autonomous Astronomy Agent for Real-Time Transients & Literature Intelligence

[![Python 3.14](https://img.shields.io/badge/python-3.14%2B-blue.svg)](https://www.python.org/downloads/)
[![uv](https://img.shields.io/badge/package%20manager-uv-green.svg)](https://github.com/astral-sh/uv)
[![Pydantic-AI](https://img.shields.io/badge/pydantic--ai-v2.35.1-purple.svg)](https://github.com/pydantic/pydantic-ai)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> **All Things Agentic Hackathon Submission | Track: The Taskmaster**  
> *An autonomous neuro-symbolic agent platform that monitors real-time astronomical transient announcements (Astronomer's Telegrams / GCNs / NASA ADS), resolves celestial entities and multi-catalog aliases, extracts standardized photometry and timing signals with zero-hallucination physics tools, and discovers emerging astrophysics phenomena via unsupervised semantic residual clustering.*

---

## 🏗️ Architecture & Core Components

ATel-Sentinel is built on a **Triad Interface** powered by a central **FastAPI Gateway** and **DuckDB OLAP Engine**:

```mermaid
graph TD
    subgraph Ingestion & Processing
        STREAM[Live ATel RSS & ADS Archive] --> API[FastAPI Backend Gateway]
        API --> AGENT[Pydantic-AI Extractor<br/>Gemini 3.7 Flash / Gemma 4]
        AGENT --> TOOLS[Astropy & SIMBAD Tool Suite]
        AGENT --> DUCK[(DuckDB Store)]
        AGENT --> GRAPH[(NetworkX Knowledge Graph)]
    end

    subgraph User & System Interfaces
        API <--> CLI[🖥️ Typer CLI Interface]
        API <--> REFLEX[🌐 Reflex Full-Stack Web App]
        DUCK <--> MARIMO[📓 Marimo Scientific Explorer]
    end
```

---

## 🚀 Quickstart with `uv`

### 1. Installation & Environment Synchronization
```bash
# Clone the repository
git clone https://github.com/AlexGidiotis/Document-Classifier-LSTM.git atel-sentinel
cd atel-sentinel

# Synchronize virtual environment with Python >= 3.14
uv sync
```

### 2. Configure Environment Secrets
Create `.env` based on `.env.example`:
```bash
cp .env.example .env
# Set GEMINI_API_KEY for cloud reasoning or use local Ollama Gemma 4 (default: gemma4:e2b-mlx)
```

---

## 🖥️ Typer CLI Usage

The `atel-sentinel` command provides full headless automation:

```bash
# Ingest and extract benchmark or live telegrams
uv run atel-sentinel ingest --limit 5

# Discover emerging astrophysics concepts (e.g. FBOTs)
uv run atel-sentinel discover --threshold 0.35

# Evaluate multi-parameter pulsar spin & flux alert rules
uv run atel-sentinel alert --max-v-mag 15.0 --min-mcrab 100.0

# Perform celestial spatial cone searches
uv run atel-sentinel cone --ra 210.91 --dec 54.31 --radius 30

# Launch the FastAPI REST & WebSocket server
uv run atel-sentinel serve --port 8000

# Launch the interactive Marimo Scientific Explorer
uv run atel-sentinel marimo --port 2718
```

---

## 🛡️ AI Governance & Anti-Hallucination Physics

All astronomical units, timing derivatives, and cosmological calculations are offloaded to **Astropy**:
- **Astropy Units (`astropy.units`)**: 100% deterministic dimensional math ($1284\text{ MHz} \to 1.284\text{ GHz}$, $12.4\text{ Jy} \to 12,400\text{ mJy}$).
- **Astropy Coordinates (`astropy.coordinates.SkyCoord`)**: Sexagesimal string conversion to ICRS decimal degrees and HEALPix $NSIDE=64$ indexing.
- **Planck18 Cosmology (`astropy.cosmology.Planck18`)**: Exact cosmological luminosity calculations ($L = 4\pi d_L^2 F$).
- **SIMBAD / CDS Multi-Tier Cache**: Resolves 10+ catalog aliases per source into canonical identifier nodes.
