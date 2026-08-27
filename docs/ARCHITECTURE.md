# ATel-Sentinel: Technical Architecture Specification

## 1. Executive Summary

**ATel-Sentinel** is an autonomous background multi-agent system designed for time-domain astrophysics and scientific literature intelligence. It addresses the challenge of unstructured text notices ([The Astronomer's Telegram](https://www.astronomerstelegram.org/)), disjointed astronomical naming catalogs, and the need for longitudinal topic and emerging science discovery.

---

## 2. Core Architecture & Component Interactions

```mermaid
flowchart TB
    subgraph Data Ingestion
        A1[ATel Live RSS Feed] --> B1[Async RSS Poller]
        A2[Historical ATel Archive] --> B2[Batch Ingestion Worker]
        A3[NASA ADS Dataset] --> B3[Literature Ingestion Worker]
    end

    subgraph Agentic Orchestration [Google Ecosystem & Pydantic-AI]
        C1[Agent Controller / Router]
        D1[Primary: Gemini 3.7 Flash]
        D2[Fallback / Local: Ollama Gemma]
        E1[ATel Structured Extractor Agent]
        E2[Emerging Topic Discovery Agent]
    end

    subgraph Domain Tools [Astronomical Verification & Resolvers]
        F1[SIMBAD / CDS Sesame Tool]
        F2[TNS Transient Resolver Tool]
        F3[Astropy SkyCoord & HEALPix Tool]
        F4[UAT Semantic Matcher Tool]
    end

    subgraph Storage Layer
        G1[(DuckDB OLAP & Vector Store)]
        G2[(Neo4j / NetworkX Graph Store)]
    end

    subgraph Application & Delivery
        H1[Streamlit Explorer Dashboard]
        H2[Alert Dispatcher / Webhook]
        H3[FastAPI Query Service]
    end

    B1 --> C1
    B2 --> C1
    B3 --> C1
    C1 --> D1
    C1 -. Fallback .-> D2
    D1 --> E1
    D2 --> E1
    
    E1 <--> F1
    E1 <--> F2
    E1 <--> F3
    E1 <--> F4
    
    E1 --> G1
    E1 --> G2
    
    G1 --> E2
    E2 --> G2
    
    G2 --> H1
    G1 --> H1
    G2 --> H2
    G1 --> H3
```

---

## 3. Detailed Component Breakdown

### 3.1 Model Orchestration & Dual-Routing
- **Primary Model**: `gemini-3.7-flash` via Google GenAI SDK and Pydantic-AI. Handles high-speed, structured extraction with complex nested Pydantic schemas.
- **Local Fallback Model**: `gemma` via Ollama (e.g. `gemma2:9b` / `gemma2:2b` or future versions). Ensures the background agent can run in air-gapped or zero-cost environments on edge Linux servers.
- **Automatic Fallback Circuit**: If the Gemini API reaches rate limits or network dropouts, requests route dynamically to the local Ollama instance with identical schema enforcement.

### 3.2 Astronomical Extraction & Domain Tools
- **`simbad_resolver`**: Uses `astroquery.simbad` to query CDS Sesame, finding all catalog aliases (`M82`, `NGC 3034`, `Cigar Galaxy`), morphological types, and canonical identifiers.
- **`tns_resolver`**: Interrogates the IAU Transient Name Server (TNS) for optical transients and supernovae (e.g. mapping `AT2024abc` $\leftrightarrow$ `SN 2024abc`).
- **`astro_coords`**: Converts sexagesimal strings (`12h 30m 45.2s`, `+01d 23m 45s`) to decimal degrees, computes HEALPix spatial indices (NSIDE=64/128), and calculates angular separation.
- **`uat_matcher`**: Maps document content against the hierarchical **Unified Astronomy Thesaurus (UAT)** (~2,000 concepts).

### 3.3 Emerging Topic Discovery (ETD)
- **Problem**: New phenomena emerge before journal keywords or UAT concepts exist (e.g., Fast Radio Bursts, Kilonovae, Odd Radio Circles).
- **Mechanism**:
  1. Computes dense embeddings ($d=768$) for ingested titles and abstracts.
  2. Calculates the *semantic residual vector* against known UAT concept centroids: $\mathbf{r} = \mathbf{v} - \text{Proj}_{\text{UAT}}(\mathbf{v})$.
  3. Runs streaming **HDBSCAN** density clustering on residuals with a temporal sliding window.
  4. Dispatches cohesive clusters to Gemini/Gemma to synthesize candidate topic names, acronyms, and parent classifications.

### 3.4 Hybrid Storage Engine
- **DuckDB**: Embedded, high-throughput analytical columnar storage for tabular metadata, vector embeddings, and time-series trend analysis.
- **Knowledge Graph (NetworkX / Neo4j)**: Preserves relational topology between:
  - `ATel` $\to$ `[:REPORTS_ON]` $\to$ `AstronomicalSource`
  - `AstronomicalSource` $\to$ `[:HAS_ALIAS]` $\to$ `Alias`
  - `ATel` $\to$ `[:OBSERVED_WITH]` $\to$ `Facility / Instrument`
  - `ATel` $\to$ `[:TAGGED_WITH]` $\to$ `Topic (UAT / Emerging)`
  - `ATel` $\to$ `[:REFERENCES]` $\to$ `Past ATels / NASA ADS Papers`

---

## 4. Deployment Topology on Google Cloud Run

```
                   Internet / Web Users / Alert Hooks
                                   │
                                   ▼
                   ┌───────────────────────────────┐
                   │       Google Cloud Run        │
                   │   Container (Python 3.11)     │
                   │                               │
                   │  ┌─────────────────────────┐  │
                   │  │   Streamlit Web UI      │  │
                   │  │   & FastAPI Endpoints   │  │
                   │  └────────────┬────────────┘  │
                   │               │               │
                   │  ┌────────────▼────────────┐  │
                   │  │  Background RSS Worker  │  │
                   │  │  & Pydantic-AI Engine   │  │
                   │  └────────────┬────────────┘  │
                   │               │               │
                   │  ┌────────────▼────────────┐  │
                   │  │ DuckDB + Graph Storage  │  │
                   │  └─────────────────────────┘  │
                   └───────────────┬───────────────┘
                                   │ Calls
                                   ▼
                   ┌───────────────────────────────┐
                   │    Google Gemini 3.7 Flash    │
                   │   & CDS / SIMBAD / TNS APIs   │
                   └───────────────────────────────┘
```
