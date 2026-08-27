# ATel-Sentinel: Autonomous Astronomy Agent & Transient Knowledge Graph

[![All Things Agentic Hackathon](https://img.shields.io/badge/Hackathon-All%20Things%20Agentic-4285F4?logo=google)](https://allthingsagentichackathon.devpost.com/)
[![Track](https://img.shields.io/badge/Track-The%20Taskmaster-34A853)](#)
[![Model](https://img.shields.io/badge/Models-Gemini%203.7%20Flash%20%7C%20Ollama%20Gemma-EA4335?logo=google)](https://ai.google.dev/)
[![Framework](https://img.shields.io/badge/Framework-Pydantic--AI%20%2B%20ADK-9C27B0)](#)

> **Autonomous multi-agent system for real-time astronomical transient intelligence, scientific literature classification, and knowledge graph construction.**

---

## 🌌 Overview

Modern time-domain astrophysics produces rapid, unstandardized text announcements via [The Astronomer's Telegram (ATel)](https://www.astronomerstelegram.org/) and millions of academic papers across the NASA ADS system. Astronomers face severe alert fatigue and fragmented naming conventions across observatories.

**ATel-Sentinel** acts as an autonomous background agent that:
1. **Monitors & Ingests**: Continuously polls the live ATel RSS feed and historical astronomical literature in the background.
2. **Extracts & Resolves**: Extracts celestial coordinates, observational bands, flux limits, and telescope instruments, resolving multi-catalog source aliases (`SN 2023ixf` $\leftrightarrow$ `ZTF23aabslsp` $\leftrightarrow$ `Gaia23bip`) via live SIMBAD and TNS tool-calling.
3. **Discovers Emerging Topics**: Classifies abstracts against the **Unified Astronomy Thesaurus (UAT)** while using semantic residual clustering to detect emerging phenomena before formal ontology updates.
4. **Constructs Real-Time Knowledge Graph**: Links transients, sources, follow-up observations, and academic citations into a navigable graph.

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
        OLLAMA[Fallback / Local: Ollama Gemma<br/>Self-Hosted Edge Agent]
        
        EXTRACTOR[ATel Extraction Agent<br/>Pydantic Validated JSON Schema]
        TREND_AGENT[Emerging Topic Discovery Agent<br/>Semantic Residual Clustering]
    end

    subgraph Astronomical Tooling Layer [Specialized Astropy & Catalogs]
        SIMBAD_TOOL[SIMBAD / CDS Sesame Resolver<br/>Canonical ID & Aliases]
        TNS_TOOL[TNS Resolver Tool<br/>Supernova & Transient Registry]
        COORD_TOOL[Astropy SkyCoord Validator<br/>Sexagesimal to Deg & HEALPix]
        UAT_TOOL[UAT Thesaurus Matcher<br/>Hierarchical Multi-Label]
    end

    subgraph Storage & Knowledge Graph
        DUCK[(DuckDB OLAP Engine)<br/>Vector Embeddings & Time-Series]
        GRAPH[(Knowledge Graph Engine)<br/>ATels ↔ Sources ↔ Facilities ↔ Topics]
    end

    subgraph User Experience & Alerts
        UI[Streamlit Explorer UI<br/>• Live Tagger • Sky Map • Graph Viewer]
        WEBHOOK[Alert Dispatcher<br/>Discord / Webhook / Slack]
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
    GRAPH --> UI
    DUCK --> UI
    EXTRACTOR --> WEBHOOK
```

---

## 🚀 Key Features

- **Autonomous Background Worker**: Runs asynchronously without user hand-holding (Devpost *The Taskmaster* track).
- **Dual-Model Resilience**: Primary inference via **Gemini 3.7 Flash** (ultra-fast, cost-effective structured output) with seamless local fallback to **Ollama Gemma**.
- **Validated Astronomical Schemas**: Pydantic-AI enforced schemas for coordinates (RA/Dec), error circles, flux values, photometric filters, and instruments.
- **Scientific Entity Resolution**: Auto-merges disparate telescope designations into canonical SIMBAD/TNS entities.
- **Novel Topic Detection**: Unsupervised semantic residual clustering to detect newly emerging astrophysics topics (e.g. Fast Radio Bursts, Kilonovae, Fast Blue Optical Transients).
- **One-Click Cloud Run Ready**: Containerized for instant deployment to Google Cloud Run.

---

## 📦 Project Structure

```
atel-sentinel/
├── atel_sentinel/
│   ├── __init__.py
│   ├── config.py             # Settings (Gemini 3.7 Flash, Ollama, API keys)
│   ├── models/               # Pydantic data schemas
│   │   ├── atel.py           # ATel document model & extraction output
│   │   ├── source.py         # Astronomical source & alias model
│   │   └── topic.py          # UAT & emerging topic model
│   ├── agents/               # Pydantic-AI agent definitions
│   │   ├── extractor.py      # Structured extraction & entity parsing agent
│   │   └── trend_agent.py    # Emerging topic discovery agent
│   ├── tools/                # Specialized domain tools
│   │   ├── simbad_resolver.py# SIMBAD/CDS Sesame client
│   │   ├── tns_resolver.py   # Transient Name Server client
│   │   └── astro_coords.py   # Astropy coordinate parsing & validation
│   ├── ingest/               # Data ingestion modules
│   │   ├── rss_poller.py     # Live ATel feed poller
│   │   └── sample_loader.py  # Historical test dataset loader
│   └── storage/              # Storage engines
│       ├── duckdb_store.py   # DuckDB tabular/vector persistence
│       └── graph_store.py    # Knowledge graph builder
├── frontend/                 # Interactive Streamlit dashboard
│   └── app.py
├── docs/                     # Documentation & submission assets
│   ├── ARCHITECTURE.md
│   ├── ARCHITECTURE_DIAGRAM.md
│   └── HACKATHON_SUBMISSION_CHECKLIST.md
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

---

## 🛠️ Quickstart

### 1. Clone & Install Dependencies
```bash
git clone https://github.com/<your-username>/atel-sentinel.git
cd atel-sentinel
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables
```bash
cp .env.example .env
# Edit .env and set:
# GEMINI_API_KEY="your-google-gemini-api-key"
# OLLAMA_HOST="http://localhost:11434"
```

### 3. Run Locally with Docker Compose
```bash
docker-compose up --build
```
Open [http://localhost:8501](http://localhost:8501) to access the interactive explorer UI.

---

## 👥 Hackathon Submission Details

- **Hackathon**: [All Things Agentic Hackathon](https://allthingsagentichackathon.devpost.com/)
- **Track**: *The Taskmaster*
- **Primary AI Models**: Google Gemini 3.7 Flash, Ollama Gemma
- **Deployment Platform**: Google Cloud Run
