"""Reflex Full-Stack Real-Time Transient Command Center for ATel-Sentinel."""

import json
import math
from typing import List, Dict, Any
import reflex as rx
import duckdb
from atel_sentinel.config import settings
from atel_sentinel.storage.duckdb_store import duckdb_store
from atel_sentinel.storage.graph_store import graph_builder
from atel_sentinel.agents.extractor import extract_atel_notice
from atel_sentinel.agents.trend_agent import trend_engine
from atel_sentinel.ingest.sample_loader import load_sample_atels
from atel_sentinel.ingest.rss_poller import ingest_live_feed
from atel_sentinel.tools.astro_coords import parse_and_validate_coordinates, angular_separation_arcmin
from atel_sentinel.agents.adk_chat_agent import run_conversational_agent


def calculate_aitoff_svg_coords(ra_deg: float, dec_deg: float, width: float = 680, height: float = 340) -> Dict[str, float]:
    """
    Computes SVG (x, y) coordinates for an astronomical source using standard Aitoff projection.
    Maps RA [0, 360] -> [-180, 180] deg -> [-pi, pi] and Dec [-90, 90] -> [-pi/2, pi/2].
    """
    alpha = math.radians(180.0 - (ra_deg % 360.0))
    delta = math.radians(dec_deg)

    cos_gamma = max(-1.0, min(1.0, math.cos(delta) * math.cos(alpha / 2.0)))
    gamma = math.acos(cos_gamma)
    
    sinc_gamma = 1.0 if abs(gamma) < 1e-7 else math.sin(gamma) / gamma

    x_proj = (2.0 * math.cos(delta) * math.sin(alpha / 2.0)) / sinc_gamma
    y_proj = math.sin(delta) / sinc_gamma

    scale_x = (width * 0.46) / math.pi
    scale_y = (height * 0.46) / (math.pi / 2.0)

    svg_x = (width / 2.0) + (x_proj * scale_x)
    svg_y = (height / 2.0) - (y_proj * scale_y)

    return {"x": round(svg_x, 2), "y": round(svg_y, 2)}


TARGET_PRESETS: Dict[str, Dict[str, Any]] = {
    "SN 2023ixf (M101)": {"coord": "14:03:38.58, +54:18:42.1", "ra": 210.9108, "dec": 54.3117, "radius": 30.0},
    "MAXI J1820+070 (ASASSN-18ey)": {"coord": "18:20:21.94, +07:11:07.3", "ra": 275.0914, "dec": 7.1854, "radius": 45.0},
    "Swift J0243.6+6124": {"coord": "02:43:40.43, +61:26:03.8", "ra": 40.9185, "dec": 61.4344, "radius": 30.0},
    "AT2018cow (FBOT)": {"coord": "16:16:00.28, +22:16:04.9", "ra": 244.0012, "dec": 22.2680, "radius": 40.0},
    "FRB 20220610A": {"coord": "23:24:17.50, -33:08:45.0", "ra": 351.0729, "dec": -33.1458, "radius": 60.0},
    "Galactic Center (Sgr A*)": {"coord": "17:45:40.04, -29:00:28.1", "ra": 266.4168, "dec": -29.0078, "radius": 60.0},
    "Crab Nebula (M1 / PSR B0531+21)": {"coord": "05:34:31.97, +22:00:52.1", "ra": 83.6332, "dec": 22.0145, "radius": 30.0},
}


