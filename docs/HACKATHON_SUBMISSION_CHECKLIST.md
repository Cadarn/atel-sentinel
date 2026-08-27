# All Things Agentic Hackathon Submission Checklist

**Challenge**: [All Things Agentic Hackathon (Devpost)](https://allthingsagentichackathon.devpost.com/)  
**Track**: **The Taskmaster** (*Background agents, heavy dataset processing, automated asynchronous workflows*)  
**Submission Deadline**: **August 31, 2026 at 8:00 PM EDT**  
**Prizes**: $50,000 Grand Prize | $20,000 Track Winner | $10,000 Solo/Hobbyist | $5,000 Best Architecture

---

## 📋 Required Submission Assets (Devpost Checklist)

- [ ] **1. Public Code Repository**:
  - [x] Clean Git repository initialized.
  - [x] Clear `README.md` with problem statement, system overview, and quickstart instructions.
  - [ ] Reproducible installation (`requirements.txt` / `Dockerfile` / `docker-compose.yml`).
  - [x] Open-source license (MIT or Apache 2.0).

- [ ] **2. System Architecture Diagram**:
  - [x] Mermaid architecture diagram in `README.md` & `docs/ARCHITECTURE.md`.
  - [ ] High-resolution exported PNG/SVG diagram for the Devpost story gallery.
  - [ ] Clear illustration of asynchronous data flows, model fallback, tool calling, and persistence.

- [ ] **3. Live Unedited Demo Video (< 3 minutes)**:
  - [ ] Hosted publicly on YouTube or Vimeo.
  - [ ] **Part 1 (0:00-0:45)**: Introduction to the problem (ATel transient alert deluge & literature classification).
  - [ ] **Part 2 (0:45-1:45)**: Autonomous Background Operation: Ingesting an ATel, Gemini 3.7 Flash extracting coordinates & instruments, resolving aliases with live SIMBAD/TNS tools.
  - [ ] **Part 3 (1:45-2:30)**: Emerging Topic Discovery: Showing residual clustering flagging a newly discovered transient type & updating the knowledge graph.
  - [ ] **Part 4 (2:30-3:00)**: Interactive Dashboard & Cloud Run deployment proof.

- [ ] **4. Written Project Description (Devpost Story)**:
  - [ ] **Inspiration**: Overcoming astronomical alert fatigue and disconnected discovery announcements.
  - [ ] **What it does**: Autonomous background agent monitoring feeds, resolving celestial entities, classifying topics, and indexing knowledge graphs.
  - [ ] **How we built it**: Google Gemini 3.7 Flash, Ollama Gemma fallback, Pydantic-AI, Google Agent Development Kit (ADK), Astropy/Astroquery, DuckDB, Streamlit, and Google Cloud Run.
  - [ ] **Challenges we ran into**: Handling non-standard coordinate formats, astronomical alias disambiguation, and unsupervised emerging concept detection.
  - [ ] **Accomplishments that we're proud of**: Sub-second extraction with zero hallucinated coordinates; seamless fallback between Cloud Gemini and local Gemma.
  - [ ] **What we learned**: How to combine structured Pydantic validation with agentic tool calling in specialized scientific domains.
  - [ ] **What's next**: Ingesting the full 25+ year archive of ATels, integrating GCN circulars and Rubin/LSST alert streams.

- [ ] **5. Proof of Google Cloud / Google AI Ecosystem Usage**:
  - [ ] Primary LLM: **Gemini 3.7 Flash** (via `google-genai` / `pydantic-ai`).
  - [ ] Local Fallback LLM: **Ollama Gemma** (bonus multiplier).
  - [ ] Deployed Service: **Google Cloud Run** URL or deployment verification.

- [ ] **6. Bonus Multipliers (Optional Extra Points)**:
  - [ ] Publish a public blog post / write-up (e.g. on Dev.to or Medium) titled *"Building an Autonomous Astronomy Agent with Gemini 3.7 Flash, Pydantic-AI, and Cloud Run"*.
  - [ ] Social media post on LinkedIn or X with `#AllThingsAgenticHackathon`.

---

## ⏱️ Daily Sprint Plan

| Day | Date | Priority Goals | Status |
| :--- | :--- | :--- | :--- |
| **Day 1** | Aug 28 | Setup repo, Pydantic schemas, Gemini 3.7 Flash + Ollama Gemma dual-router, SIMBAD/TNS tools. | 🔄 In Progress |
| **Day 2** | Aug 29 | Background RSS poller, sample test loader, DuckDB & Graph persistence. | ⏳ Pending |
| **Day 3** | Aug 30 | Emerging Topic Discovery agent, Streamlit frontend, live graph visualization. | ⏳ Pending |
| **Day 4** | Aug 31 | Cloud Run deployment, video recording, Devpost writeup & final submission. | ⏳ Pending |
