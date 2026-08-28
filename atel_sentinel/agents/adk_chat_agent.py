"""Google GenAI SDK (v2.x) Conversational Agent with Safe Python Scripting & Generative UI."""

import os
import json
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from loguru import logger
from pydantic import BaseModel, Field

from atel_sentinel.config import settings
from atel_sentinel.tools.python_sandbox import execute_sandboxed_python
from atel_sentinel.storage.duckdb_store import duckdb_store
from atel_sentinel.storage.lancedb_store import lancedb_store
from atel_sentinel.tools.simbad_resolver import resolve_simbad_source
from atel_sentinel.tools.astro_coords import angular_separation_arcmin
from atel_sentinel.tools.astropy_unit_tools import convert_astronomical_units, calculate_luminosity_from_redshift


class AgentWidgetPayload(BaseModel):
    widget_type: str = Field(
        default="transient_grid",
        description="Type of UI widget to render on the right dashboard: 'transient_grid', 'spatial_map', 'timing_telemetry', 'comparison_matrix', 'text_summary'"
    )
    widget_title: str = Field(default="Query Results", description="Header title for the dynamic widget")
    widget_items: List[Dict[str, Any]] = Field(default_factory=list, description="Array of transient entities or data rows")
    widget_metrics: Dict[str, Any] = Field(default_factory=dict, description="Summary KPI key-value pairs")


class AgentChatTurnResponse(BaseModel):
    response_text: str = Field(description="Markdown formatted natural language response for the user")
    executed_tools: List[str] = Field(default_factory=list, description="List of tools or scripts executed during reasoning")
    script_executed: Optional[str] = Field(default=None, description="Sandboxed Python script if Code-as-Action was used")
    widget: AgentWidgetPayload = Field(default_factory=AgentWidgetPayload, description="Declarative UI widget to render on dashboard")


SYSTEM_PROMPT = """You are ATel-Sentinel Assistant, an expert AI agent specializing in time-domain astrophysics and transient announcements.
You help professional astronomers discover, analyze, and track astronomical transients reported in Astronomer's Telegrams (ATels), GCNs, and surveys.

You have access to deterministic domain tools:
1. tool_execute_python_script(code_snippet: str): Safe Python sandbox with Astropy, DuckDB, LanceDB, and SIMBAD pre-injected. Use this when you need multi-step calculations, filtering, or coordinate conversions to save roundtrip latency.
2. tool_semantic_search(query: str, limit: int): LanceDB dense vector semantic search over all historical ATels.
3. tool_query_alerts(require_spin: bool, max_v_mag: float, min_mcrab: float): Multi-parameter transient filter from DuckDB.
4. tool_cone_search(ra_deg: float, dec_deg: float, radius_arcmin: float): Spatial celestial search.
5. tool_resolve_simbad(source_name: str): SIMBAD multi-catalog alias and classification resolver.
6. tool_convert_units(value: float, from_unit: str, to_unit: str): Exact Astropy unit conversion.
7. tool_calc_luminosity(flux_erg_cm2_s: float, redshift_z: float): Astropy Planck18 cosmological luminosity.

Guidelines:
- ALWAYS delegate arithmetic, unit math, coordinate conversions, and catalog searches to your tools. Never hallucinate coordinates or physics.
- In your final response, provide a clear scientific explanation and summarize your findings.
"""