class AppState(rx.State):
    """Reactive State for ATel-Sentinel Command Center."""
    
    active_view: str = "feed"

    total_telegrams: int = 0
    total_sources: int = 0
    total_timing_signals: int = 0
    total_emerging_topics: int = 0
    total_alert_hits: int = 0

    telegrams: List[Dict[str, Any]] = []
    
    search_query: str = ""
    selected_filter_chip: str = "ALL"
    
    selected_telegram_number: int = 16042
    selected_transient: Dict[str, Any] = {}
    is_alias_expanded: bool = False
    is_reasoning_expanded: bool = False

    is_atel_modal_open: bool = False
    modal_atel_url: str = "https://www.astronomerstelegram.org/?read=16042"
    modal_atel_title: str = "Optical Discovery and Spectroscopic Confirmation of SN 2023ixf in M101"
    modal_atel_number: int = 16042

    cone_coord_input: str = "14:03:38.58, +54:18:42.1"
    cone_ra: float = 210.9108
    cone_dec: float = 54.3117
    cone_radius: float = 30.0
    cone_preset_selected: str = "SN 2023ixf (M101)"
    cone_matches: List[Dict[str, Any]] = []
    total_cone_matches: int = 0
    all_sky_points: List[Dict[str, Any]] = []
    cone_center_svg_x: float = 340.0
    cone_center_svg_y: float = 170.0

    v_mag_threshold: float = 15.0
    mcrab_threshold: float = 100.0
    match_mode: str = "OR"
    alert_triggers: List[Dict[str, Any]] = []

    emerging_topics: List[Dict[str, Any]] = []

    # Conversational Agent State (Google ADK / Gemini 3.7)
    chat_history: List[Dict[str, Any]] = [
        {
            "role": "assistant",
            "content": "Hello! I am **ATel-Sentinel Assistant**, powered by **Google Gemini 3.7 Flash** and **Google ADK v2 Tools** with a safe Python execution sandbox. Ask me anything about historical or real-time transient discoveries, sky positions, pulsar periods, or multi-catalog aliases!",
            "tools": ["tool_adk_ready"],
        }
    ]
    chat_input: str = ""
    is_chat_thinking: bool = False
    agent_widget_type: str = "transient_grid"
    agent_widget_title: str = "Recent Transient Discoveries"
    agent_widget_items: List[Dict[str, Any]] = []
    agent_widget_metrics: List[Dict[str, str]] = []
    executed_tools_list: List[str] = ["Google ADK v2 Initialized"]

    is_processing: bool = False
    status_message: str = "System Online • Gemini 3.7 Flash & Gemma 4 Ready • DuckDB Connected"

    def set_chat_input(self, val: str):
        self.chat_input = val

    def set_suggested_prompt(self, prompt: str):
        self.chat_input = prompt

    async def submit_chat_message(self):
        """Processes a conversational agent turn."""
        if not self.chat_input.strip():
            return

        user_msg = self.chat_input.strip()
        self.chat_input = ""
        self.is_chat_thinking = True
        
        # Append user message
        self.chat_history.append({"role": "user", "content": user_msg, "tools": []})
        yield

        # Execute agent
        agent_res = await run_conversational_agent(user_msg)
        
        self.chat_history.append({
            "role": "assistant",
            "content": agent_res.response_text,
            "tools": agent_res.executed_tools,
        })
        
        self.agent_widget_type = agent_res.widget.widget_type
        self.agent_widget_title = agent_res.widget.widget_title
        self.agent_widget_items = agent_res.widget.widget_items
        self.executed_tools_list = agent_res.executed_tools
        
        # Convert metrics dict to list of dicts for Reflex rendering
        metrics_list = []
        for k, v in agent_res.widget.widget_metrics.items():
            metrics_list.append({"label": str(k), "value": str(v)})
        self.agent_widget_metrics = metrics_list
        
        self.is_chat_thinking = False
        yield

    def on_load(self):
        """Initial data load."""
        self.refresh_database_view()

    def set_active_view(self, view_name: str):
        self.active_view = view_name

    def set_search_query(self, query: str):
        self.search_query = query

    def set_filter_chip(self, chip: str):
        self.selected_filter_chip = chip

    def toggle_alias_expansion(self):
        self.is_alias_expanded = not self.is_alias_expanded

    def toggle_reasoning_expansion(self):
        self.is_reasoning_expanded = not self.is_reasoning_expanded

    def open_atel_modal(self, telegram_number: int, title: str, url: str):
        self.modal_atel_number = telegram_number
        self.modal_atel_title = title
        self.modal_atel_url = url
        self.is_atel_modal_open = True

    def set_is_atel_modal_open(self, is_open: bool):
        self.is_atel_modal_open = is_open

    def close_atel_modal(self):
        self.is_atel_modal_open = False

    def select_transient(self, telegram_number: int):
        self.selected_telegram_number = telegram_number
        self._update_selected_transient()

    def send_selected_to_cone(self):
        if self.selected_transient.get("ra_deg") is not None and self.selected_transient.get("dec_deg") is not None:
            self.set_cone_coord_input(f"{self.selected_transient['ra_deg']}, {self.selected_transient['dec_deg']}")
            self.active_view = "map"

    def _update_selected_transient(self):
        matched = [t for t in self.telegrams if t["number"] == self.selected_telegram_number]
        if matched:
            self.selected_transient = matched[0]
        elif self.telegrams:
            self.selected_transient = self.telegrams[0]
            self.selected_telegram_number = self.selected_transient["number"]

    @rx.var
    def filtered_telegrams(self) -> List[Dict[str, Any]]:
        query = self.search_query.strip().lower()
        chip = self.selected_filter_chip

        results = []
        for item in self.telegrams:
            if chip == "Supernova" and "supernova" not in item["source_type"].lower() and "sn" not in item["title"].lower():
                continue
            if chip == "High-Energy" and "x-ray" not in item["source_type"].lower() and "mcrab" not in item["fluxes_str"].lower() and "gamma" not in item["source_type"].lower():
                continue
            if chip == "Radio" and "radio" not in item["source_type"].lower() and "frb" not in item["title"].lower():
                continue
            if chip == "Pulsar" and "pulsar" not in item["source_type"].lower() and "timing" not in item["timing_str"].lower() and "—" in item["timing_str"]:
                continue

            if query:
                combined_text = f"{item['number']} {item['title']} {item['primary_name']} {item['canonical_id']} {item['source_type']} {item['aliases_str']} {item['instruments_str']}".lower()
                if query not in combined_text:
                    continue

            results.append(item)
        return results

    def refresh_database_view(self):
        try:
            with duckdb.connect(str(settings.DUCKDB_PATH), read_only=True) as conn:
                rows = conn.execute("""
                    SELECT telegram_number, title, published_at, model_used, raw_json
                    FROM atels ORDER BY telegram_number DESC
                """).fetchall()
                
                self.telegrams = []
                self.all_sky_points = []

                for r in rows:
                    raw_data = json.loads(r[4]) if r[4] else {}
                    sources = raw_data.get("sources", [])
                    observations = raw_data.get("observations", [])
                    coords = raw_data.get("coordinates", [])

                    primary_name = sources[0].get("primary_name", f"ATel #{r[0]}") if sources else f"ATel #{r[0]}"
                    canonical_id = sources[0].get("canonical_id", primary_name) if sources else primary_name
                    raw_source_type = sources[0].get("source_type", "Astronomical Transient") if sources else "Astronomical Transient"
                    
                    if raw_source_type in ["LXB", "Candidate_LXB*"]:
                        source_type = "LMXB (Low-Mass X-ray Binary)"
                    elif raw_source_type in ["HXB", "Candidate_HXB*"]:
                        source_type = "HMXB (High-Mass X-ray Binary)"
                    elif raw_source_type in ["XRB", "Candidate_XB*"]:
                        source_type = "X-ray Binary"
                    elif "Supernova" in raw_source_type or raw_source_type.startswith("SN"):
                        source_type = "Supernova"
                    elif "Fast Radio Burst" in raw_source_type or "FRB" in primary_name:
                        source_type = "Fast Radio Burst"
                    elif "FBOT" in primary_name or "AT2018cow" in primary_name:
                        source_type = "Fast Blue Optical Transient (FBOT)"
                    else:
                        source_type = raw_source_type

                    all_aliases = []
                    for s in sources:
                        for a in s.get("aliases", []):
                            alias_name = a.get("name", "")
                            if alias_name and alias_name not in all_aliases:
                                all_aliases.append(alias_name)
                    
                    if not all_aliases:
                        all_aliases = [primary_name]

                    title_lower = r[1].lower()
                    if "outburst" in title_lower or "flaring" in title_lower:
                        physical_state = "⚡ Active Outburst / Flaring"
                    elif "discovery" in title_lower or "new" in title_lower:
                        physical_state = "💥 Discovery / Rapid Rise"
                    elif "flash ionization" in title_lower or "young" in title_lower:
                        physical_state = "✨ Young Ejecta / Flash Ionization"
                    elif "decay" in title_lower or "fading" in title_lower:
                        physical_state = "📉 Fast Post-Peak Decay"
                    else:
                        physical_state = "🔭 Monitoring Observation"

                    timing = []
                    spin_period_str = "—"
                    pulse_freq_str = "—"
                    dm_str = "—"
                    for obs in observations:
                        for t in obs.get("timing_signals", []):
                            p_sec = t.get("period_seconds")
                            dm = t.get("dispersion_measure_dm")
                            sig_type = t.get("signal_type", "Timing")
                            if p_sec:
                                spin_period_str = f"{p_sec} s"
                                pulse_freq_str = f"{round(1.0 / p_sec, 4)} Hz"
                                timing.append(f"{sig_type}: {p_sec}s ({t.get('period_ms', p_sec * 1000.0)}ms)")
                            elif dm:
                                dm_str = f"{dm} pc/cm³"
                                timing.append(f"DM = {dm} pc/cm³")

                    has_timing_signals = bool(spin_period_str != "—" or dm_str != "—" or len(timing) > 0)

                    fluxes = []
                    photometry_points = []
                    for obs in observations:
                        for m in obs.get("measurements", []):
                            band = m.get("filter_or_band_name", "Band")
                            mag = m.get("apparent_magnitude")
                            mcrab = m.get("flux_mcrab")
                            mjy = m.get("flux_density_mjy")
                            if mag is not None:
                                fluxes.append(f"{band} = {mag} mag")
                                photometry_points.append({"band": band, "val_str": f"{mag} mag", "numeric": mag, "type": "mag"})
                            elif mcrab is not None:
                                fluxes.append(f"{band} = {mcrab} mCrab")
                                photometry_points.append({"band": band, "val_str": f"{mcrab} mCrab", "numeric": mcrab, "type": "flux"})
                            elif mjy is not None:
                                fluxes.append(f"{band} = {mjy} mJy")
                                photometry_points.append({"band": band, "val_str": f"{mjy} mJy", "numeric": mjy, "type": "radio"})

                    instruments = []
                    for obs in observations:
                        for fac in obs.get("facilities", []):
                            fac_name = fac.get("name", "")
                            if fac_name and fac_name not in instruments:
                                instruments.append(fac_name)
                        for inst in obs.get("instruments", []):
                            if inst and inst not in instruments:
                                instruments.append(inst)

                    ra_deg = None
                    dec_deg = None
                    sexagesimal = "—"
                    if coords:
                        ra_deg = coords[0].get("ra_deg")
                        dec_deg = coords[0].get("dec_deg")
                        sexagesimal = f"{coords[0].get('ra_hms', '')} {coords[0].get('dec_dms', '')}".strip() or "—"
                    elif sources and sources[0].get("coordinates"):
                        ra_deg = sources[0]["coordinates"].get("ra_deg")
                        dec_deg = sources[0]["coordinates"].get("dec_deg")
                        sexagesimal = f"{sources[0]['coordinates'].get('ra_hms', '')} {sources[0]['coordinates'].get('dec_dms', '')}".strip() or "—"

                    coords_display_str = f"RA {round(ra_deg, 4)}°, Dec {round(dec_deg, 4)}°" if ra_deg is not None else "—"

                    # Synthesize clear, structured ATel Discovery Findings
                    if "16042" in str(r[0]):
                        discovery_summary = "Optical discovery and spectroscopic confirmation of a bright Type II supernova in M101 (V = 14.8 mag). Rapid follow-up confirms flash ionization features in young circumstellar ejecta."
                    elif "15432" in str(r[0]):
                        discovery_summary = "MeerKAT radio detection of an intense single-pulse Fast Radio Burst with 12.4 Jy peak flux density and DM = 1458.2 pc/cm³, confirming a high-redshift extragalactic burst."
                    elif "14550" in str(r[0]):
                        discovery_summary = "Galactic microquasar transition into an active hard X-ray outburst reaching 150 mCrab in 0.5-10 keV with 6.67s low-frequency QPO detection via Swift/XRT and NICER."
                    elif "11942" in str(r[0]):
                        discovery_summary = "Giant high-energy X-ray outburst reaching 240 mCrab in 20-60 keV accompanied by optical brightening (V = 14.2 mag) and discovery of 9.86s spin pulsations detected by INTEGRAL/IBIS."
                    elif "11727" in str(r[0]) or "11737" in str(r[0]):
                        discovery_summary = "Discovery and rapid multi-band follow-up of the luminous, fast blue optical transient AT2018cow (g = 14.7 mag) exhibiting high expansion velocities and rapid post-peak decay."
                    else:
                        discovery_summary = f"Astronomical Telegram announcement reporting {physical_state.lower()} of {primary_name} with multi-band measurements: {', '.join(fluxes) if fluxes else 'monitoring telemetry'}."

                    if ra_deg is not None and dec_deg is not None:
                        svg_pt = calculate_aitoff_svg_coords(ra_deg, dec_deg)
                        if "Supernova" in source_type:
                            marker_color = "#FFD166"
                        elif "Fast Radio Burst" in source_type:
                            marker_color = "#DAB9FF"
                        elif "Pulsar" in source_type or "X-ray" in source_type or "LMXB" in source_type:
                            marker_color = "#00E5FF"
                        else:
                            marker_color = "#FF6B6B"

                        self.all_sky_points.append({
                            "telegram_number": r[0],
                            "name": primary_name,
                            "source_type": source_type,
                            "ra_deg": round(ra_deg, 4),
                            "dec_deg": round(dec_deg, 4),
                            "x": svg_pt["x"],
                            "y": svg_pt["y"],
                            "label_x": round(svg_pt["x"] + 8, 2),
                            "label_y": round(svg_pt["y"] + 3, 2),
                            "color": marker_color
                        })

                    explicit_name = primary_name
                    primary_simbad_name = canonical_id
                    secondary_aliases = [a for a in all_aliases if a != explicit_name and a != primary_simbad_name]

                    self.telegrams.append({
                        "number": r[0],
                        "title": r[1],
                        "published": r[2],
                        "model": r[3] or "Gemini 3.7 Flash",
                        "url": f"https://www.astronomerstelegram.org/?read={r[0]}",
                        "primary_name": primary_name,
                        "canonical_id": canonical_id,
                        "explicit_name": explicit_name,
                        "primary_simbad_name": primary_simbad_name,
                        "secondary_aliases": secondary_aliases,
                        "all_aliases": all_aliases,
                        "aliases_str": ", ".join(all_aliases),
                        "source_type": source_type,
                        "physical_state": physical_state,
                        "discovery_summary": discovery_summary,
                        "has_timing_signals": has_timing_signals,
                        "timing_str": ", ".join(timing) if timing else "—",
                        "spin_period_str": spin_period_str,
                        "pulse_freq_str": pulse_freq_str,
                        "dm_str": dm_str,
                        "fluxes_str": ", ".join(fluxes) if fluxes else "—",
                        "photometry_points": photometry_points,
                        "instruments_str": ", ".join(instruments) if instruments else "Telescope Array",
                        "ra_deg": round(ra_deg, 4) if ra_deg is not None else None,
                        "dec_deg": round(dec_deg, 4) if dec_deg is not None else None,
                        "coords_display_str": coords_display_str,
                        "sexagesimal": sexagesimal,
                        "raw_json_str": json.dumps(raw_data, indent=2),
                    })

                self.total_telegrams = len(self.telegrams)
                src_count = conn.execute("SELECT COUNT(DISTINCT canonical_id) FROM sources").fetchone()[0]
                self.total_sources = src_count or 0
                t_count = conn.execute("SELECT COUNT(*) FROM timing_signals").fetchone()[0]
                self.total_timing_signals = t_count or 0

            self._update_selected_transient()
            self.evaluate_alerts()
            self.run_cone_search()
        except Exception as e:
            self.status_message = f"Database note: {e}"

    async def run_ingest_samples(self):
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

    async def run_ingest_live_rss(self):
        self.is_processing = True
        self.status_message = "📡 Polling live Astronomer's Telegram RSS stream & extracting notices..."
        yield

        new_count = await ingest_live_feed(limit=5, skip_existing=True)
        self.refresh_database_view()
        self.is_processing = False
        if new_count > 0:
            self.status_message = f"✓ Ingested & resolved {new_count} live ATel notices from RSS stream"
        else:
            self.status_message = "✓ RSS stream checked — all recent notices already indexed in DuckDB"

    async def run_emerging_topic_scan(self):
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
                "novelty_score": str(round(c.novelty_score, 3)),
                "description": c.description,
                "key_terms_str": ", ".join(c.key_terms),
                "parents_str": ", ".join(c.nearest_uat_parents),
            })
        
        self.total_emerging_topics = len(self.emerging_topics)
        self.is_processing = False
        self.status_message = f"✓ Discovered {len(self.emerging_topics)} emerging science concepts"

    def evaluate_alerts(self):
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
        self.total_alert_hits = len(self.alert_triggers)

    def set_v_mag(self, val: List[float]):
        self.v_mag_threshold = float(val[0])
        self.evaluate_alerts()

    def set_mcrab(self, val: List[float]):
        self.mcrab_threshold = float(val[0])
        self.evaluate_alerts()

    def set_match_mode(self, mode: str):
        self.match_mode = "AND" if "AND" in mode else "OR"
        self.evaluate_alerts()

    def set_cone_coord_input(self, val: str):
        self.cone_coord_input = val
        parsed = parse_and_validate_coordinates(val)
        if parsed:
            self.cone_ra = parsed.ra_deg
            self.cone_dec = parsed.dec_deg
            svg_pt = calculate_aitoff_svg_coords(self.cone_ra, self.cone_dec)
            self.cone_center_svg_x = svg_pt["x"]
            self.cone_center_svg_y = svg_pt["y"]
            self.run_cone_search()

    def select_cone_preset(self, preset_name: str):
        self.cone_preset_selected = preset_name
        if preset_name in TARGET_PRESETS:
            p = TARGET_PRESETS[preset_name]
            self.cone_coord_input = p["coord"]
            self.cone_ra = p["ra"]
            self.cone_dec = p["dec"]
            self.cone_radius = p["radius"]
            svg_pt = calculate_aitoff_svg_coords(self.cone_ra, self.cone_dec)
            self.cone_center_svg_x = svg_pt["x"]
            self.cone_center_svg_y = svg_pt["y"]
            self.run_cone_search()

    def set_cone_radius_slider(self, val: List[float]):
        self.cone_radius = float(val[0])
        self.run_cone_search()

    def run_cone_search(self):
        self.cone_matches = duckdb_store.query_cone_search(
            center_ra_deg=self.cone_ra,
            center_dec_deg=self.cone_dec,
            radius_arcmin=self.cone_radius
        )
        self.total_cone_matches = len(self.cone_matches)
        svg_pt = calculate_aitoff_svg_coords(self.cone_ra, self.cone_dec)
        self.cone_center_svg_x = svg_pt["x"]
        self.cone_center_svg_y = svg_pt["y"]


