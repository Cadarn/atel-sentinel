# ATel-Sentinel: Technical Architecture Specification

---

## 1. System Overview & The Triad Interface

ATel-Sentinel employs a decoupled, multi-interface architecture where a single **FastAPI Service Gateway** manages real-time ingestion, vector embeddings, and streaming updates, while users and services interact via their preferred interface:

```mermaid
graph TD
    subgraph Data Ingestion
        LIVE[📡 Live ATel RSS Stream]
        ADS[📚 NASA ADS Archive]
        BENCH[📂 Benchmark Samples]
    end

    subgraph Core Agent Engine
        EXTRACT[🤖 Pydantic-AI Extractor<br/>Gemini 3.7 Flash / Gemma 4]
        ASTRO[🛡️ Astropy & SIMBAD Tool Suite]
        ETD[🔬 Emerging Topic Discovery Engine]
    end

    subgraph Unified Storage Layer
        API[⚡ FastAPI Backend Gateway<br/>REST & WebSockets]
        DUCK[(🦆 DuckDB: OLAP, Photometry & Timing)]
        LANCE[(⚡ LanceDB: Embedded Vector Store & Residuals)]
        MEMGRAPH[(🕸️ Memgraph: In-Memory Knowledge Graph & Cypher)]
    end

    subgraph User Interfaces
        CLI[🖥️ Typer CLI Interface]
        REFLEX[🌐 Reflex Full-Stack Web App]
        MARIMO[📓 Marimo Scientific Explorer]
        LAB[📊 Memgraph Lab Visualizer :3000]
    end

    LIVE --> API
    ADS --> API
    BENCH --> API
    API --> EXTRACT
    EXTRACT --> ASTRO
    EXTRACT --> DUCK
    EXTRACT --> LANCE
    EXTRACT --> MEMGRAPH
    DUCK & LANCE --> ETD
    ETD --> MEMGRAPH

    API <-->|HTTP / Subcommands| CLI
    API <-->|WebSockets & REST| REFLEX
    DUCK & LANCE <-->|Read-Only Queries| MARIMO
    MEMGRAPH <-->|Bolt Protocol / Cypher| LAB
```

---

## 2. AI Governance & Neuro-Symbolic Extraction Pipeline

To eliminate hallucinations in scientific literature parsing, all physical quantities and catalog lookups are delegated to **deterministic Astropy and CDS tools**:

```mermaid
sequenceDiagram
    participant Doc as Unstructured ATel Text
    participant Agent as Pydantic-AI Extractor (Gemini 3.7 Flash / Gemma 4)
    participant Astropy as Astropy & SIMBAD Tool Suite
    participant Lance as LanceDB (Vector Store)
    participant Duck as DuckDB & Memgraph (OLAP & Graph)

    Doc->>Agent: "Detected 12.4 Jy at 1284 MHz, P=3.61ms, z=0.005"
    Agent->>Astropy: tool_convert_units(1284, "MHz", "GHz")
    Astropy-->>Agent: 1.284 GHz
    Agent->>Astropy: tool_standardize_timing(3.61, "ms")
    Astropy-->>Agent: {period_s: 0.00361, freq_hz: 277.0}
    Agent->>Astropy: tool_calculate_luminosity(1e-11, 0.005)
    Astropy-->>Agent: {d_L: 22.24 Mpc, L: 5.918e+41 erg/s}
    Agent->>Astropy: tool_resolve_source_aliases("M101")
    Astropy-->>Agent: Canonical 'M 101' + 24 catalog aliases
    Agent->>Duck: Insert structured SQL tables & Cypher graph nodes
    Agent->>Lance: Store 768-dim dense embedding vector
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
        RES --> LANCE_STORE[(LanceDB Residuals Table)]
    end

    subgraph 3. Density Clustering
        NOV -->|S_novel >= 0.35| CLUST[Cosine Agglomerative Clustering]
    end

    subgraph 4. Concept Synthesis
        CLUST -->|Cluster Size N >= 2| SYNTH[Concept Synthesizer Agent<br/>Gemini 3.7 Flash / Gemma 4]
        SYNTH --> NEW_TOPIC[💡 New Concept: FBOTs / ORCs]
    end

    NEW_TOPIC --> GRAPH_NODE[(Memgraph & NetworkX Node)]
```

---

## 4. Multi-Engine Concurrency Strategy

```mermaid
graph TD
    subgraph Embedded Fast-Path [Zero Prerequisites]
        DUCK_LOCAL[(DuckDB In-Process OLAP)]
        LANCE_LOCAL[(LanceDB Embedded Vector Engine)]
        NX_LOCAL[(NetworkX In-Memory DiGraph)]
    end

    subgraph Enterprise Streaming Graph [Docker Compose]
        MEMGRAPH_SRV[(Memgraph In-Memory Database :7687)]
        MEMGRAPH_LAB[Memgraph Lab Visualizer :3000]
        MEMGRAPH_SRV <--> MEMGRAPH_LAB
    end

    subgraph Ingestion Daemon
        INGEST[FastAPI Background Watcher]
    end

    INGEST --> DUCK_LOCAL
    INGEST --> LANCE_LOCAL
    INGEST --> NX_LOCAL
    INGEST -.->|If Container Active| MEMGRAPH_SRV
```

---

## 5. Conversational Agent & Generative UI Architecture (Google ADK v2)

```mermaid
sequenceDiagram
    participant User as Astronomer (Reflex UI)
    participant Agent as Google ADK Agent (Gemini 3.7 Flash)
    participant Sandbox as Safe Python Sandbox (Monty Pattern)
    participant Storage as DuckDB, LanceDB & SIMBAD
    participant UI as Dynamic Generative UI Dispatcher

    User->>Agent: "Find optical transients near M101 and convert to galactic"
    Agent->>Sandbox: Execute code: query_duckdb() + SkyCoord(ra, dec).galactic
    Sandbox->>Storage: Execute fast deterministic AST math
    Storage-->>Sandbox: Structured results
    Sandbox-->>Agent: Output bindings + logs (1 round-trip)
    Agent-->>UI: Declarative Widget Schema: {widget_type: "spatial_map", items: [...]}
    UI-->>User: Dynamically render interactive sky map & transient cards
```

