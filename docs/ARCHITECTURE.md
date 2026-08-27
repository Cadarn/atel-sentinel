# ATel-Sentinel: Technical Architecture Specification

---

## 1. System Overview & The Triad Interface

ATel-Sentinel employs a decoupled, multi-interface architecture where a single **FastAPI Service Gateway** manages the central connection pool and WebSocket streaming, while users and services interact via their preferred interface:

```mermaid
graph TD
    subgraph Data Ingestion
        LIVE[Live ATel RSS Stream]
        ADS[NASA ADS Archive]
        BENCH[Benchmark Samples]
    end

    subgraph Core Agent Engine
        EXTRACT[Pydantic-AI Extractor<br/>Gemini 3.7 Flash / Gemma 4]
        ASTRO[Astropy & SIMBAD Tool Suite]
        ETD[Emerging Topic Discovery Engine]
    end

    subgraph Gateway & Persistence
        API[FastAPI Backend Gateway<br/>REST & WebSockets]
        DUCK[(DuckDB Analytical Store)]
        GRAPH[(NetworkX Knowledge Graph)]
    end

    subgraph Triad Interfaces
        CLI[🖥️ Typer CLI Interface]
        REFLEX[🌐 Reflex Full-Stack Web App]
        MARIMO[📓 Marimo Scientific Explorer]
    end

    LIVE --> API
    ADS --> API
    BENCH --> API
    API --> EXTRACT
    EXTRACT --> ASTRO
    EXTRACT --> DUCK
    EXTRACT --> GRAPH
    DUCK --> ETD
    ETD --> GRAPH

    API <-->|HTTP / Subcommands| CLI
    API <-->|WebSockets & REST| REFLEX
    DUCK <-->|Read-Only Queries| MARIMO
```

---

## 2. AI Governance & Neuro-Symbolic Extraction Pipeline

To eliminate hallucinations in scientific literature parsing, all physical quantities and catalog lookups are delegated to **deterministic Astropy and CDS tools**:

```mermaid
sequenceDiagram
    participant Doc as Unstructured ATel Text
    participant Agent as Pydantic-AI Extractor (Gemini 3.7 Flash / Gemma 4)
    participant Astropy as Astropy & SIMBAD Tool Suite
    participant Store as DuckDB & Knowledge Graph

    Doc->>Agent: "Detected 12.4 Jy at 1284 MHz, P=3.61ms, z=0.005"
    Agent->>Astropy: tool_convert_units(1284, "MHz", "GHz")
    Astropy-->>Agent: 1.284 GHz
    Agent->>Astropy: tool_standardize_timing(3.61, "ms")
    Astropy-->>Agent: {period_s: 0.00361, freq_hz: 277.0}
    Agent->>Astropy: tool_calculate_luminosity(1e-11, 0.005)
    Astropy-->>Agent: {d_L: 22.24 Mpc, L: 5.918e+41 erg/s}
    Agent->>Astropy: tool_resolve_source_aliases("M101")
    Astropy-->>Agent: Canonical 'M 101' + 24 catalog aliases
    Agent->>Store: Persist Governed Schema & Update Graph
```

---

## 3. Emerging Topic Discovery (ETD) Engine

The ETD engine detects new astrophysics phenomena before standard taxonomies establish formal keywords:

```mermaid
graph LR
    subgraph 1. Semantic Projection
        V[Doc Embedding v] --> PROJ[UAT Subspace Proj_UAT]
        UAT[UAT Centroids c_k] --> PROJ
    end

    subgraph 2. Residual Divergence
        PROJ --> RES["Residual: r = v - Proj_UAT"]
        RES --> NOV[Novelty Score S_novel]
    end

    subgraph 3. Density Clustering
        NOV -->|S_novel >= 0.35| CLUST[Cosine Agglomerative Clustering]
    end

    subgraph 4. Concept Synthesis
        CLUST -->|Cluster Size N >= 2| SYNTH[Concept Synthesizer Agent<br/>Gemini 3.7 Flash / Gemma 4]
        SYNTH --> NEW_TOPIC[💡 New Concept: FBOTs / ORCs]
    end

    NEW_TOPIC --> GRAPH_NODE[(Knowledge Graph Node)]
```

---

## 4. Multi-Service DuckDB Concurrency Strategy

```mermaid
graph TD
    subgraph Master Writer Process
        FASTAPI[FastAPI Service Daemon]
        DUCK_RW[(DuckDB Read-Write Connection Pool)]
        FASTAPI --> DUCK_RW
    end

    subgraph External Clients
        CLI_CLIENT[Typer CLI / Cron Ingestion] -->|HTTP POST| FASTAPI
        REFLEX_CLIENT[Reflex Web Frontend] -->|WebSocket Stream| FASTAPI
    end

    subgraph Analytical Readers
        MARIMO_APP[Marimo Scientific Notebook] -.->|Read-Only Connection| DUCK_RW
    end
```