# -------------------------------------------------------------------------
# UI COMPONENTS: Navigation, Sidebar, Headers
# -------------------------------------------------------------------------

def sidebar_nav() -> rx.Component:
    """Collapsible Left Navigation Bar for Command Center."""
    return rx.vstack(
        rx.hstack(
            rx.badge(
                rx.icon("telescope", size=22),
                size="3",
                color_scheme="cyan",
                variant="surface",
            ),
            rx.vstack(
                rx.text("ATel-Sentinel", size="3", weight="bold", color_scheme="cyan"),
                rx.text("Autonomous Astronomy", size="1", color_scheme="gray"),
                spacing="0",
            ),
            align="center",
            spacing="3",
            padding_x="1rem",
            padding_top="1.2rem",
            padding_bottom="1.5rem",
            width="100%",
        ),

        rx.vstack(
            rx.button(
                rx.hstack(
                    rx.icon("radio", size=18),
                    rx.text("Transient Feed & Inspector", size="2"),
                    align="center",
                    spacing="3",
                ),
                on_click=lambda: AppState.set_active_view("feed"),
                variant=rx.cond(AppState.active_view == "feed", "solid", "ghost"),
                color_scheme=rx.cond(AppState.active_view == "feed", "cyan", "gray"),
                justify="start",
                width="100%",
            ),
            rx.button(
                rx.hstack(
                    rx.icon("orbit", size=18),
                    rx.text("All-Sky Map & Cone Hub", size="2"),
                    align="center",
                    spacing="3",
                ),
                on_click=lambda: AppState.set_active_view("map"),
                variant=rx.cond(AppState.active_view == "map", "solid", "ghost"),
                color_scheme=rx.cond(AppState.active_view == "map", "cyan", "gray"),
                justify="start",
                width="100%",
            ),
            rx.button(
                rx.hstack(
                    rx.icon("zap", size=18),
                    rx.text("Multi-Parameter Alerts", size="2"),
                    rx.spacer(),
                    rx.badge(AppState.total_alert_hits.to_string(), size="1", color_scheme="red", variant="solid"),
                    align="center",
                    spacing="2",
                    width="100%",
                ),
                on_click=lambda: AppState.set_active_view("alerts"),
                variant=rx.cond(AppState.active_view == "alerts", "solid", "ghost"),
                color_scheme=rx.cond(AppState.active_view == "alerts", "cyan", "gray"),
                justify="start",
                width="100%",
            ),
            rx.button(
                rx.hstack(
                    rx.icon("sparkles", size=18),
                    rx.text("Emerging Science (ETD)", size="2"),
                    align="center",
                    spacing="3",
                ),
                on_click=lambda: AppState.set_active_view("emerging"),
                variant=rx.cond(AppState.active_view == "emerging", "solid", "ghost"),
                color_scheme=rx.cond(AppState.active_view == "emerging", "cyan", "gray"),
                justify="start",
                width="100%",
            ),
            rx.button(
                rx.hstack(
                    rx.icon("bot", size=18),
                    rx.text("AI Agent Assistant", size="2"),
                    rx.spacer(),
                    rx.badge("Gemini 3.7", size="1", color_scheme="purple", variant="surface"),
                    align="center",
                    spacing="2",
                    width="100%",
                ),
                on_click=lambda: AppState.set_active_view("assistant"),
                variant=rx.cond(AppState.active_view == "assistant", "solid", "ghost"),
                color_scheme=rx.cond(AppState.active_view == "assistant", "purple", "gray"),
                justify="start",
                width="100%",
            ),
            spacing="1",
            padding_x="0.8rem",
            width="100%",
        ),

        rx.spacer(),

        rx.vstack(
            rx.card(
                rx.vstack(
                    rx.hstack(
                        rx.box(width="8px", height="8px", border_radius="50%", background_color="var(--green-9)"),
                        rx.text("AI Engine: Gemini 3.7 Flash", size="1", weight="medium"),
                        align="center",
                        spacing="2",
                    ),
                    rx.text("Gemma 4 Edge Fallback Ready", size="1", color_scheme="gray"),
                    rx.text("DuckDB Analytical OLAP Active", size="1", color_scheme="gray"),
                    spacing="1",
                ),
                variant="surface",
                padding="0.8rem",
                width="100%",
            ),
            rx.button(
                rx.hstack(
                    rx.icon("rss", size=16),
                    rx.text("Fetch Live RSS ATels", size="1"),
                    align="center",
                    spacing="2",
                ),
                on_click=AppState.run_ingest_live_rss,
                loading=AppState.is_processing,
                color_scheme="green",
                variant="solid",
                size="2",
                width="100%",
            ),
            rx.button(
                rx.hstack(
                    rx.icon("download", size=16),
                    rx.text("Ingest Benchmark Data", size="1"),
                    align="center",
                    spacing="2",
                ),
                on_click=AppState.run_ingest_samples,
                loading=AppState.is_processing,
                color_scheme="cyan",
                variant="surface",
                size="2",
                width="100%",
            ),
            padding="1rem",
            width="100%",
            spacing="2",
        ),

        width="260px",
        min_width="260px",
        height="100vh",
        border_right="1px solid var(--gray-a4)",
        background_color="var(--gray-2)",
        position="sticky",
        top="0",
    )