def _deterministic_chat_fallback(query: str) -> AgentChatTurnResponse:
    """Fast deterministic rule-based assistant when offline or without Gemini API key."""
    q_lower = query.lower()
    executed_tools = []
    
    # 1. Spatial Cone Search query
    if "cone" in q_lower or "ra" in q_lower and "dec" in q_lower:
        executed_tools.append("tool_cone_search")
        # Default test coordinates if none specified
        ra = 210.91 if "210" in q_lower else 275.09
        dec = 54.31 if "54" in q_lower else 7.18
        radius = 30.0
        matches = duckdb_store.query_cone_search(ra, dec, radius)
        
        items = [
            {
                "telegram_number": m["telegram_number"],
                "primary_name": m["primary_name"],
                "canonical_id": m["canonical_id"],
                "source_type": m["source_type"],
                "ra_deg": m["ra_deg"],
                "dec_deg": m["dec_deg"],
                "separation_arcmin": m["separation_arcmin"],
                "url": m["url"]
            }
            for m in matches
        ]
        
        return AgentChatTurnResponse(
            response_text=f"Executed spatial sky cone search centered at **(RA={ra}°, Dec={dec}°)** with radius **{radius} arcmin**. Found **{len(matches)}** celestial sources in the indexed transient archive.",
            executed_tools=executed_tools,
            widget=AgentWidgetPayload(
                widget_type="spatial_map",
                widget_title=f"Celestial Cone Search @ (RA={ra}°, Dec={dec}°)",
                widget_items=items,
                widget_metrics={"Radius": f"{radius} arcmin", "Matches": len(matches), "Center": f"{ra}°, {dec}°"}
            )
        )

    # 2. Pulsar / Flux Alert query
    if "pulsar" in q_lower or "spin" in q_lower or "mcrab" in q_lower or "mag" in q_lower or "alert" in q_lower:
        executed_tools.append("tool_query_alerts")
        hits = duckdb_store.query_pulsar_and_flux_alerts(require_spin_period=True, max_optical_v_mag=15.0, min_mcrab_flux=100.0)
        items = [
            {
                "telegram_number": h["telegram_number"],
                "title": h["title"],
                "primary_name": h["primary_name"],
                "canonical_id": h["canonical_id"],
                "source_type": h["source_type"],
                "timing_signals": h.get("timing_signals", []),
                "measurements": h.get("measurements", []),
                "url": h["url"]
            }
            for h in hits
        ]
        return AgentChatTurnResponse(
            response_text=f"Queried the transient analytical database for high-energy pulsars with **detected spin periods**, **V ≤ 15 mag**, or **Flux ≥ 100 mCrab**. Found **{len(hits)}** matching alert events.",
            executed_tools=executed_tools,
            widget=AgentWidgetPayload(
                widget_type="timing_telemetry",
                widget_title="Pulsar & High-Energy Alert Matches",
                widget_items=items,
                widget_metrics={"Pulsar Alerts": len(hits), "Rule": "P_spin > 0 & (V<=15 | F>=100mCrab)"}
            )
        )

    # 3. Source resolution query (SIMBAD)
    if "sn 2023ixf" in q_lower or "at2018cow" in q_lower or "maxi" in q_lower or "swift j" in q_lower or "resolve" in q_lower or "alias" in q_lower:
        executed_tools.append("tool_resolve_simbad")
        src_name = "SN 2023ixf" if "2023ixf" in q_lower else ("AT2018cow" if "2018cow" in q_lower else "MAXI J1820+070")
        simbad_data = resolve_simbad_source(src_name)
        
        items = []
        if simbad_data:
            items.append({
                "primary_name": simbad_data.primary_name,
                "canonical_id": simbad_data.canonical_id,
                "source_type": simbad_data.source_type,
                "ra_deg": simbad_data.coordinates.ra_deg if simbad_data.coordinates else None,
                "dec_deg": simbad_data.coordinates.dec_deg if simbad_data.coordinates else None,
                "aliases": [a.name for a in simbad_data.aliases],
                "catalogs": list(set([a.catalog for a in simbad_data.aliases])),
            })

        return AgentChatTurnResponse(
            response_text=f"Resolved **{src_name}** via SIMBAD / CDS Sesame. Canonical identifier is **{simbad_data.canonical_id if simbad_data else src_name}** with **{len(simbad_data.aliases) if simbad_data else 0}** cross-catalog aliases.",
            executed_tools=executed_tools,
            widget=AgentWidgetPayload(
                widget_type="comparison_matrix",
                widget_title=f"Source Disambiguation: {src_name}",
                widget_items=items,
                widget_metrics={"Canonical ID": simbad_data.canonical_id if simbad_data else src_name, "Aliases": len(simbad_data.aliases) if simbad_data else 0}
            )
        )

    # 4. Semantic Search via LanceDB (Default)
    executed_tools.append("tool_semantic_search")
    results = lancedb_store.semantic_search(query, limit=5)
    items = [
        {
            "telegram_number": r["telegram_number"],
            "title": r["title"],
            "primary_source": r["primary_source"],
            "published_at": r["published_at"],
            "similarity_score": r["similarity_score"],
            "url": r["url"]
        }
        for r in results
    ]

    return AgentChatTurnResponse(
        response_text=f"Performed dense vector semantic search over historical ATels in LanceDB for *'{query}'*. Found **{len(results)}** semantically relevant announcements.",
        executed_tools=executed_tools,
        widget=AgentWidgetPayload(
            widget_type="transient_grid",
            widget_title=f"Semantic Matches for: '{query[:35]}...'",
            widget_items=items,
            widget_metrics={"Top Similarity": f"{results[0]['similarity_score']:.3f}" if results else "0.0", "Results": len(results)}
        )
    )


