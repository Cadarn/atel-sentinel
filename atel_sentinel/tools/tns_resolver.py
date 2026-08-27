"""Transient Name Server (TNS), Survey Transients, and High-Energy Source Identifier Resolver."""

import re
from typing import Dict, List
from loguru import logger
from atel_sentinel.models.source import AstronomicalSource, SourceAlias

_TNS_CACHE: Dict[str, AstronomicalSource] = {}

# Comprehensive transient naming patterns
TNS_SN_PATTERN = re.compile(r'\b(SN\s*20\d{2}[a-z]{1,4}|AT\s*20\d{2}[a-z]{1,4})\b', re.IGNORECASE)
FRB_PATTERN = re.compile(r'\b(FRB\s*\d{6,8}[A-Z]?)\b', re.IGNORECASE)
MAXI_SWIFT_PATTERN = re.compile(r'\b((?:MAXI|Swift|1A|GX|IGR|XTE)\s*J\d{4}(?:\.\d+)?[+-]\d{3,4})\b', re.IGNORECASE)
ASASSN_PATTERN = re.compile(r'\b(ASASSN-\d{2}[a-z]{2,4})\b', re.IGNORECASE)
ZTF_PATTERN = re.compile(r'\b(ZTF\d{2}[a-z]{7})\b', re.IGNORECASE)
GAIA_PATTERN = re.compile(r'\b(Gaia\d{2}[a-z]{3,4})\b', re.IGNORECASE)
ATLAS_PATTERN = re.compile(r'\b(ATLAS\d{2}[a-z]{3,4})\b', re.IGNORECASE)
GRB_PATTERN = re.compile(r'\b(GRB\s*\d{6}[A-Z]?)\b', re.IGNORECASE)


def parse_transient_designations(text: str) -> List[AstronomicalSource]:
    """
    Extracts standard survey transient designations (TNS, FRB, High-Energy, ZTF, Gaia, ATLAS)
    and constructs candidate AstronomicalSource models.
    """
    found_sources: List[AstronomicalSource] = []
    seen_names = set()

    def add_src(name: str, src_type: str, catalog: str):
        cleaned = name.strip()
        if cleaned.upper() not in seen_names:
            seen_names.add(cleaned.upper())
            found_sources.append(AstronomicalSource(
                canonical_id=cleaned,
                primary_name=cleaned,
                aliases=[SourceAlias(name=cleaned, catalog=catalog, is_canonical=True)],
                source_type=src_type
            ))

    for match in TNS_SN_PATTERN.finditer(text):
        name = match.group(1).upper()
        src_type = "Supernova" if name.startswith("SN") else "Optical Transient"
        add_src(name, src_type, "TNS")

    for match in FRB_PATTERN.finditer(text):
        name = match.group(1).upper()
        add_src(name, "Fast Radio Burst", "FRB Catalog")

    for match in MAXI_SWIFT_PATTERN.finditer(text):
        name = match.group(1)
        add_src(name, "X-ray Binary / Microquasar", "High-Energy Catalog")

    for match in ASASSN_PATTERN.finditer(text):
        name = match.group(1)
        add_src(name, "Optical Transient", "ASAS-SN")

    for match in GRB_PATTERN.finditer(text):
        name = match.group(1).upper()
        add_src(name, "Gamma-Ray Burst", "GCN/GRB Catalog")

    for match in ZTF_PATTERN.finditer(text):
        add_src(match.group(1), "Optical Transient", "ZTF")

    for match in GAIA_PATTERN.finditer(text):
        add_src(match.group(1), "Photometric Transient", "Gaia Alerts")

    for match in ATLAS_PATTERN.finditer(text):
        add_src(match.group(1), "Optical Transient", "ATLAS")

    if found_sources:
        logger.debug(f"Discovered {len(found_sources)} transient designations from text")

    return found_sources
