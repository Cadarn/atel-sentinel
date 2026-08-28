# ATel-Sentinel: Submission Pitch & Agentic AI Narrative
### All Things Agentic Hackathon | Track: The Taskmaster

---

## 🌟 The Core Pitch: "Governed Scientific Agentics"

> **"Generative AI provides the semantic reasoning; Deterministic Tool Orchestration guarantees the truth."**

Most AI agents today fall into one of two failure modes:
1. **Unconstrained LLMs**: Hallucinate arithmetic, round coordinates incorrectly, and mangle unit conversions when processing technical literature.
2. **Brittle Keyword Filters**: Fail on the linguistic variability, acronym sprawl, and unstandardized syntax of rapid human announcements.

**ATel-Sentinel** pioneers a **Governed, Neuro-Symbolic Agentic Architecture** that fuses the high-speed semantic extraction of **Google Gemini 3.7 Flash** (and local **Gemma 4**) with strict, deterministic scientific verification tools (**Astropy, SIMBAD, CDS Sesame, Planck18 Cosmology, DuckDB, LanceDB, and Memgraph**).

---

## 🛡️ Key Pillars of the Submission Narrative

```mermaid
graph TD
    subgraph Semantic Intelligence [Gemini 3.7 Flash & Gemma 4]
        LLM[LLM Semantic Comprehension<br/>• Unstructured Text Parsing<br/>• Transient Entity Extraction<br/>• UAT Taxonomy Mapping]
    end

    subgraph AI Governance & Deterministic Tooling [Strict Symbolic Verification]
        PYD[Pydantic-AI Type Contracts<br/>Strict Schema Enforcement]
        ASTRO_UNITS[Astropy Unit Conversion<br/>100% Deterministic Dimensional Math]
        ASTRO_COORDS[Astropy SkyCoord<br/>Sexagesimal → ICRS Deg → HEALPix]
        ASTRO_COSMO[Astropy Planck18<br/>Exact Luminosity: L = 4π d_L² F]
        RESOLVER[SIMBAD / CDS Multi-Tier Cache<br/>Canonical Catalog Verification]
    end

    subgraph Unified Data Persistence
        DUCK[(🦆 DuckDB: OLAP, Photometry & Timing)]
        LANCE[(⚡ LanceDB: Embedded Vector Store & Residuals)]
        MEMGRAPH[(🕸️ Memgraph: In-Memory Streaming Knowledge Graph)]
    end

    LLM --> PYD
    PYD --> ASTRO_UNITS
    PYD --> ASTRO_COORDS
    PYD --> ASTRO_COSMO
    PYD --> RESOLVER
    ASTRO_UNITS --> DUCK
    ASTRO_COORDS --> DUCK
    ASTRO_COSMO --> DUCK
    RESOLVER --> DUCK
    LLM --> LANCE
    RESOLVER --> MEMGRAPH
```

### 1. Architectural Discipline: Zero-Hallucination Math & Physics
- **The Problem**: If an LLM calculates $(1284\text{ MHz} \to \text{GHz})$ or $(10^{-11}\text{ erg/cm}^2\text{/s at } z=0.005 \to \text{Luminosity})$, it will approximate or hallucinate.
- **Our Solution**: The LLM agent is given typed Astropy function tools. When it encounters observational data, it dispatches tool calls to `tool_convert_units`, `tool_standardize_timing`, and `tool_calculate_luminosity`. All physics is computed with 64-bit floating point precision by Astropy.

### 2. Multi-Tiered Entity Disambiguation & Provenance
- Astronomical sources often have 10+ aliases across surveys (`SN 2023ixf` $\leftrightarrow$ `ZTF23aabslsp` $\leftrightarrow$ `Gaia23bip` $\leftrightarrow$ `M101`).
- The agent autonomously queries live astronomical registries (SIMBAD / TNS) via tool calling, merges aliases into canonical nodes, and preserves the full citation lineage in Memgraph and NetworkX.

### 3. Emerging Topic Discovery & Semantic Residuals
- Using **LanceDB**, the agent projects document embeddings onto established UAT taxonomy centroids and isolates the semantic residual vector $\mathbf{r} = \mathbf{v} - \text{Proj}_{\text{UAT}}(\mathbf{v})$.
- Unsupervised clustering over anomalous residuals identifies brand-new classes of cosmic events (like *Fast Blue Optical Transients*) before official naming committees catch up.

### 4. Model Governance & Edge Resilience
- **Dual-Model Routing**: Primary extraction on Google Cloud using **Gemini 3.7 Flash** ($<1\text{s}$ latency, near-zero cost).
- **Edge Resilience**: Instant fallback to local **Ollama Gemma 4** (`gemma4:e2b-mlx`) or deterministic regex pipelines with timeout circuits, guaranteeing that high-priority transient alerts are processed even during cloud outages or air-gapped observatory operations.

### 5. Continuous Asynchronous Taskmaster
- Runs in the background 24/7 monitoring live RSS feeds (`atel-sentinel watch`).
- Evaluates complex multi-condition alert triggers (e.g. *"Alert on X-ray pulsars with $P < 10\text{s}$ if $V \le 15\text{ mag}$ OR $F \ge 100\text{ mCrab}$"*) and populates a real-time DuckDB OLAP database.

### 6. Conversational Intelligence & Generative UI (Google ADK v2)
- **Google ADK v2 Multi-Tool Agent**: Powered by **Gemini 3.7 Flash** with function calling over LanceDB, DuckDB, Astropy, and SIMBAD.
- **Safe Python Sandbox (Code-as-Action / Pydantic Monty)**: Enables the agent to synthesize and run sandboxed Python scripts chaining multi-step physics tools in a single shot, reducing token usage by >70%.
- **Declarative Generative UI**: The agent returns declarative layout schemas that Reflex renders dynamically on the fly (transient grids, sky maps, pulsar telemetry, or catalog matrices).

---

## 🎥 3-Minute Demo Video Script Outline

| Timestamp | Scene | Key Narrative Points |
| :--- | :--- | :--- |
| **0:00 - 0:40** | **The Problem** | Time-domain astronomy alert fatigue: 16,000+ unstandardized free-text ATels, disjointed naming across surveys, and missed transient discoveries. |
| **0:40 - 1:40** | **Autonomous Agent in Action** | Ingesting a complex notice (`Swift J0243.6+6124` & `SN 2023ixf`). Showing Gemini 3.7 Flash invoking Astropy tools to convert units, compute luminosity, and query SIMBAD for 14 aliases in real-time. |
| **1:40 - 2:20** | **Emerging Topic Discovery & LanceDB** | Highlighting how Pydantic-AI + Astropy eliminates hallucinated physics. Showing LanceDB dense vector semantic search and residual clustering discovering FBOTs. |
| **2:20 - 3:00** | **Dashboards & Memgraph Lab** | Demonstrating the interactive Reflex dashboard, Marimo all-sky projection, Memgraph 3D Cypher graph visualizer, and `atel-sentinel alert` triggers. |

---

## 🏆 Alignment with Hackathon Judging Criteria

- **Innovation & Operational Utility (40%)**: Directly automates high-friction scientific workflows for professional astronomers, transforming messy bulletins into queryable graph and vector data.
- **Architectural Discipline & Tech Stack (30%)**: Clear separation of semantic comprehension (Gemini/Gemma), physical calculation (Astropy), embedded vector storage (LanceDB), and in-memory graph streaming (Memgraph); strict Pydantic schemas; full error & timeout governance.
- **Demo & Production Readiness (30%)**: Containerized with Docker Compose, reproducible with `uv`, runnable locally or deployed to the cloud.