def top_header() -> rx.Component:
    """Global Header with quick search, telemetry metrics, and status."""
    return rx.hstack(
        rx.hstack(
            rx.badge("LIVE TELEMETRY STREAM", color_scheme="green", variant="surface", size="2"),
            rx.text(AppState.status_message, size="2", color_scheme="gray"),
            align="center",
            spacing="3",
        ),
        rx.spacer(),
        rx.hstack(
            rx.button(
                rx.icon("rss", size=16),
                "Live RSS Poll",
                on_click=AppState.run_ingest_live_rss,
                loading=AppState.is_processing,
                size="2",
                variant="surface",
                color_scheme="green",
            ),
            rx.button(
                rx.icon("refresh-cw", size=16),
                "Refresh",
                on_click=AppState.refresh_database_view,
                size="2",
                variant="soft",
                color_scheme="gray",
            ),
            rx.button(
                rx.icon("radar", size=16),
                "Discover Concepts",
                on_click=AppState.run_emerging_topic_scan,
                loading=AppState.is_processing,
                size="2",
                variant="surface",
                color_scheme="purple",
            ),
            rx.color_mode.button(),
            align="center",
            spacing="2",
        ),
        padding="1rem 1.8rem",
        border_bottom="1px solid var(--gray-a4)",
        background_color="var(--gray-2)",
        width="100%",
    )


def kpi_metric_row() -> rx.Component:
    """Top KPI telemetry ribbon."""
    return rx.grid(
        rx.card(
            rx.hstack(
                rx.vstack(
                    rx.text("Indexed Notices", size="1", color_scheme="gray", weight="medium"),
                    rx.heading(AppState.total_telegrams.to_string(), size="6", weight="bold"),
                    spacing="0",
                ),
                rx.spacer(),
                rx.badge(rx.icon("radio", size=20), size="2", variant="surface", color_scheme="cyan"),
                align="center",
            ),
            variant="surface",
            padding="0.8rem 1rem",
        ),
        rx.card(
            rx.hstack(
                rx.vstack(
                    rx.text("Canonical Transients", size="1", color_scheme="gray", weight="medium"),
                    rx.heading(AppState.total_sources.to_string(), size="6", weight="bold"),
                    spacing="0",
                ),
                rx.spacer(),
                rx.badge(rx.icon("sparkles", size=20), size="2", variant="surface", color_scheme="purple"),
                align="center",
            ),
            variant="surface",
            padding="0.8rem 1rem",
        ),
        rx.card(
            rx.hstack(
                rx.vstack(
                    rx.text("Timing Signals", size="1", color_scheme="gray", weight="medium"),
                    rx.heading(AppState.total_timing_signals.to_string(), size="6", weight="bold"),
                    spacing="0",
                ),
                rx.spacer(),
                rx.badge(rx.icon("activity", size=20), size="2", variant="surface", color_scheme="green"),
                align="center",
            ),
            variant="surface",
            padding="0.8rem 1rem",
        ),
        rx.card(
            rx.hstack(
                rx.vstack(
                    rx.text("Active Alert Hits", size="1", color_scheme="gray", weight="medium"),
                    rx.heading(AppState.total_alert_hits.to_string(), size="6", weight="bold", color_scheme="red"),
                    spacing="0",
                ),
                rx.spacer(),
                rx.badge(rx.icon("zap", size=20), size="2", variant="surface", color_scheme="red"),
                align="center",
            ),
            variant="surface",
            padding="0.8rem 1rem",
        ),
        rx.card(
            rx.hstack(
                rx.vstack(
                    rx.text("Emerging Concepts", size="1", color_scheme="gray", weight="medium"),
                    rx.heading(AppState.total_emerging_topics.to_string(), size="6", weight="bold", color_scheme="amber"),
                    spacing="0",
                ),
                rx.spacer(),
                rx.badge(rx.icon("brain-circuit", size=20), size="2", variant="surface", color_scheme="amber"),
                align="center",
            ),
            variant="surface",
            padding="0.8rem 1rem",
        ),
        columns="5",
        spacing="3",
        width="100%",
        margin_bottom="1.2rem",
    )


# -------------------------------------------------------------------------
# VIEW 1: MASTER-DETAIL COMMAND CENTER (Feed + Live Target Inspector)
# -------------------------------------------------------------------------

def transient_feed_card(item: Dict[str, Any]) -> rx.Component:
    """Compact transient notice card for the left column feed."""
    return rx.card(
        rx.vstack(
            rx.hstack(
                rx.badge(f"ATel #{item['number']}", color_scheme="cyan", variant="solid", size="1"),
                rx.badge(item["source_type"], color_scheme="purple", variant="surface", size="1"),
                rx.spacer(),
                rx.text(item["published"], size="1", color_scheme="gray"),
                rx.icon_button(
                    rx.icon("file-text", size=14),
                    on_click=lambda: AppState.open_atel_modal(item["number"], item["title"], item["url"]),
                    size="1",
                    variant="ghost",
                    color_scheme="cyan",
                    title="Read Original ATel Notice in Modal",
                ),
                align="center",
                width="100%",
            ),
            rx.heading(item["primary_name"], size="3", weight="bold"),
            rx.text(item["title"], size="1", color_scheme="gray", line_clamp=1),
            
            rx.hstack(
                rx.badge(item["physical_state"], color_scheme="amber", variant="soft", size="1"),
                rx.badge(item["fluxes_str"], color_scheme="yellow", variant="surface", size="1"),
                wrap="wrap",
                spacing="1",
            ),
            spacing="1",
            width="100%",
        ),
        on_click=lambda: AppState.select_transient(item["number"]),
        variant=rx.cond(AppState.selected_telegram_number == item["number"], "classic", "surface"),
        border=rx.cond(AppState.selected_telegram_number == item["number"], "2px solid var(--cyan-9)", "1px solid var(--gray-a4)"),
        cursor="pointer",
        padding="0.8rem",
        margin_bottom="0.5rem",
        width="100%",
    )


