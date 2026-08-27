# ATel-Sentinel: Autonomous Astronomy Agent & Transient Knowledge Graph

[![All Things Agentic Hackathon](https://img.shields.io/badge/Hackathon-All%20Things%20Agentic-4285F4?logo=google)](https://allthingsagentichackathon.devpost.com/)
[![Track](https://img.shields.io/badge/Track-The%20Taskmaster-34A853)](#)
[![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python)](https://python.org)
[![Env Manager](https://img.shields.io/badge/UV-Package%20Manager-DE5FE9)](https://docs.astral.sh/uv/)
[![Models](https://img.shields.io/badge/Models-Gemini%203.7%20Flash%20%7C%20Ollama%20Gemma%204-EA4335?logo=google)](https://ai.google.dev/)
[![Framework](https://img.shields.io/badge/Framework-Pydantic--AI%20%2B%20Google%20ADK-9C27B0)](#)

> **Autonomous multi-agent system for real-time astronomical transient intelligence, scientific literature classification, and knowledge graph construction.**

---

## 🌌 Overview

Modern time-domain astrophysics produces rapid, unstandardized text announcements via [The Astronomer's Telegram (ATel)](https://www.astronomerstelegram.org/) and millions of academic papers across the NASA ADS system. Astronomers face severe alert fatigue and fragmented naming conventions across observatories.

**ATel-Sentinel** acts as an autonomous background agent that:
1. **Monitors & Ingests**: Continuously polls the live ATel RSS feed and historical astronomical literature in the background without user hand-holding (*The Taskmaster* track).
2. **Extracts & Resolves**: Extracts celestial coordinates (RA/Dec), observational bands, flux limits, and telescope instruments, resolving multi-catalog source aliases (`SN 2023ixf` $\leftrightarrow$ `ZTF23aabslsp` $\leftrightarrow$ `Gaia23bip` $\leftrightarrow$ `M101`) via live SIMBAD and TNS tool-calling.
3. **Discovers Emerging Topics**: Classifies abstracts against the **Unified Astronomy Thesaurus (UAT)** while using semantic residual clustering to detect emerging phenomena before formal ontology updates.
4. **Constructs Real-Time Knowledge Graph**: Links transients, sources, follow-up observations, and academic citations into a navigable graph stored in DuckDB and NetworkX.
5. **Dual-Tier Interactive Presentation**:
   - **Reflex Full-Stack Dashboard**: Production-grade Next.js/React web app with live bi-directional WebSocket alerts.
   - **Marimo Scientific Workbench**: Reactive Python notebook-app for all-sky Mollweide projections, reproducible data science, and interactive DuckDB SQL cone searches.

---

## 🏗️ System Architecture

```mermaid
graph TD
    subgraph Ingestion Layer [Asynchronous Background Ingestion]
        RSS[ATel Live RSS Feed<br/>Poller & Scraper]
        ADS[NASA ADS Archive<br/>Abstracts & Citations]
    end

    subgraph Agentic Intelligence Layer [Pydantic-AI + Google Ecosystem]
        ROUTER{Model Selector & Fallback Router}
        GEMINI[Primary: Gemini 3.7 Flash<br/>Cloud Structured Agent]
        OLLAMA[Fallback / Local: Ollama Gemma 4<br/>Self-Hosted Edge Agent: gemma4:12b-mlx]
        
        EXTRACTOR[ATel Extraction Agent<br/>Pydantic-AI Validated Schema]
        TREND_AGENT[Emerging Topic Discovery Agent<br/>Semantic Residual Clustering]
    end

    subgraph Astronomical Tooling Layer [Domain Verification & Catalogs]
        SIMBAD_TOOL[SIMBAD / CDS Resolver<br/>Canonical ID & Catalog Aliases]
        TNS_TOOL[TNS & Transient Resolver<br/>Supernovae, FRBs, High-Energy Sources]
        COORD_TOOL[Astropy SkyCoord Validator<br/>Sexagesimal to Deg & HEALPix NSIDE=64]
        UAT_TOOL[UAT Thesaurus Matcher<br/>Hierarchical Multi-Label Taxonomy]
    end

    subgraph Storage & Knowledge Graph
        DUCK[(DuckDB Analytics Engine)<br/>Vector Embeddings & Spatial Cone Search]
        GRAPH[(Knowledge Graph Engine)<br/>ATels ↔ Sources ↔ Facilities ↔ Citations]
    end

    subgraph Dual-Tier Presentation Layer
        REFLEX[Reflex Full-Stack Web App<br/>• Live WebSocket Feed • Dark Theme Ticker]
        MARIMO[Marimo Scientific Workbench<br/>• Mollweide Sky Map • Reactive DuckDB SQL]
    end

    RSS --> ROUTER
    ADS --> ROUTER
    ROUTER --> GEMINI
    ROUTER --> OLLAMA
    GEMINI --> EXTRACTOR
    OLLAMA --> EXTRACTOR
    EXTRACTOR <--> SIMBAD_TOOL
    EXTRACTOR <--> TNS_TOOL
    EXTRACTOR <--> COORD_TOOL
    EXTRACTOR <--> UAT_TOOL
    EXTRACTOR --> DUCK
    EXTRACTOR --> GRAPH
    DUCK --> TREND_AGENT
    TREND_AGENT --> GRAPH
    GRAPH --> REFLEX
    DUCK --> REFLEX
    GRAPH --> MARIMO
    DUCK --> MARIMO
```

---

## 🚀 Key Features

- **Autonomous Background Worker**: Runs asynchronously without user intervention (Devpost *The Taskmaster* track).
- **Dual-Model Resilience**: Primary cloud inference via **Gemini 3.7 Flash** (sub-second structured output) with seamless local fallback to **Ollama Gemma 4** (`gemma4:12b-mlx`).
- **Validated Astronomical Schemas**: Enforced with **Pydantic-AI v2.35+** for coordinates (RA/Dec), error circles, flux values, photometric filters, and instruments.
- **Scientific Entity Resolution**: Auto-merges disparate telescope designations into canonical SIMBAD/TNS entities with pipe-separated alias indexing.
- **Novel Topic Detection**: Unsupervised semantic residual clustering to detect newly emerging astrophysics topics (e.g. Fast Radio Bursts, Kilonovae, Fast Blue Optical Transients).
- **Unified Logging**: Built with **Loguru** for structured, traceable diagnostic logging across the entire pipeline.
- **One-Click Cloud Run Ready**: Containerized for deployment to Google Cloud Run.

---

## 📦 Project Structure

```
atel-sentinel/
├── atel_sentinel/
│   ├── config.py             # Settings (Gemini 3.7 Flash, Ollama Gemma 4, DuckDB paths)
│   ├── models/               # Strict Pydantic-AI data schemas
│   │   ├── atel.py           # ATel document & extraction output models
│   │   ├── coordinate.py     # Celestial coordinates & HEALPix NSIDE=64 indexing
│   │   ├── source.py         # Transients, multi-catalog aliases, host galaxies
│   │   ├── observation.py    # Facilities, instruments, filter bands, photometry
│   │   └── topic.py          # Unified Astronomy Thesaurus (UAT) & emerging topics
│   ├── tools/                # Specialized astronomical domain tools
│   │   ├── simbad_resolver.py# Live CDS/SIMBAD alias & morphology resolver
│   │   ├── tns_resolver.py   # TNS, FRBs, High-Energy Microquasars, GRBs
│   │   ├── astro_coords.py   # Astropy SkyCoord validation & angular separation
│   │   └── uat_matcher.py    # Canonical UAT concept taxonomy matcher
│   ├── agents/               # Pydantic-AI agent definitions
│   │   └── extractor.py      # Primary extraction agent (Gemini 3.7 Flash + Gemma 4)
│   ├── storage/              # Hybrid storage layer
│   │   ├── duckdb_store.py   # DuckDB OLAP & spatial cone search engine
│   │   └── graph_store.py    # NetworkX multi-relational Knowledge Graph builder
│   └── ingest/               # Ingestion engines
│       ├── rss_poller.py     # Async live ATel RSS stream monitor
│       └── sample_loader.py  # Benchmark transient dataset (SN 2023ixf, FRBs, MAXI J1820)
├── marimo_app/               # Marimo Scientific Workbench App
│   └── explorer.py           # Reactive all-sky Mollweide map & DuckDB cone search
├── docs/                     # Documentation & Hackathon Assets
│   ├── ARCHITECTURE.md       # Technical specification & component flows
│   └── HACKATHON_SUBMISSION_CHECKLIST.md # Submission checklist & sprint plan
├── main.py                   # End-to-end pipeline test runner
├── pyproject.toml            # Project dependencies managed by UV
├── uv.lock                   # Deterministic lockfile
├── .env.example              # Environment variable template
└── README.md
```

---

## 🛠️ Quickstart with `uv`

### 1. Clone & Sync Environment
```bash
git clone https://github.com/<your-username>/atel-sentinel.git
cd atel-sentinel

# Sync all dependencies automatically on Python 3.14
uv sync
```

### 2. Configure Environment Variables
```bash
cp .env.example .env
# Edit .env and set your Gemini API key (optional if using local Ollama Gemma 4):
# GEMINI_API_KEY="your-google-gemini-api-key"
# PRIMARY_MODEL="gemini-3.7-flash"
# OLLAMA_HOST="http://localhost:11434"
# OLLAMA_MODEL="gemma4:12b-mlx"
```

### 3. Run Pipeline Test
```bash
uv run python main.py
```

### 4. Launch the Marimo Scientific Explorer
```bash
uv run marimo run marimo_app/explorer.py
```

---

## 👥 Hackathon Submission Details

- **Hackathon**: [All Things Agentic Hackathon](https://allthingsagentichackathon.devpost.com/)
- **Track**: *The Taskmaster*
- **Primary AI Models**: Google Gemini 3.7 Flash, Ollama Gemma 4 (`gemma4:12b-mlx`)
- **Deployment Platform**: Google Cloud Run