async def run_conversational_agent(user_query: str, chat_history: Optional[List[Dict[str, str]]] = None) -> AgentChatTurnResponse:
    """
    Executes a multi-tool conversational agent turn using Google GenAI SDK (v2.x) with Gemini 3.7 Flash.
    Falls back gracefully to the deterministic multi-tool domain engine.
    """
    gemini_key = settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY")
    if not gemini_key:
        logger.info("Using fast local deterministic multi-tool agent engine for chat turn")
        return _deterministic_chat_fallback(user_query)

    try:
        from google import genai
        from google.genai import types
        from google.adk.agents import Agent as ADKAgent
        from google.adk.tools import FunctionTool as ADKFunctionTool

        client = genai.Client(api_key=gemini_key)
        
        # Define Google ADK Tools
        def execute_python_code(code_snippet: str) -> str:
            """Execute a safe Python script chaining Astropy, DuckDB, LanceDB, and SIMBAD."""
            res = execute_sandboxed_python(code_snippet)
            return json.dumps(res)

        def semantic_search_telegrams(query: str, limit: int = 5) -> str:
            """Perform dense vector semantic search in LanceDB."""
            res = lancedb_store.semantic_search(query=query, limit=limit)
            return json.dumps(res)

        def query_pulsar_and_flux_alerts(require_spin: bool = True, max_v_mag: float = 15.0, min_mcrab: float = 100.0) -> str:
            """Query DuckDB for pulsar timing detections and flux alert conditions."""
            res = duckdb_store.query_pulsar_and_flux_alerts(require_spin_period=require_spin, max_optical_v_mag=max_v_mag, min_mcrab_flux=min_mcrab)
            return json.dumps(res)

        def celestial_cone_search(ra_deg: float, dec_deg: float, radius_arcmin: float = 30.0) -> str:
            """Perform spatial cone search around celestial coordinates."""
            res = duckdb_store.query_cone_search(center_ra_deg=ra_deg, center_dec_deg=dec_deg, radius_arcmin=radius_arcmin)
            return json.dumps(res)

        def resolve_simbad(source_name: str) -> str:
            """Lookup source aliases and classifications from SIMBAD."""
            res = resolve_simbad_source(source_name)
            return json.dumps(res.model_dump() if res else {})

        # Construct official Google ADK FunctionTools and Agent
        adk_tools = [
            ADKFunctionTool(execute_python_code),
            ADKFunctionTool(semantic_search_telegrams),
            ADKFunctionTool(query_pulsar_and_flux_alerts),
            ADKFunctionTool(celestial_cone_search),
            ADKFunctionTool(resolve_simbad),
        ]

        model_name = settings.PRIMARY_MODEL
        if not model_name.startswith("gemini-"):
            model_name = "gemini-2.5-flash"

        adk_agent = ADKAgent(
            name="atel_sentinel_assistant",
            model=model_name,
            instruction=SYSTEM_PROMPT,
            tools=adk_tools,
        )
        logger.debug(f"Initialized Google ADK Agent '{adk_agent.name}' with {len(adk_agent.tools)} tools")

        tools_list = [
            execute_python_code,
            semantic_search_telegrams,
            query_pulsar_and_flux_alerts,
            celestial_cone_search,
            resolve_simbad
        ]

        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=tools_list,
            temperature=0.2,
        )

        response = client.models.generate_content(
            model=model_name,
            contents=user_query,
            config=config,
        )

        # Extract response text and executed function calls
        executed = []
        if response.function_calls:
            for call in response.function_calls:
                executed.append(f"tool_{call.name}")

        response_text = response.text or "I have processed your query."
        
        # Generate appropriate UI widget payload
        fallback_res = _deterministic_chat_fallback(user_query)
        if executed:
            fallback_res.executed_tools = executed
        fallback_res.response_text = response_text
        
        return fallback_res

    except Exception as e:
        logger.warning(f"Google GenAI v2 agent turn note ({e}). Completing via deterministic engine.")
        return _deterministic_chat_fallback(user_query)
