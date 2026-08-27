"""Reflex Full-Stack Real-Time Transient Dashboard for ATel-Sentinel."""

import json
from typing import List, Dict, Any
import reflex as rx
import duckdb
from atel_sentinel.config import settings
from atel_sentinel.storage.duckdb_store import duckdb_store
from atel_sentinel.storage.graph_store import graph_builder
from atel_sentinel.agents.extractor import extract_atel_notice
from atel_sentinel.agents.trend_agent import trend_engine
from atel_sentinel.ingest.sample_loader import load_sample_atels


class AppState(rx.State):
    """Reactive State for ATel-Sentinel Web Application."""
    
    # KPIs
    total_telegrams: int = 0
    total_sources: int = 0
    total_timing_signals: int = 0
    total_emerging_topics: int = 0
    
    # Ingested Telegram Records
    telegrams: List[Dict[str, Any]] = []
    
    # Filter & Alert State
    v_mag_threshold: float = 15.0
    mcrab_threshold: float = 100.0
    match_mode: str = "OR"
    alert_triggers: List[Dict[str, Any]] = []
    
    # Cone Search State
    cone_ra: float = 210.91
    cone_dec: float = 54.31
    cone_radius: float = 30.0
    cone_matches: List[Dict[str, Any]] = []
    
    # Emerging Topics
    emerging_topics: List[Dict[str, Any]] = []
    
    # Loading / Status flags
    is_processing: bool = False
    status_message: str = "System Online • Gemini 3.7 Flash & Gemma 4 Ready"

    def on_load(self):
        """Initial data load from DuckDB."""
        self.refresh_database_view()

    def refresh_database_view(self):
        """Reloads metrics and table records from DuckDB."""
        try:
            with duckdb.connect(str(settings.DUCKDB_PATH), read_only=True) as conn:
                rows = conn.execute("""
                    SELECT telegram_number, title, published_at, model_used, raw_json
                    FROM atels ORDER BY telegram_number DESC
                """).fetchall()
                
                self.telegrams = []
                for r in rows:
                    raw_data = json.loads(r[4]) if r[4] else {}
                    sources = [s.get("primary_name", "") for s in raw_data.get("sources", [])]
                    timing = [f"{t.get('signal_type')}: {t.get('period_seconds')}s" for obs in raw_data.get("observations", []) for t in obs.get("timing_signals", []) if t.get("period_seconds")]
                    fluxes = [f"{m.get('filter_or_band_name')}: {m.get('apparent_magnitude') or m.get('flux_mcrab')} {'mag' if m.get('apparent_magnitude') else 'mCrab'}" for obs in raw_data.get("observations", []) for m in obs.get("measurements", [])]
                    
                    self.telegrams.append({
                        "number": r[0],
                        "title": r[1],
                        "published": r[2],
                        "model": r[3],
                        "url": f"https://www.astronomerstelegram.org/?read={r[0]}",
                        "raw_json_str": json.dumps(raw_data, indent=2),
                        "sources_str": ", ".join(sources) if sources else "—",
                        "timing_str": ", ".join(timing) if timing else "—",
                        "fluxes_str": ", ".join(fluxes) if fluxes else "—",
                    })
                
                self.total_telegrams = len(self.telegrams)
                src_count = conn.execute("SELECT COUNT(DISTINCT canonical_id) FROM sources").fetchone()[0]
                self.total_sources = src_count or 0
                t_count = conn.execute("SELECT COUNT(*) FROM timing_signals").fetchone()[0]
                self.total_timing_signals = t_count or 0

            self.evaluate_alerts()
            self.run_cone_search()
        except Exception as e:
            self.status_message = f"Database note: {e}"

    async def run_ingest_samples(self):
        """Ingests benchmark notices asynchronously."""
        self.is_processing = True
        self.status_message = "Ingesting benchmark transient notices via Pydantic-AI & Astropy..."
        yield

        docs = load_sample_atels()
        for doc in docs:
            extraction = await extract_atel_notice(doc)
            duckdb_store.save_extraction(extraction)
            graph_builder.add_extraction(extraction)

        self.refresh_database_view()
        self.is_processing = False
        self.status_message = f"✓ Successfully indexed {len(docs)} notices into DuckDB & Knowledge Graph"

    async def run_emerging_topic_scan(self):
        """Runs the Emerging Topic Discovery engine asynchronously."""
        self.is_processing = True
        self.status_message = "Analyzing semantic residuals and clustering novel physics..."
        yield

        docs = load_sample_atels()
        candidates = await trend_engine.discover_emerging_topics(docs)
        
        self.emerging_topics = []
        for c in candidates:
            self.emerging_topics.append({
                "candidate_name": c.candidate_name,
                "acronym": c.acronym or "—",
                "novelty_score": str(c.novelty_score),
                "description": c.description,
                "key_terms_str": ", ".join(c.key_terms),
                "parents_str": ", ".join(c.nearest_uat_parents),
            })
        
        self.total_emerging_topics = len(self.emerging_topics)
        self.is_processing = False
        self.status_message = f"✓ Discovered {len(self.emerging_topics)} emerging science concepts"

    def evaluate_alerts(self):
        """Queries active alert triggers with deduplication and AND/OR mode."""
        raw_hits = duckdb_store.query_pulsar_and_flux_alerts(
            require_spin_period=True,
            max_optical_v_mag=self.v_mag_threshold,
            min_mcrab_flux=self.mcrab_threshold,
            match_mode=self.match_mode
        )
        self.alert_triggers = []
        for h in raw_hits:
            self.alert_triggers.append({
                "telegram_number": h["telegram_number"],
                "primary_name": h["primary_name"],
                "source_type": h["source_type"],
                "title": h["title"],
                "url": h["url"],
                "reasons_str": " • ".join(h.get("matched_reasons", [])),
                "timing_str": ", ".join(h.get("timing_signals", [])),
                "measurements_str": ", ".join(h.get("measurements", []))
            })

    def set_v_mag(self, val: List[float]):
        self.v_mag_threshold = float(val[0])
        self.evaluate_alerts()

    def set_mcrab(self, val: List[float]):
        self.mcrab_threshold = float(val[0])
        self.evaluate_alerts()

    def set_match_mode(self, mode: str):
        self.match_mode = "AND" if "AND" in mode else "OR"
        self.evaluate_alerts()

    def set_cone_ra(self, val: str):
        try:
            self.cone_ra = float(val)
        except ValueError:
            pass

    def set_cone_dec(self, val: str):
        try:
            self.cone_dec = float(val)
        except ValueError:
            pass

    def run_cone_search(self):
        """Performs celestial cone search."""
        self.cone_matches = duckdb_store.query_cone_search(
            center_ra_deg=self.cone_ra,
            center_dec_deg=self.cone_dec,
            radius_arcmin=self.cone_radius
        )


