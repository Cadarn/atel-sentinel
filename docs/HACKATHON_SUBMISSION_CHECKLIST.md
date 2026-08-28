# Devpost "All Things Agentic" Hackathon Submission Checklist

**Track**: Track 1: *The Taskmaster* (Background Agents, Heavy Dataset Lifting, 24/7 Automation)  
**Submission Deadline**: August 31, 2026

---

## 📋 Comprehensive Status Checklist

### Phase 1: Core Domain Engine & Architecture [100% COMPLETE]
- [x] Project Scaffolding on Python 3.14.6 + `uv` package manager with `uv.lock`.
- [x] Strict Pydantic Data Models (`SkyCoordinate`, `AstronomicalSource`, `ObservationEvent`, `TimingSignal`, `StandardizedFlux`, `UATConcept`, `EmergingTopicCandidate`, `ATelDocument`, `Citation`).
- [x] SIMBAD / CDS Sesame client for canonical ID & multi-catalog alias resolution.
- [x] TNS & Regex extraction for SNe, FRBs, High-Energy Microquasars, and Optical Transients.
- [x] Astropy precision tools: `SkyCoord` sexagesimal parsing, HEALPix $NSIDE=64$ indexing, `astropy.units` dimensional math, and `Planck18` cosmological luminosity calculations.
- [x] Pydantic-AI extraction agent with Google Gemini 3.7 Flash primary + local Ollama Gemma 4 (`gemma4:e2b-mlx`) fallback + timeout circuit.
- [x] DuckDB analytical OLAP storage engine with spatial cone search indexing & complex alert rules.
- [x] LanceDB embedded serverless vector store for dense embeddings, semantic search, and residual tracking.
- [x] Memgraph in-memory streaming Knowledge Graph connector with Cypher generation and Memgraph Lab Docker Compose service.

### Phase 2: Scientific Innovation — Emerging Topic Discovery [100% COMPLETE]
- [x] Mathematical specification for semantic residual calculation: $\mathbf{r} = \mathbf{v} - \text{Proj}_{\text{UAT}}(\mathbf{v})$.
- [x] Dense embedding vectorization client supporting local Ollama (`bge-m3:567m`, `qwen3-embedding:4b`, `nomic-embed-text`) & cloud models.
- [x] LanceDB residual vector indexing for anomalous documents.
- [x] Unsupervised Cosine Agglomerative Clustering over residual vector space.
- [x] Domain-filtered TF-IDF distinctive n-gram extractor.
- [x] SLM Concept Synthesizer Agent generating candidate names, acronyms, descriptions, and nearest UAT parent nodes (verified live on FBOTs / AT2018cow).
- [x] Insertion of synthesized `(:EmergingTopic)` nodes into Knowledge Graph & DuckDB/LanceDB.

### Phase 3: Interfaces & Production Gateway [100% COMPLETE]
- [x] **FastAPI Service Gateway**: REST endpoints (`/api/v1/telegrams`, `/api/v1/search/semantic`, `/api/v1/alerts/query`, `/api/v1/spatial/cone`, `/api/v1/discover/emerging-topics`, `/api/v1/graph/cypher`, `/api/v1/graph/export/cypher`) and WebSocket streaming (`/ws/telegrams/stream`).
- [x] **Typer CLI (`atel-sentinel`)**: Full command-line automation for `ingest`, `watch`, `search`, `discover`, `alert`, `cone`, `cypher`, `serve`, `web`, and `marimo`.
- [x] **Reflex Web Dashboard**: Production-grade dark-mode dashboard with KPI metric cards, real-time transient feed, multi-parameter pulsar alert sliders, emerging science view, spatial cone search, and split-screen **AI Agent Assistant** with dynamic Generative UI widgets.
- [x] **Google ADK v2 Conversational Agent**: Interactive multi-tool chat with **Gemini 3.7 Flash**, safe Python Code-as-Action sandbox, and declarative UI widget schemas.
- [x] **Marimo Scientific Explorer**: Interactive reactive notebook with all-sky Mollweide projection, DuckDB queries, LanceDB semantic search, and Cypher graph exports.
- [x] **Docker Compose**: One-command launch of Memgraph + Memgraph Lab visualizer (`http://localhost:3000`).

### Phase 4: Pitch, Governance & Submission Deliverables [IN PROGRESS]
- [x] `docs/PITCH_AND_NARRATIVE.md`: Neuro-symbolic governance narrative, zero-hallucination physics, Google ADK v2 features, and 3-minute video storyboard.
- [x] `docs/ARCHITECTURE.md`: 5 focused, modular architecture diagrams.
- [x] `README.md`: UV quickstart, CLI command reference, and feature matrix.
- [x] Comprehensive unit test suite with **28 tests passing cleanly**.
- [ ] Record 3-Minute Demonstration Video.
- [ ] Devpost Submission Form & Public GitHub Repository Polish.

---

## 🎬 3-Minute Demo Video Plan

1. **0:00 - 0:40 (The Hook & Challenge)**: Free-text transient notices cause alert fatigue; unconstrained LLMs hallucinate coordinates and physics.
2. **0:40 - 1:40 (Agent Ingestion & Governed Tools)**: Ingesting `Swift J0243.6+6124` & `SN 2023ixf`. Show agent calling Astropy tools for unit conversions & Planck18 luminosity, plus SIMBAD alias resolution.
3. **1:40 - 2:20 (Emerging Topic Discovery & Vector Search)**: Demonstrating residual clustering discovering Fast Blue Optical Transients (FBOTs) without pre-existing labels, plus LanceDB semantic search.
4. **2:20 - 3:00 (Dashboards, Memgraph Lab & CLI)**: Showcasing Reflex real-time feed, Marimo all-sky projection, Memgraph 3D knowledge graph, and `atel-sentinel alert` triggers.