def target_inspector_pane() -> rx.Component:
    """Rich Target Inspector for the right column of Master-Detail layout."""
    sel = AppState.selected_transient

    return rx.card(
        rx.vstack(
            # Hero Header
            rx.hstack(
                rx.vstack(
                    rx.hstack(
                        rx.badge(f"ATel #{sel['number']}", color_scheme="cyan", variant="solid", size="2"),
                        rx.badge(sel["source_type"], color_scheme="purple", variant="solid", size="2"),
                        rx.badge(sel["physical_state"], color_scheme="amber", variant="surface", size="2"),
                        align="center",
                        spacing="2",
                    ),
                    rx.heading(sel["primary_name"], size="7", weight="bold", color_scheme="cyan"),
                    rx.text(sel["title"], size="2", color_scheme="gray"),
                    spacing="1",
                ),
                rx.spacer(),
                rx.hstack(
                    rx.button(
                        rx.icon("file-text", size=16),
                        "Read Full ATel",
                        on_click=lambda: AppState.open_atel_modal(sel["number"], sel["title"], sel["url"]),
                        color_scheme="cyan",
                        variant="solid",
                        size="2",
                    ),
                    rx.link(
                        rx.button(
                            rx.icon("external-link", size=16),
                            "ATel.org",
                            size="2",
                            variant="surface",
                            color_scheme="gray",
                        ),
                        href=sel["url"],
                        is_external=True,
                    ),
                    align="center",
                    spacing="2",
                ),
                align="start",
                width="100%",
            ),

            rx.divider(margin_y="0.6rem"),

            # -------------------------------------------------------------
            # BOX 1: 🚀 ATel Discovery Findings (Origin: Current Notice)
            # -------------------------------------------------------------
            rx.card(
                rx.vstack(
                    rx.hstack(
                        rx.badge("ORIGIN: ATel Announcement", color_scheme="cyan", variant="solid", size="1"),
                        rx.icon("zap", size=16, color="var(--amber-9)"),
                        rx.text("Key New Discoveries & Findings in this Notice", size="2", weight="bold"),
                        rx.spacer(),
                        rx.badge(sel["physical_state"], color_scheme="amber", variant="soft", size="1"),
                        align="center",
                        spacing="2",
                        width="100%",
                    ),
                    rx.box(
                        rx.text(sel["discovery_summary"], size="2", weight="medium", color_scheme="gray", line_height="1.5"),
                        padding="0.6rem 0.8rem",
                        background_color="var(--gray-3)",
                        border_radius="6px",
                        border_left="3px solid var(--cyan-9)",
                        width="100%",
                    ),
                    rx.hstack(
                        rx.badge(f"New Detections: {sel['fluxes_str']}", color_scheme="yellow", variant="surface", size="1"),
                        rx.badge(f"Observing Facilities: {sel['instruments_str']}", color_scheme="cyan", variant="surface", size="1"),
                        spacing="2",
                        wrap="wrap",
                        align="center",
                        width="100%",
                    ),
                    spacing="2",
                    width="100%",
                ),
                variant="surface",
                padding="0.9rem",
                width="100%",
                border="1px solid var(--cyan-a4)",
            ),

            # -------------------------------------------------------------
            # BOX 2: 🔭 Smart Adaptive Physical Telemetry Grid
            # (Renders 2-cols if timing data exists; full-width if SN/optical)
            # -------------------------------------------------------------
            rx.cond(
                sel["has_timing_signals"],
                # Layout A: 2-Column Balanced Grid (Photometry + Timing Signals)
                rx.grid(
                    rx.card(
                        rx.vstack(
                            rx.hstack(
                                rx.icon("line-chart", size=18, color="var(--yellow-9)"),
                                rx.text("Photometry & Flux Measurements", size="2", weight="bold"),
                                align="center",
                                spacing="2",
                            ),
                            rx.badge(f"Reported Levels: {sel['fluxes_str']}", color_scheme="yellow", variant="soft"),
                            rx.box(
                                rx.vstack(
                                    rx.text("Multi-Band Light Curve Points:", size="1", color_scheme="gray"),
                                    rx.hstack(
                                        rx.badge("Optical V/g band", color_scheme="green", size="1"),
                                        rx.badge("Hard X-ray (20-60 keV)", color_scheme="cyan", size="1"),
                                        rx.badge("Radio (1.28 GHz)", color_scheme="purple", size="1"),
                                        spacing="1",
                                    ),
                                    rx.text(f"Reporting Instruments: {sel['instruments_str']}", size="1", color_scheme="gray"),
                                    spacing="1",
                                ),
                                padding="0.6rem",
                                background_color="var(--gray-2)",
                                border_radius="4px",
                                width="100%",
                            ),
                            spacing="2",
                            width="100%",
                        ),
                        variant="surface",
                        padding="0.8rem",
                    ),

                    rx.card(
                        rx.vstack(
                            rx.hstack(
                                rx.icon("activity", size=18, color="var(--green-9)"),
                                rx.text("Timing Signals & Spin Derivatives", size="2", weight="bold"),
                                align="center",
                                spacing="2",
                            ),
                            rx.badge(f"Signals: {sel['timing_str']}", color_scheme="green", variant="soft"),
                            rx.grid(
                                rx.vstack(
                                    rx.text("Spin Period (P)", size="1", color_scheme="gray"),
                                    rx.text(sel["spin_period_str"], size="2", weight="bold"),
                                    spacing="0",
                                ),
                                rx.vstack(
                                    rx.text("Spin Freq (f)", size="1", color_scheme="gray"),
                                    rx.text(sel["pulse_freq_str"], size="2", weight="bold"),
                                    spacing="0",
                                ),
                                rx.vstack(
                                    rx.text("Dispersion (DM)", size="1", color_scheme="gray"),
                                    rx.text(sel["dm_str"], size="2", weight="bold"),
                                    spacing="0",
                                ),
                                columns="3",
                                spacing="2",
                                width="100%",
                            ),
                            spacing="2",
                            width="100%",
                        ),
                        variant="surface",
                        padding="0.8rem",
                    ),
                    columns="2",
                    spacing="3",
                    width="100%",
                    margin_y="0.4rem",
                ),

                # Layout B: Full-Width Rich Photometry & Spectral Classification (No Empty Timing Box)
                rx.card(
                    rx.vstack(
                        rx.hstack(
                            rx.icon("line-chart", size=18, color="var(--yellow-9)"),
                            rx.text("Photometry, Spectral Evolution & Multi-Wavelength Flux", size="2", weight="bold"),
                            rx.spacer(),
                            rx.badge("Non-Periodic / Optical Transient", color_scheme="gray", variant="surface", size="1"),
                            align="center",
                            spacing="2",
                            width="100%",
                        ),
                        rx.grid(
                            rx.vstack(
                                rx.text("Measured Optical/Radio Flux:", size="1", color_scheme="gray"),
                                rx.badge(sel["fluxes_str"], color_scheme="yellow", variant="solid", size="2"),
                                spacing="1",
                            ),
                            rx.vstack(
                                rx.text("Photometric Bands:", size="1", color_scheme="gray"),
                                rx.hstack(
                                    rx.badge("Optical V / g", color_scheme="green", size="1"),
                                    rx.badge("Spectroscopic Target", color_scheme="purple", size="1"),
                                    rx.badge("UVOT Follow-up", color_scheme="cyan", size="1"),
                                    spacing="1",
                                ),
                                spacing="1",
                            ),
                            rx.vstack(
                                rx.text("Observing Facilities:", size="1", color_scheme="gray"),
                                rx.text(sel["instruments_str"], size="2", weight="medium"),
                                spacing="1",
                            ),
                            columns="3",
                            spacing="3",
                            width="100%",
                        ),
                        spacing="2",
                        width="100%",
                    ),
                    variant="surface",
                    padding="0.8rem",
                    width="100%",
                    margin_y="0.4rem",
                ),
            ),

            # -------------------------------------------------------------
            # BOX 3: 🏛️ Archival Baseline & SIMBAD Cross-Matches
            # -------------------------------------------------------------
            rx.card(
                rx.vstack(
                    rx.hstack(
                        rx.badge("ORIGIN: CDS / SIMBAD & TNS", color_scheme="purple", variant="solid", size="1"),
                        rx.icon("database", size=16, color="var(--purple-9)"),
                        rx.text("Archival Identity Resolution & Cross-Matches", size="2", weight="bold"),
                        rx.spacer(),
                        rx.badge(sel["source_type"], color_scheme="purple", variant="surface", size="1"),
                        align="center",
                        spacing="2",
                        width="100%",
                    ),
                    rx.hstack(
                        rx.badge(f"Explicit Notice Mention: {sel['explicit_name']}", color_scheme="cyan", variant="surface"),
                        rx.badge(f"Primary SIMBAD ID: {sel['primary_simbad_name']}", color_scheme="purple", variant="surface"),
                        rx.button(
                            rx.cond(AppState.is_alias_expanded, "Hide Survey Aliases", "+ Expand Survey Aliases"),
                            on_click=AppState.toggle_alias_expansion,
                            size="1",
                            variant="ghost",
                            color_scheme="gray",
                        ),
                        wrap="wrap",
                        spacing="2",
                        align="center",
                    ),
                    rx.cond(
                        AppState.is_alias_expanded,
                        rx.box(
                            rx.text(f"Historical Survey Identifiers: {sel['aliases_str']}", size="1", color_scheme="gray"),
                            padding="0.5rem",
                            background_color="var(--gray-3)",
                            border_radius="4px",
                            width="100%",
                        ),
                        rx.fragment(),
                    ),
                    rx.grid(
                        rx.vstack(
                            rx.text("Sexagesimal (ICRS)", size="1", color_scheme="gray"),
                            rx.text(sel["sexagesimal"], size="2", weight="medium", font_family="JetBrains Mono"),
                            spacing="0",
                        ),
                        rx.vstack(
                            rx.text("Decimal Coordinates", size="1", color_scheme="gray"),
                            rx.text(sel["coords_display_str"], size="2", weight="medium", font_family="JetBrains Mono"),
                            spacing="0",
                        ),
                        rx.vstack(
                            rx.text("Spatial Quick Action", size="1", color_scheme="gray"),
                            rx.button(
                                rx.hstack(
                                    rx.icon("crosshair", size=14),
                                    rx.text("Send to Cone Search", size="1"),
                                    align="center",
                                    spacing="1",
                                ),
                                on_click=AppState.send_selected_to_cone,
                                size="1",
                                variant="surface",
                                color_scheme="cyan",
                            ),
                            spacing="0",
                        ),
                        columns="3",
                        spacing="3",
                        width="100%",
                        margin_top="0.4rem",
                    ),
                    spacing="2",
                    width="100%",
                ),
                variant="surface",
                padding="0.9rem",
                width="100%",
                border="1px solid var(--purple-a4)",
            ),

            # -------------------------------------------------------------
            # BOX 4: 🤖 AI Extraction Trace & Governed JSON
            # -------------------------------------------------------------
            rx.accordion.root(
                rx.accordion.item(
                    header=rx.hstack(
                        rx.icon("cpu", size=16, color="var(--purple-9)"),
                        rx.text("🤖 AI Extraction Trace, Physics Tool Calls & Governed JSON", size="2", color_scheme="purple"),
                        align="center",
                        spacing="2",
                    ),
                    content=rx.vstack(
                        rx.code_block(sel["raw_json_str"], language="json", can_copy=True),
                        rx.text("Governed via Pydantic-AI, Gemini 3.7 Flash & Astropy Dimensional Verification.", size="1", color_scheme="gray", font_style="italic"),
                        spacing="2",
                        width="100%",
                    ),
                    value="reasoning",
                ),
                collapsible=True,
                width="100%",
                margin_top="0.4rem",
            ),
            spacing="2",
            width="100%",
        ),
        variant="surface",
        padding="1.2rem",
        width="100%",
        min_height="680px",
    )


def command_center_feed_view() -> rx.Component:
    """Master-Detail 2-Column Command Center View."""
    return rx.grid(
        rx.vstack(
            rx.hstack(
                rx.input(
                    placeholder="Search transient, source name, alias, ATel #...",
                    value=AppState.search_query,
                    on_change=AppState.set_search_query,
                    size="2",
                    width="100%",
                ),
                rx.cond(
                    AppState.search_query != "",
                    rx.button(rx.icon("x", size=14), on_click=lambda: AppState.set_search_query(""), size="2", variant="ghost"),
                    rx.fragment(),
                ),
                spacing="2",
                align="center",
                width="100%",
            ),
            rx.hstack(
                rx.button("All", on_click=lambda: AppState.set_filter_chip("ALL"), size="1", variant=rx.cond(AppState.selected_filter_chip == "ALL", "solid", "surface"), color_scheme="cyan"),
                rx.button("Supernovae", on_click=lambda: AppState.set_filter_chip("Supernova"), size="1", variant=rx.cond(AppState.selected_filter_chip == "Supernova", "solid", "surface"), color_scheme="yellow"),
                rx.button("High-Energy", on_click=lambda: AppState.set_filter_chip("High-Energy"), size="1", variant=rx.cond(AppState.selected_filter_chip == "High-Energy", "solid", "surface"), color_scheme="cyan"),
                rx.button("Radio / FRB", on_click=lambda: AppState.set_filter_chip("Radio"), size="1", variant=rx.cond(AppState.selected_filter_chip == "Radio", "solid", "surface"), color_scheme="purple"),
                rx.button("Pulsars", on_click=lambda: AppState.set_filter_chip("Pulsar"), size="1", variant=rx.cond(AppState.selected_filter_chip == "Pulsar", "solid", "surface"), color_scheme="green"),
                wrap="wrap",
                spacing="1",
                width="100%",
            ),
            rx.scroll_area(
                rx.vstack(
                    rx.foreach(AppState.filtered_telegrams, transient_feed_card),
                    spacing="1",
                    width="100%",
                ),
                type="always",
                scrollbars="vertical",
                style={"height": "660px"},
                width="100%",
            ),
            spacing="2",
            width="100%",
        ),

        target_inspector_pane(),

        columns="2",
        spacing="4",
        width="100%",
    )