def kpi_card(title: str, value: rx.Var, subtitle: str, icon: str, color_scheme: str) -> rx.Component:
    """Styled KPI Metric Card."""
    return rx.card(
        rx.hstack(
            rx.vstack(
                rx.text(title, size="2", color_scheme="gray", weight="medium"),
                rx.heading(value, size="7", weight="bold"),
                rx.text(subtitle, size="1", color_scheme="gray"),
                spacing="1",
            ),
            rx.spacer(),
            rx.badge(rx.icon(icon, size=24), size="3", variant="surface", color_scheme=color_scheme),
            align="center",
            width="100%",
        ),
        variant="surface",
        width="100%",
    )


def telegram_item(item: Dict[str, Any]) -> rx.Component:
    """Card item for individual transient notice with expandable structured breakdown."""
    return rx.card(
        rx.vstack(
            rx.hstack(
                rx.badge(f"ATel #{item['number']}", color_scheme="cyan", variant="solid"),
                rx.badge(item["model"], color_scheme="purple", variant="soft"),
                rx.spacer(),
                rx.link(
                    rx.hstack(
                        rx.text("Original Notice", size="1"),
                        rx.icon("external-link", size=14),
                        align="center",
                        spacing="1",
                    ),
                    href=item["url"],
                    is_external=True,
                    color_scheme="cyan",
                ),
                rx.text(item["published"], size="1", color_scheme="gray"),
                align="center",
                width="100%",
            ),
            rx.heading(item["title"], size="3", weight="medium"),
            
            rx.hstack(
                rx.badge(f"Sources: {item['sources_str']}", color_scheme="green", variant="surface"),
                rx.badge(f"Timing: {item['timing_str']}", color_scheme="purple", variant="surface"),
                rx.badge(f"Fluxes: {item['fluxes_str']}", color_scheme="yellow", variant="surface"),
                wrap="wrap",
                spacing="2",
            ),

            rx.accordion.root(
                rx.accordion.item(
                    header=rx.text("🔍 View Governed Structured Metadata & Physics Tools Output", size="1", color_scheme="cyan"),
                    content=rx.vstack(
                        rx.code_block(item["raw_json_str"], language="json", can_copy=True),
                        rx.text("Direct Attribution: The Astronomer's Telegram (astronomerstelegram.org)", size="1", color_scheme="gray", font_style="italic"),
                        spacing="2",
                        width="100%",
                    ),
                    value="details",
                ),
                collapsible=True,
                width="100%",
            ),
            spacing="2",
            width="100%",
        ),
        variant="surface",
        margin_bottom="0.6rem",
        width="100%",
    )


