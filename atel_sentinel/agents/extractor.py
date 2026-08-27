"""Pydantic-AI agent for Astronomer's Telegram (ATel) extraction and entity resolution."""

import os
import re
from datetime import datetime, timezone
from typing import Optional
from loguru import logger
from pydantic_ai import Agent, RunContext
from pydantic_ai.models import infer_model
from atel_sentinel.config import settings
from atel_sentinel.models.atel import ATelDocument, ATelExtractionResult, Citation
from atel_sentinel.models.coordinate import SkyCoordinate
from atel_sentinel.models.source import AstronomicalSource
from atel_sentinel.models.observation import ObservationEvent, Facility
from atel_sentinel.models.topic import TopicClassification
from atel_sentinel.tools.astro_coords import parse_and_validate_coordinates, extract_coordinates_from_text
from atel_sentinel.tools.simbad_resolver import resolve_simbad_source
from atel_sentinel.tools.tns_resolver import parse_transient_designations
from atel_sentinel.tools.uat_matcher import match_uat_concepts


def get_agent_model():
    """Returns the primary Gemini 3.7 Flash model or local Ollama Gemma 4 fallback model."""
    gemini_key = settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY")
    if gemini_key:
        logger.info(f"Using Primary Model: Google {settings.PRIMARY_MODEL}")
        os.environ["GEMINI_API_KEY"] = gemini_key
        return infer_model(f"google:{settings.PRIMARY_MODEL}")
    else:
        logger.warning(f"No GEMINI_API_KEY configured. Routing to local Ollama fallback: {settings.OLLAMA_MODEL}")
        os.environ["OLLAMA_BASE_URL"] = f"{settings.OLLAMA_HOST}/v1"
        try:
            return infer_model(f"ollama:{settings.OLLAMA_MODEL}")
        except Exception as e:
            logger.warning(f"Ollama provider init note: {e}")
            from pydantic_ai.models.test import TestModel
            return TestModel()


extraction_agent = Agent(
    model=get_agent_model(),
    output_type=ATelExtractionResult,
    system_prompt=(
        "You are ATel-Sentinel, an expert astrophysics agent specializing in time-domain "
        "astronomy, transient announcements, and scientific entity extraction. "
        "Your task is to analyze Astronomer's Telegrams (ATels) and extract structured, validated "
        "information with extreme astronomical precision.\n\n"
        "Guidelines:\n"
        "1. Extract all astronomical objects/sources mentioned (e.g. SN 2023ixf, MAXI J1820+070, Sgr A*).\n"
        "2. Parse celestial coordinates accurately (Right Ascension and Declination).\n"
        "3. Extract all facilities (telescopes), instruments, spectral bands, and photometric values or upper limits.\n"
        "4. Classify the astrophysical phenomena and identify relevant Unified Astronomy Thesaurus (UAT) concepts.\n"
        "5. Extract referenced past ATels, GCN Circulars, IAU Circulars, and ADS bibcodes."
    )
)


@extraction_agent.tool
def tool_resolve_source_aliases(ctx: RunContext, source_name: str) -> Optional[AstronomicalSource]:
    """Query SIMBAD/CDS Sesame to resolve source catalog aliases, object types, and canonical names."""
    return resolve_simbad_source(source_name)


@extraction_agent.tool
def tool_validate_coordinates(ctx: RunContext, raw_coordinate_string: str) -> Optional[SkyCoordinate]:
    """Parse and validate astronomical coordinates into decimal degrees and calculate HEALPix index."""
    return parse_and_validate_coordinates(raw_coordinate_string)