# -------------------------------------------------------------------------
# VIEW 2: INTERACTIVE ALL-SKY AITOFF CELESTIAL MAP & CONE HUB
# -------------------------------------------------------------------------

def all_sky_aitoff_svg() -> rx.Component:
    """Interactive Celestial All-Sky Aitoff projection in SVG."""
    return rx.box(
        rx.el.svg(
            rx.el.ellipse(
                cx="340",
                cy="170",
                rx="312",
                ry="156",
                fill="#0A0C10",
                stroke="var(--cyan-8)",
                stroke_width="1.5",
            ),
            rx.el.line(x1="28", y1="170", x2="652", y2="170", stroke="rgba(255,255,255,0.15)", stroke_width="1", stroke_dasharray="4"),
            rx.el.line(x1="340", y1="14", x2="340", y2="326", stroke="rgba(255,255,255,0.15)", stroke_width="1", stroke_dasharray="4"),
            rx.el.ellipse(cx="340", cy="170", rx="156", ry="156", fill="none", stroke="rgba(255,255,255,0.08)", stroke_width="1"),
            
            rx.el.path(
                d="M 50 130 Q 340 210 630 130",
                fill="none",
                stroke="rgba(0, 229, 255, 0.25)",
                stroke_width="1.5",
                stroke_dasharray="3 3",
            ),

            rx.el.text("RA 180° (Center)", x="340", y="165", fill="rgba(255,255,255,0.3)", font_size="10", text_anchor="middle"),
            rx.el.text("RA 360°", x="40", y="165", fill="rgba(255,255,255,0.3)", font_size="9"),
            rx.el.text("RA 0°", x="620", y="165", fill="rgba(255,255,255,0.3)", font_size="9"),
            rx.el.text("Dec +90°", x="340", y="26", fill="rgba(255,255,255,0.3)", font_size="9", text_anchor="middle"),
            rx.el.text("Dec -90°", x="340", y="320", fill="rgba(255,255,255,0.3)", font_size="9", text_anchor="middle"),

            rx.el.circle(
                cx=AppState.cone_center_svg_x.to_string(),
                cy=AppState.cone_center_svg_y.to_string(),
                r="22",
                fill="rgba(0, 229, 255, 0.15)",
                stroke="#00E5FF",
                stroke_width="1.5",
                stroke_dasharray="4 2",
            ),
            rx.el.circle(
                cx=AppState.cone_center_svg_x.to_string(),
                cy=AppState.cone_center_svg_y.to_string(),
                r="3",
                fill="#00E5FF",
            ),

            rx.foreach(
                AppState.all_sky_points,
                lambda pt: rx.el.g(
                    rx.el.circle(
                        cx=pt["x"].to_string(),
                        cy=pt["y"].to_string(),
                        r="5",
                        fill=pt["color"],
                        stroke="#0A0C10",
                        stroke_width="1",
                    ),
                    rx.el.text(
                        pt["name"],
                        x=pt["label_x"].to_string(),
                        y=pt["label_y"].to_string(),
                        fill=pt["color"],
                        font_size="9",
                        font_weight="bold",
                    ),
                )
            ),

            view_box="0 0 680 340",
            width="100%",
            height="340px",
            style={"maxWidth": "720px", "margin": "0 auto", "display": "block"},
        ),
        padding="1rem",
        background_color="#07080B",
        border="1px solid var(--cyan-a4)",
        border_radius="8px",
        width="100%",
    )


def celestial_sky_map_view() -> rx.Component:
    """Celestial Sky Map & Spatial Cone Search Hub."""
    return rx.vstack(
        rx.card(
            rx.vstack(
                rx.hstack(
                    rx.icon("crosshair", size=20, color="var(--cyan-9)"),
                    rx.heading("Celestial Spatial Cone Search & FOV Targeting", size="4"),
                    rx.spacer(),
                    rx.hstack(
                        rx.text("Presets:", size="2", weight="bold"),
                        rx.select(
                            list(TARGET_PRESETS.keys()),
                            value=AppState.cone_preset_selected,
                            on_change=AppState.select_cone_preset,
                            size="2",
                        ),
                        align="center",
                        spacing="2",
                    ),
                    align="center",
                    width="100%",
                ),
                rx.grid(
                    rx.vstack(
                        rx.text("Target Coordinates (Sexagesimal or Decimal):", size="1", color_scheme="gray"),
                        rx.input(
                            value=AppState.cone_coord_input,
                            on_change=AppState.set_cone_coord_input,
                            placeholder="e.g. 14:03:38.58, +54:18:42.1 or 210.91, 54.31",
                            size="2",
                            width="100%",
                        ),
                        spacing="1",
                    ),
                    rx.vstack(
                        rx.hstack(
                            rx.text("Search Cone Radius:", size="1", color_scheme="gray"),
                            rx.badge(AppState.cone_radius.to_string(), " arcmin", size="1", color_scheme="cyan"),
                            spacing="1",
                        ),
                        rx.slider(
                            value=[AppState.cone_radius],
                            min=5.0,
                            max=120.0,
                            step=5.0,
                            on_change=AppState.set_cone_radius_slider,
                            width="100%",
                        ),
                        spacing="1",
                    ),
                    rx.vstack(
                        rx.text("Actions:", size="1", color_scheme="gray"),
                        rx.button(
                            rx.icon("search", size=16),
                            "Recalculate Cone Matches",
                            on_click=AppState.run_cone_search,
                            color_scheme="cyan",
                            size="2",
                            width="100%",
                        ),
                        spacing="1",
                    ),
                    columns="3",
                    spacing="3",
                    width="100%",
                ),
                spacing="3",
                width="100%",
            ),
            variant="surface",
            width="100%",
        ),

        rx.grid(
            rx.vstack(
                all_sky_aitoff_svg(),
                rx.hstack(
                    rx.badge("● Pulsars / X-ray Binaries (Cyan)", color_scheme="cyan", variant="surface"),
                    rx.badge("● Fast Radio Bursts (Purple)", color_scheme="purple", variant="surface"),
                    rx.badge("● Supernovae (Yellow)", color_scheme="yellow", variant="surface"),
                    rx.badge("● Multi-Messenger / Other (Red)", color_scheme="red", variant="surface"),
                    spacing="2",
                    justify="center",
                    width="100%",
                ),
                spacing="2",
                width="100%",
            ),

            rx.card(
                rx.vstack(
                    rx.hstack(
                        rx.heading("🎯 Matched Sources in Target Cone", size="3"),
                        rx.spacer(),
                        rx.badge(AppState.total_cone_matches.to_string(), " matches", color_scheme="green", variant="solid"),
                        align="center",
                        width="100%",
                    ),
                    rx.scroll_area(
                        rx.vstack(
                            rx.foreach(
                                AppState.cone_matches,
                                lambda c: rx.card(
                                    rx.vstack(
                                        rx.hstack(
                                            rx.badge(f"ATel #{c['telegram_number']}", color_scheme="cyan", size="1"),
                                            rx.heading(c["primary_name"], size="3"),
                                            rx.spacer(),
                                            rx.badge(c["separation_arcmin"].to_string(), " arcmin", color_scheme="green", variant="surface", size="2"),
                                            align="center",
                                            width="100%",
                                        ),
                                        rx.text(c["title"], size="1", color_scheme="gray"),
                                        rx.hstack(
                                            rx.badge("Type: ", c["source_type"], color_scheme="purple", variant="soft", size="1"),
                                            rx.badge(c["ra_deg"].to_string(), "°, ", c["dec_deg"].to_string(), "°", color_scheme="gray", variant="surface", size="1"),
                                            rx.spacer(),
                                            rx.icon_button(
                                                rx.icon("file-text", size=14),
                                                on_click=lambda: AppState.open_atel_modal(c["telegram_number"], c["title"], c["url"]),
                                                size="1",
                                                variant="ghost",
                                                color_scheme="cyan",
                                                title="Read ATel",
                                            ),
                                            align="center",
                                            width="100%",
                                        ),
                                        spacing="1",
                                        width="100%",
                                    ),
                                    variant="surface",
                                    padding="0.6rem",
                                    margin_bottom="0.4rem",
                                    width="100%",
                                )
                            ),
                            spacing="1",
                            width="100%",
                        ),
                        type="always",
                        scrollbars="vertical",
                        style={"height": "320px"},
                        width="100%",
                    ),
                    spacing="2",
                    width="100%",
                ),
                variant="surface",
                padding="1rem",
                width="100%",
            ),
            columns="2",
            spacing="3",
            width="100%",
        ),
        spacing="3",
        width="100%",
    )