def index() -> rx.Component:
    """Main Dashboard View."""
    return rx.box(
        # Top Navigation Bar
        rx.hstack(
            rx.hstack(
                rx.badge(rx.icon("telescope", size=26), size="3", color_scheme="cyan", variant="surface"),
                rx.vstack(
                    rx.heading("ATel-Sentinel", size="5", weight="bold"),
                    rx.text("Autonomous Astronomy Agent • Real-Time Transient Intelligence", size="1", color_scheme="gray"),
                    spacing="0",
                ),
                align="center",
                spacing="3",
            ),
            rx.spacer(),
            rx.hstack(
                rx.badge("Gemini 3.7 Flash", color_scheme="blue", variant="surface"),
                rx.badge("Gemma 4 Edge Fallback", color_scheme="amber", variant="surface"),
                rx.badge("Astropy Precision", color_scheme="green", variant="surface"),
                rx.color_mode.button(),
                align="center",
                spacing="2",
            ),
            padding="1.2rem 2rem",
            border_bottom="1px solid var(--gray-a4)",
            width="100%",
        ),

        # Main Body Container
        rx.container(
            # Status Banner
            rx.callout(
                AppState.status_message,
                icon="info",
                color_scheme="cyan",
                variant="surface",
                margin_y="1rem",
                width="100%",
            ),

            # KPI Grid
            rx.grid(
                kpi_card("Indexed Notices", AppState.total_telegrams, "Live & historical ATel stream", "radio", "cyan"),
                kpi_card("Canonical Transients", AppState.total_sources, "Resolved with SIMBAD & TNS", "sparkles", "purple"),
                kpi_card("Timing Signals", AppState.total_timing_signals, "Pulsar spin, orbits & QPOs", "activity", "green"),
                kpi_card("Emerging Concepts", AppState.total_emerging_topics, "Synthesized via ETD engine", "brain-circuit", "amber"),
                columns="4",
                spacing="4",
                margin_bottom="1.5rem",
                width="100%",
            ),

            # Action Controls
            rx.hstack(
                rx.button(
                    rx.icon("download"),
                    "Ingest Benchmark Dataset",
                    on_click=AppState.run_ingest_samples,
                    loading=AppState.is_processing,
                    color_scheme="cyan",
                    variant="solid",
                ),
                rx.button(
                    rx.icon("radar"),
                    "Discover Emerging Science",
                    on_click=AppState.run_emerging_topic_scan,
                    loading=AppState.is_processing,
                    color_scheme="purple",
                    variant="surface",
                ),
                rx.button(
                    rx.icon("refresh-cw"),
                    "Refresh Data",
                    on_click=AppState.refresh_database_view,
                    color_scheme="gray",
                    variant="soft",
                ),
                spacing="3",
                margin_bottom="1.5rem",
            ),

            # Main Tabs Section
            rx.tabs.root(
                rx.tabs.list(
                    rx.tabs.trigger("📡 Real-Time Transient Feed", value="feed"),
                    rx.tabs.trigger("⚡ Multi-Parameter Pulsar Alert Engine", value="alerts"),
                    rx.tabs.trigger("💡 Emerging Science Concepts", value="emerging"),
                    rx.tabs.trigger("🎯 Celestial Cone Search", value="cone"),
                ),
                
                # Tab 1: Feed
                rx.tabs.content(
                    rx.vstack(
                        rx.foreach(AppState.telegrams, telegram_item),
                        spacing="2",
                        width="100%",
                        padding_top="1rem",
                    ),
                    value="feed",
                ),

                # Tab 2: Alerts
                rx.tabs.content(
                    rx.vstack(
                        rx.card(
                            rx.vstack(
                                rx.hstack(
                                    rx.heading("Configure Multi-Parameter Alert Trigger", size="4"),
                                    rx.spacer(),
                                    rx.hstack(
                                        rx.text("Match Mode:", size="2", weight="bold"),
                                        rx.select(
                                            ["OR (Match ANY)", "AND (Match ALL)"],
                                            value=AppState.match_mode,
                                            on_change=AppState.set_match_mode,
                                            size="2",
                                        ),
                                        spacing="2",
                                        align="center",
                                    ),
                                    align="center",
                                    width="100%",
                                ),
                                rx.text("Example: Monitor X-ray pulsars with a spin period detected at V <= 15 mag OR/AND flux >= 100 mCrab", size="2", color_scheme="gray"),
                                
                                rx.text(f"Max Optical V-Band: {AppState.v_mag_threshold} mag", weight="medium"),
                                rx.slider(value=[AppState.v_mag_threshold], min=10.0, max=22.0, step=0.5, on_change=AppState.set_v_mag),
                                rx.text(f"Min Hard X-ray Flux: {AppState.mcrab_threshold} mCrab (20-60 keV)", weight="medium"),
                                rx.slider(value=[AppState.mcrab_threshold], min=10.0, max=500.0, step=10.0, on_change=AppState.set_mcrab),
                                spacing="3",
                                width="100%",
                            ),
                            variant="surface",
                            margin_top="1rem",
                            width="100%",
                        ),

                        rx.heading("🎯 Active Deduplicated Trigger Matches", size="4", margin_top="1rem"),
                        
                        rx.foreach(
                            AppState.alert_triggers,
                            lambda a: rx.card(
                                rx.vstack(
                                    rx.hstack(
                                        rx.badge(f"ATel #{a['telegram_number']}", color_scheme="cyan", size="2"),
                                        rx.heading(a["primary_name"], size="4"),
                                        rx.badge(f"Type: {a['source_type']}", color_scheme="purple"),
                                        rx.spacer(),
                                        rx.badge("TRIGGER MATCH", color_scheme="red", variant="solid", size="3"),
                                        rx.link(
                                            rx.icon("external-link", size=16),
                                            href=a["url"],
                                            is_external=True,
                                            color_scheme="cyan",
                                        ),
                                        align="center",
                                        width="100%",
                                    ),
                                    rx.text(a["title"], size="2", color_scheme="gray"),
                                    rx.badge(f"Matched Conditions: {a['reasons_str']}", color_scheme="green", variant="surface"),
                                    rx.hstack(
                                        rx.badge(f"Timing: {a['timing_str']}", color_scheme="purple", variant="soft"),
                                        rx.badge(f"Fluxes: {a['measurements_str']}", color_scheme="yellow", variant="soft"),
                                        spacing="2",
                                    ),
                                    spacing="2",
                                    width="100%",
                                ),
                                variant="surface",
                                margin_bottom="0.8rem",
                                width="100%",
                            )
                        ),
                        spacing="3",
                        width="100%",
                    ),
                    value="alerts",
                ),

                # Tab 3: Emerging Science
                rx.tabs.content(
                    rx.vstack(
                        rx.card(
                            rx.vstack(
                                rx.heading("Unsupervised Semantic Residual Clustering", size="3"),
                                rx.text("Isolates anomalous physical signatures diverging from standard UAT taxonomies and synthesizes candidate concept nodes.", size="2", color_scheme="gray"),
                            ),
                            variant="surface",
                            margin_top="1rem",
                            width="100%",
                        ),
                        rx.foreach(
                            AppState.emerging_topics,
                            lambda t: rx.card(
                                rx.vstack(
                                    rx.hstack(
                                        rx.heading(t["candidate_name"], size="4", color_scheme="purple"),
                                        rx.badge(t["acronym"], color_scheme="yellow", size="2"),
                                        rx.spacer(),
                                        rx.badge(f"Novelty Divergence: {t['novelty_score']}", color_scheme="green"),
                                    ),
                                    rx.text(t["description"], size="2"),
                                    rx.hstack(
                                        rx.badge(f"Signatures: {t['key_terms_str']}", color_scheme="blue", variant="soft"),
                                        rx.badge(f"UAT Parents: {t['parents_str']}", color_scheme="purple", variant="soft"),
                                        spacing="2",
                                    ),
                                    spacing="2",
                                    width="100%",
                                ),
                                variant="surface",
                                margin_bottom="0.5rem",
                                width="100%",
                            )
                        ),
                        spacing="3",
                        width="100%",
                    ),
                    value="emerging",
                ),

                # Tab 4: Cone Search
                rx.tabs.content(
                    rx.vstack(
                        rx.card(
                            rx.hstack(
                                rx.input(value=AppState.cone_ra.to_string(), on_change=AppState.set_cone_ra, placeholder="RA (deg)"),
                                rx.input(value=AppState.cone_dec.to_string(), on_change=AppState.set_cone_dec, placeholder="Dec (deg)"),
                                rx.button("Search Cone", on_click=AppState.run_cone_search, color_scheme="cyan"),
                                align="center",
                                spacing="3",
                                width="100%",
                            ),
                            variant="surface",
                            margin_top="1rem",
                            width="100%",
                        ),
                        rx.foreach(
                            AppState.cone_matches,
                            lambda c: rx.card(
                                rx.hstack(
                                    rx.vstack(
                                        rx.hstack(
                                            rx.badge(f"ATel #{c['telegram_number']}", color_scheme="cyan"),
                                            rx.heading(c["primary_name"], size="3"),
                                            rx.badge(c["canonical_id"], color_scheme="purple"),
                                        ),
                                        rx.text(c["title"], size="2", color_scheme="gray"),
                                    ),
                                    rx.spacer(),
                                    rx.badge(f"Separation: {c['separation_arcmin']} arcmin", color_scheme="green", size="2"),
                                    rx.link(
                                        rx.icon("external-link", size=16),
                                        href=c["url"],
                                        is_external=True,
                                        color_scheme="cyan",
                                    ),
                                    align="center",
                                    width="100%",
                                ),
                                variant="surface",
                                margin_bottom="0.5rem",
                                width="100%",
                            )
                        ),
                        spacing="3",
                        width="100%",
                    ),
                    value="cone",
                ),
                default_value="feed",
                width="100%",
            ),
            size="4",
            padding_y="1.5rem",
        ),
        min_height="100vh",
        background_color="var(--gray-1)",
        on_mount=AppState.on_load,
    )


app = rx.App()
app.add_page(index, title="ATel-Sentinel • Autonomous Astronomy Agent")