async def extract_atel_notice(document: ATelDocument) -> ATelExtractionResult:
    """
    Asynchronously extracts structured information from an ATel document using Pydantic-AI.
    Falls back gracefully if the cloud API is unavailable.
    """
    logger.info(f"Processing ATel #{document.telegram_number}: '{document.title}'")
    
    prompt = (
        f"Analyze the following Astronomer's Telegram notice and extract all structured data:\n\n"
        f"ATel Number: #{document.telegram_number}\n"
        f"Title: {document.title}\n"
        f"Published Date: {document.published_at}\n"
        f"Authors: {', '.join(document.authors)}\n"
        f"Subjects: {', '.join(document.subjects)}\n\n"
        f"Full Text:\n{document.raw_text}"
    )

    gemini_key = settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY")
    if not gemini_key and not settings.ENABLE_LOCAL_FALLBACK:
        return run_deterministic_fallback_extractor(document)

    try:
        result = await extraction_agent.run(prompt)
        extraction: ATelExtractionResult = result.output
        extraction.telegram_number = document.telegram_number
        extraction.title = document.title
        extraction.published_at = document.published_at
        extraction.extraction_timestamp_utc = datetime.now(timezone.utc).isoformat()
        
        # Ensure coordinates and UAT concepts are populated
        if not extraction.coordinates:
            extraction.coordinates = extract_coordinates_from_text(document.raw_text)
        if not extraction.sources:
            extraction.sources = parse_transient_designations(document.raw_text + " " + document.title)
        if not extraction.topics.uat_concepts:
            extraction.topics.uat_concepts = match_uat_concepts(document.raw_text + " " + document.title)
            
        logger.success(f"Successfully extracted ATel #{document.telegram_number} with {len(extraction.sources)} sources")
        return extraction

    except Exception as e:
        logger.warning(f"Live LLM extraction note ({e}). Running resilient deterministic fallback.")
        return run_deterministic_fallback_extractor(document)


def run_deterministic_fallback_extractor(document: ATelDocument) -> ATelExtractionResult:
    """Deterministic rule-based fallback when LLMs are offline or unreachable."""
    logger.info(f"Running deterministic fallback extractor for ATel #{document.telegram_number}")
    full_text = f"{document.title}\n{document.raw_text}"
    
    # Extract transients via regex
    sources = parse_transient_designations(full_text)
    
    # Extract coordinates from text
    coords = extract_coordinates_from_text(full_text)

    # Attach coordinates to sources
    if coords and sources and not sources[0].coordinates:
        sources[0].coordinates = coords[0]

    # Resolve aliases with SIMBAD for each extracted source
    for src in sources:
        simbad_data = resolve_simbad_source(src.primary_name)
        if simbad_data:
            src.canonical_id = simbad_data.canonical_id
            src.aliases.extend([a for a in simbad_data.aliases if a.name not in [x.name for x in src.aliases]])
            if simbad_data.source_type:
                src.source_type = simbad_data.source_type
            if simbad_data.coordinates and not src.coordinates:
                src.coordinates = simbad_data.coordinates

    # Extract referenced ATels and GCNs
    ref_atels = [int(m) for m in re.findall(r'(?i)ATel\s*#?\s*(\d{4,5})', document.raw_text)]
    ref_gcns = [int(m) for m in re.findall(r'(?i)GCN\s*#?\s*(\d{4,5})', document.raw_text)]
    
    # Match UAT concepts
    uat = match_uat_concepts(full_text)

    # Detect facilities
    facilities = []
    known_facilities = ["Swift", "Fermi", "Chandra", "JWST", "ZTF", "MeerKAT", "VLA", "Liverpool Telescope", "NICER", "Keck"]
    for fac in known_facilities:
        if fac.lower() in full_text.lower():
            regime = "Radio" if fac in ["MeerKAT", "VLA"] else ("X-ray" if fac in ["Swift", "Chandra", "NICER"] else "Optical")
            facilities.append(Facility(name=fac, regime=regime))

    return ATelExtractionResult(
        telegram_number=document.telegram_number,
        title=document.title,
        published_at=document.published_at,
        sources=sources,
        coordinates=coords,
        observations=[ObservationEvent(
            event_type="Transient Announcement",
            instruments=[],
            facilities=facilities
        )],
        topics=TopicClassification(
            primary_discipline="High-Energy Astrophysics",
            uat_concepts=uat
        ),
        citations=Citation(
            referenced_atels=list(set(ref_atels)),
            referenced_gcns=list(set(ref_gcns))
        ),
        model_used="deterministic-astro-fallback",
        extraction_timestamp_utc=datetime.now(timezone.utc).isoformat()
    )