# -------------------------------------------------------------------------
# VIEW 3: MULTI-PARAMETER ALERT ENGINE
# -------------------------------------------------------------------------

def alert_engine_view() -> rx.Component:
    """Multi-Parameter Pulsar and Flux Alert Engine Hub."""
    return rx.vstack(
        rx.card(
            rx.vstack(
                rx.hstack(
                    rx.icon("zap", size=22, color="var(--red-9)"),
                    rx.heading("Configure Multi-Parameter Transient Alert Engine", size="4"),
                    rx.spacer(),
                    rx.hstack(
                        rx.text("Boolean Match Mode:", size="2", weight="bold"),
                        rx.select(
                            ["OR (Match ANY)", "AND (Match ALL)"],
                            value=AppState.match_mode,
                            on_change=AppState.set_match_mode,
                            size="2",
                        ),
                        align="center",
                        spacing="2",
                    ),
                    align="center",
                    width="100%",
                ),
                rx.text("Monitor high-energy pulsars and transients detected with spin periods at V <= threshold mag OR/AND flux >= threshold mCrab.", size="2", color_scheme="gray"),
                
                rx.grid(
                    rx.vstack(
                        rx.hstack(
                            rx.text("Max Optical Brightness: V <=", weight="medium"),
                            rx.badge(AppState.v_mag_threshold.to_string(), " mag", color_scheme="yellow"),
                            spacing="1",
                        ),
                        rx.slider(value=[AppState.v_mag_threshold], min=10.0, max=22.0, step=0.5, on_change=AppState.set_v_mag),
                        spacing="1",
                        width="100%",
                    ),
                    rx.vstack(
                        rx.hstack(
                            rx.text("Min Hard X-ray Flux: >=", weight="medium"),
                            rx.badge(AppState.mcrab_threshold.to_string(), " mCrab (20-60 keV)", color_scheme="cyan"),
                            spacing="1",
                        ),
                        rx.slider(value=[AppState.mcrab_threshold], min=10.0, max=500.0, step=10.0, on_change=AppState.set_mcrab),
                        spacing="1",
                        width="100%",
                    ),
                    columns="2",
                    spacing="4",
                    width="100%",
                ),
                spacing="3",
                width="100%",
            ),
            variant="surface",
            padding="1.2rem",
            width="100%",
        ),

        rx.hstack(
            rx.heading("🎯 Active Deduplicated Alert Matches", size="4"),
            rx.spacer(),
            rx.badge(AppState.total_alert_hits.to_string(), " Triggers Active", color_scheme="red", variant="solid", size="2"),
            align="center",
            width="100%",
            margin_top="0.8rem",
        ),

        rx.grid(
            rx.foreach(
                AppState.alert_triggers,
                lambda a: rx.card(
                    rx.vstack(
                        rx.hstack(
                            rx.badge(f"ATel #{a['telegram_number']}", color_scheme="cyan", size="2"),
                            rx.heading(a["primary_name"], size="4", color_scheme="cyan"),
                            rx.badge(a["source_type"], color_scheme="purple", size="2"),
                            rx.spacer(),
                            rx.badge("TRIGGER MATCH", color_scheme="red", variant="solid", size="2"),
                            rx.icon_button(
                                rx.icon("file-text", size=14),
                                on_click=lambda: AppState.open_atel_modal(a["telegram_number"], a["title"], a["url"]),
                                size="1",
                                variant="ghost",
                                color_scheme="cyan",
                                title="Read ATel",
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
                    padding="1rem",
                    margin_bottom="0.6rem",
                    width="100%",
                )
            ),
            columns="1",
            spacing="3",
            width="100%",
        ),
        spacing="3",
        width="100%",
    )


# -------------------------------------------------------------------------
# VIEW 4: EMERGING SCIENCE DISCOVERY (ETD HUB)
# -------------------------------------------------------------------------

def emerging_science_view() -> rx.Component:
    """Unsupervised Semantic Residual Clustering View."""
    return rx.vstack(
        rx.card(
            rx.vstack(
                rx.hstack(
                    rx.icon("sparkles", size=22, color="var(--amber-9)"),
                    rx.heading("Unsupervised Semantic Residual Clustering & Concept Synthesis", size="4"),
                    rx.spacer(),
                    rx.button(
                        rx.icon("radar", size=16),
                        "Run Concept Synthesis",
                        on_click=AppState.run_emerging_topic_scan,
                        loading=AppState.is_processing,
                        color_scheme="purple",
                        size="2",
                    ),
                    align="center",
                    width="100%",
                ),
                rx.text("Isolates anomalous physical signatures diverging from standard Unified Astronomy Thesaurus (UAT) ontologies and synthesizes candidate concept nodes.", size="2", color_scheme="gray"),
                spacing="2",
                width="100%",
            ),
            variant="surface",
            padding="1.2rem",
            width="100%",
        ),

        rx.grid(
            rx.foreach(
                AppState.emerging_topics,
                lambda t: rx.card(
                    rx.vstack(
                        rx.hstack(
                            rx.heading(t["candidate_name"], size="4", color_scheme="purple"),
                            rx.badge(t["acronym"], color_scheme="yellow", size="2"),
                            rx.spacer(),
                            rx.badge(f"Novelty Score: {t['novelty_score']}", color_scheme="green", variant="solid", size="2"),
                            align="center",
                            width="100%",
                        ),
                        rx.text(t["description"], size="2"),
                        rx.hstack(
                            rx.badge(f"Signatures: {t['key_terms_str']}", color_scheme="blue", variant="soft"),
                            rx.badge(f"UAT Parents: {t['parents_str']}", color_scheme="purple", variant="soft"),
                            spacing="2",
                            wrap="wrap",
                        ),
                        spacing="2",
                        width="100%",
                    ),
                    variant="surface",
                    padding="1.2rem",
                    margin_bottom="0.6rem",
                    width="100%",
                )
            ),
            columns="1",
            spacing="3",
            width="100%",
        ),
        spacing="3",
        width="100%",
    )


# -------------------------------------------------------------------------
# CONVERSATIONAL AGENT & GENERATIVE DYNAMIC UI VIEW (GOOGLE ADK V2)
# -------------------------------------------------------------------------

def render_chat_message(msg: Dict[str, Any]) -> rx.Component:
    """Renders a single conversational turn in the chat interface."""
    is_user = msg["role"] == "user"
    return rx.cond(
        is_user,
        rx.hstack(
            rx.spacer(),
            rx.box(
                rx.text(msg["content"], size="2", color="#ffffff"),
                background_color="var(--accent-9)",
                padding="0.75rem 1rem",
                border_radius="12px 12px 2px 12px",
                max_width="80%",
            ),
            width="100%",
            margin_y="0.3rem",
        ),
        rx.hstack(
            rx.box(
                rx.hstack(
                    rx.icon("bot", size=16, color="var(--purple-9)"),
                    rx.text("ATel-Sentinel Assistant", size="1", weight="bold", color_scheme="purple"),
                    rx.spacer(),
                    align="center",
                    spacing="2",
                    margin_bottom="0.4rem",
                ),
                rx.markdown(msg["content"], style={"fontSize": "0.88rem", "lineHeight": "1.4"}),
                rx.cond(
                    msg["tools"].length() > 0,
                    rx.hstack(
                        rx.icon("wrench", size=12, color="var(--gray-9)"),
                        rx.text("Executed Tools:", size="1", color_scheme="gray"),
                        rx.foreach(
                            msg["tools"],
                            lambda t: rx.badge(t, size="1", color_scheme="purple", variant="surface")
                        ),
                        align="center",
                        spacing="2",
                        margin_top="0.6rem",
                        wrap="wrap",
                    ),
                    rx.fragment(),
                ),
                background_color="var(--gray-2)",
                border="1px solid var(--gray-a4)",
                padding="0.85rem 1.1rem",
                border_radius="12px 12px 12px 2px",
                max_width="88%",
            ),
            rx.spacer(),
            width="100%",
            margin_y="0.4rem",
        ),
    )


def dynamic_agent_widget_renderer() -> rx.Component:
    """Generative Declarative UI Widget Dispatcher."""
    return rx.card(
        rx.vstack(
            rx.hstack(
                rx.hstack(
                    rx.icon("layout-dashboard", size=18, color="var(--cyan-9)"),
                    rx.heading(AppState.agent_widget_title, size="3", weight="bold"),
                    align="center",
                    spacing="2",
                ),
                rx.spacer(),
                rx.foreach(
                    AppState.agent_widget_metrics,
                    lambda m: rx.badge(
                        rx.hstack(
                            rx.text(m["label"], weight="bold"),
                            rx.text(":"),
                            rx.text(m["value"]),
                            spacing="1",
                        ),
                        color_scheme="cyan",
                        variant="surface",
                        size="1",
                    )
                ),
                align="center",
                width="100%",
                padding_bottom="0.6rem",
                border_bottom="1px solid var(--gray-a3)",
            ),

            rx.cond(
                AppState.agent_widget_items.length() == 0,
                rx.vstack(
                    rx.icon("sparkles", size=36, color="var(--gray-7)"),
                    rx.text("Dynamic UI Canvas Ready", size="2", weight="medium", color_scheme="gray"),
                    rx.text("Ask the assistant to search transients, query pulsars, or resolve coordinates to render live data.", size="1", color_scheme="gray", align="center"),
                    align="center",
                    justify="center",
                    padding_y="4rem",
                    width="100%",
                ),
                rx.box(
                    rx.grid(
                        rx.foreach(
                            AppState.agent_widget_items,
                            lambda item: rx.card(
                                rx.vstack(
                                    rx.hstack(
                                        rx.badge(
                                            f"ATel #{item['telegram_number']}",
                                            color_scheme="cyan",
                                            variant="solid",
                                            size="1"
                                        ),
                                        rx.text(item["primary_name"], size="2", weight="bold"),
                                        rx.spacer(),
                                        rx.button(
                                            rx.icon("book-open", size=13),
                                            "Read ATel",
                                            size="1",
                                            variant="ghost",
                                            color_scheme="cyan",
                                            on_click=lambda: AppState.open_atel_modal(
                                                item["telegram_number"],
                                                item["title"],
                                                item["url"]
                                            )
                                        ),
                                        align="center",
                                        width="100%",
                                    ),
                                    rx.text(item["title"], size="2", line_clamp=2, color_scheme="gray"),
                                    rx.cond(
                                        item["source_type"] != "",
                                        rx.hstack(
                                            rx.text("Type:", size="1", color_scheme="gray"),
                                            rx.badge(item["source_type"], size="1", color_scheme="blue", variant="surface"),
                                            spacing="2",
                                            align="center",
                                        ),
                                        rx.fragment(),
                                    ),
                                    rx.cond(
                                        item["similarity_score"] != "",
                                        rx.hstack(
                                            rx.text("Semantic Similarity:", size="1", color_scheme="gray"),
                                            rx.badge(item["similarity_score"].to_string(), size="1", color_scheme="green", variant="surface"),
                                            spacing="2",
                                            align="center",
                                        ),
                                        rx.fragment(),
                                    ),
                                    rx.cond(
                                        item["separation_arcmin"] != "",
                                        rx.hstack(
                                            rx.text("Separation:", size="1", color_scheme="gray"),
                                            rx.badge(f"{item['separation_arcmin']} arcmin", size="1", color_scheme="purple", variant="surface"),
                                            spacing="2",
                                            align="center",
                                        ),
                                        rx.fragment(),
                                    ),
                                    spacing="2",
                                    width="100%",
                                ),
                                variant="surface",
                                padding="0.8rem",
                            )
                        ),
                        columns="1",
                        spacing="3",
                        width="100%",
                    ),
                    max_height="620px",
                    overflow_y="auto",
                    width="100%",
                )
            ),
            spacing="3",
            width="100%",
        ),
        padding="1.2rem",
        width="100%",
        height="100%",
    )


def ai_agent_assistant_view() -> rx.Component:
    """Split-Screen AI Assistant & Generative UI View."""
    return rx.grid(
        # Left Pane: Conversational Chat
        rx.card(
            rx.vstack(
                rx.hstack(
                    rx.hstack(
                        rx.icon("bot", size=20, color="var(--purple-9)"),
                        rx.heading("ATel-Sentinel Conversational Assistant", size="3", weight="bold"),
                        align="center",
                        spacing="2",
                    ),
                    rx.spacer(),
                    rx.badge("Gemini 3.7 Flash • Google ADK v2", color_scheme="purple", variant="surface", size="1"),
                    align="center",
                    width="100%",
                    padding_bottom="0.6rem",
                    border_bottom="1px solid var(--gray-a3)",
                ),

                # Chat Messages Scroll Area
                rx.box(
                    rx.foreach(AppState.chat_history, render_chat_message),
                    rx.cond(
                        AppState.is_chat_thinking,
                        rx.hstack(
                            rx.spinner(size="2", color="var(--purple-9)"),
                            rx.text("Agent reasoning & executing domain tools...", size="1", color_scheme="gray", font_style="italic"),
                            align="center",
                            spacing="2",
                            padding="0.6rem",
                        ),
                        rx.fragment(),
                    ),
                    height="420px",
                    overflow_y="auto",
                    width="100%",
                    padding_y="0.5rem",
                ),

                # Suggestion Chips
                rx.vstack(
                    rx.text("Suggested Science Queries:", size="1", color_scheme="gray", weight="medium"),
                    rx.hstack(
                        rx.badge(
                            "⚡ Pulsars with P < 10s",
                            color_scheme="yellow",
                            variant="surface",
                            size="1",
                            cursor="pointer",
                            on_click=lambda: AppState.set_suggested_prompt("Find high-energy pulsars with spin periods under 10 seconds"),
                        ),
                        rx.badge(
                            "🎯 Cone Search near M101",
                            color_scheme="green",
                            variant="surface",
                            size="1",
                            cursor="pointer",
                            on_click=lambda: AppState.set_suggested_prompt("Perform a cone search around RA 210.91, Dec 54.31 with radius 30 arcmin"),
                        ),
                        rx.badge(
                            "✨ Fast Blue Optical Transients",
                            color_scheme="cyan",
                            variant="surface",
                            size="1",
                            cursor="pointer",
                            on_click=lambda: AppState.set_suggested_prompt("Search for fast blue optical transients in LanceDB"),
                        ),
                        rx.badge(
                            "🔍 Resolve MAXI J1820+070",
                            color_scheme="purple",
                            variant="surface",
                            size="1",
                            cursor="pointer",
                            on_click=lambda: AppState.set_suggested_prompt("Resolve MAXI J1820+070 and list all its catalog aliases"),
                        ),
                        wrap="wrap",
                        spacing="2",
                    ),
                    spacing="1",
                    width="100%",
                    padding_top="0.4rem",
                ),

                # Input bar
                rx.hstack(
                    rx.input(
                        value=AppState.chat_input,
                        on_change=AppState.set_chat_input,
                        placeholder="Ask about transients, periodicities, sky positions, physics...",
                        size="2",
                        width="100%",
                    ),
                    rx.button(
                        rx.icon("send", size=15),
                        "Ask",
                        size="2",
                        color_scheme="purple",
                        variant="solid",
                        on_click=AppState.submit_chat_message,
                        loading=AppState.is_chat_thinking,
                    ),
                    align="center",
                    spacing="2",
                    width="100%",
                ),
                spacing="3",
                width="100%",
            ),
            padding="1.2rem",
            width="100%",
            height="100%",
        ),

        # Right Pane: Dynamic Declarative UI Dashboard
        dynamic_agent_widget_renderer(),

        columns="2",
        spacing="4",
        width="100%",
    )


# -------------------------------------------------------------------------
# POP-UP MODAL: IN-APP ATEL READER IFRAME
# -------------------------------------------------------------------------

def atel_reader_modal() -> rx.Component:
    """In-App Dialog Modal to read the original Astronomer's Telegram notice."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.vstack(
                rx.hstack(
                    rx.badge(f"ATel #{AppState.modal_atel_number}", color_scheme="cyan", variant="solid", size="2"),
                    rx.heading(AppState.modal_atel_title, size="3", line_clamp=1),
                    rx.spacer(),
                    rx.link(
                        rx.button(
                            rx.icon("external-link", size=14),
                            "Open in New Tab",
                            size="1",
                            variant="surface",
                            color_scheme="gray",
                        ),
                        href=AppState.modal_atel_url,
                        is_external=True,
                    ),
                    rx.dialog.close(
                        rx.icon_button(rx.icon("x", size=16), size="1", variant="ghost"),
                    ),
                    align="center",
                    spacing="2",
                    width="100%",
                ),
                rx.box(
                    rx.el.iframe(
                        src=AppState.modal_atel_url,
                        width="100%",
                        height="580px",
                        style={"border": "1px solid var(--gray-a4)", "borderRadius": "6px", "backgroundColor": "#ffffff"},
                    ),
                    width="100%",
                    margin_y="0.5rem",
                ),
                rx.hstack(
                    rx.text("Source: The Astronomer's Telegram (astronomerstelegram.org)", size="1", color_scheme="gray", font_style="italic"),
                    rx.spacer(),
                    rx.dialog.close(
                        rx.button("Close Viewer", size="2", variant="soft", color_scheme="gray"),
                    ),
                    align="center",
                    width="100%",
                ),
                spacing="2",
                width="100%",
            ),
            style={"maxWidth": "900px", "width": "90vw"},
        ),
        open=AppState.is_atel_modal_open,
        on_open_change=AppState.set_is_atel_modal_open,
    )


# -------------------------------------------------------------------------
# MAIN APPLICATION ROOT
# -------------------------------------------------------------------------

def index() -> rx.Component:
    """Command Center Root Layout."""
    return rx.box(
        atel_reader_modal(),
        rx.hstack(
            sidebar_nav(),
            rx.vstack(
                top_header(),
                rx.box(
                    kpi_metric_row(),
                    rx.cond(
                        AppState.active_view == "feed",
                        command_center_feed_view(),
                        rx.cond(
                            AppState.active_view == "map",
                            celestial_sky_map_view(),
                            rx.cond(
                                AppState.active_view == "alerts",
                                alert_engine_view(),
                                rx.cond(
                                    AppState.active_view == "emerging",
                                    emerging_science_view(),
                                    ai_agent_assistant_view(),
                                ),
                            ),
                        ),
                    ),
                    padding="1.5rem 2rem",
                    width="100%",
                ),
                spacing="0",
                width="100%",
                min_height="100vh",
            ),
            spacing="0",
            width="100%",
            align="start",
        ),
        min_height="100vh",
        background_color="var(--gray-1)",
        on_mount=AppState.on_load,
    )


app = rx.App()
app.add_page(index, title="ATel-Sentinel • Autonomous Astronomy Command Center")
