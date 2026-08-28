"""SIMBAD client for astronomical source alias resolution, morphological typing, and coordinate lookup."""

from typing import Dict, List, Optional
from loguru import logger
from astroquery.simbad import Simbad
from atel_sentinel.models.source import AstronomicalSource, SourceAlias
from atel_sentinel.models.coordinate import SkyCoordinate
from atel_sentinel.tools.astro_coords import parse_and_validate_coordinates

# Local in-memory cache to avoid repeated HTTP calls
_SIMBAD_CACHE: Dict[str, Optional[AstronomicalSource]] = {}


SIMBAD_OTYPE_MAP = {
    "LXB": "LMXB (Low-Mass X-ray Binary)",
    "HXB": "HMXB (High-Mass X-ray Binary)",
    "XRB": "X-ray Binary",
    "XB*": "X-ray Binary Candidate",
    "SN": "Supernova",
    "SN*": "Supernova Candidate",
    "Candidate_SN*": "Supernova Candidate",
    "Psr": "Pulsar",
    "Pulsar": "Pulsar",
    "X": "X-ray Source",
    "gam": "Gamma-ray Source",
    "rad": "Radio Source",
    "AGN": "Active Galactic Nucleus (AGN)",
    "QSO": "Quasar (QSO)",
    "Seyfert": "Seyfert Galaxy",
    "Seyfert_1": "Seyfert 1 Galaxy",
    "Seyfert_2": "Seyfert 2 Galaxy",
    "BLLac": "BL Lacertae Object",
    "Blazar": "Blazar",
    "Nova": "Classical Nova",
    "CatRV*": "Cataclysmic Variable",
    "CV*": "Cataclysmic Variable",
    "Star": "Stellar Source",
    "V*": "Variable Star",
    "EB*": "Eclipsing Binary",
    "BH": "Black Hole",
    "Candidate_BH*": "Black Hole Candidate",
    "TDE": "Tidal Disruption Event",
    "FRB": "Fast Radio Burst",
    "GRB": "Gamma-Ray Burst",
}


def standardize_simbad_otype(raw_otype: str) -> str:
    """Normalizes raw SIMBAD otype shorthand codes into standard astrophysics acronyms and names."""
    if not raw_otype or raw_otype == "--":
        return "Astronomical Transient"
    stripped = raw_otype.strip()
    return SIMBAD_OTYPE_MAP.get(stripped, SIMBAD_OTYPE_MAP.get(stripped.replace("*", ""), stripped))


def resolve_simbad_source(source_name: str, timeout: int = 6) -> Optional[AstronomicalSource]:
    """
    Queries SIMBAD for an astronomical identifier.
    Returns an AstronomicalSource model with canonical ID, all known aliases (pipe-separated),
    object type, and coordinates.
    """
    cleaned_name = source_name.strip()
    if not cleaned_name or len(cleaned_name) < 2:
        return None

    if cleaned_name in _SIMBAD_CACHE:
        return _SIMBAD_CACHE[cleaned_name]

    try:
        logger.debug(f"Querying SIMBAD for '{cleaned_name}'")
        custom_simbad = Simbad()
        custom_simbad.TIMEOUT = timeout
        custom_simbad.add_votable_fields('ids', 'otype', 'ra', 'dec')
        
        result_table = custom_simbad.query_object(cleaned_name)
        if result_table is None or len(result_table) == 0:
            logger.debug(f"No SIMBAD match found for '{cleaned_name}'")
            _SIMBAD_CACHE[cleaned_name] = None
            return None

        row = result_table[0]
        canonical_id = str(row['main_id']).strip()
        raw_otype = str(row['otype']).strip() if 'otype' in result_table.colnames and str(row['otype']) != '--' else "Astronomical Transient"
        otype = standardize_simbad_otype(raw_otype)
        
        # Parse aliases
        aliases_list: List[SourceAlias] = [
            SourceAlias(name=canonical_id, catalog="SIMBAD", is_canonical=True)
        ]
        
        if 'ids' in result_table.colnames and str(row['ids']) != '--':
            raw_ids = str(row['ids']).split('|')
            for aid in raw_ids:
                aid_clean = aid.strip()
                if aid_clean and aid_clean != canonical_id:
                    aliases_list.append(SourceAlias(name=aid_clean, catalog="CDS/SIMBAD"))

        # Extract coordinates
        coords = None
        if 'ra' in result_table.colnames and 'dec' in result_table.colnames:
            ra_val = str(row['ra'])
            dec_val = str(row['dec'])
            coords = parse_and_validate_coordinates(f"{ra_val} {dec_val}")

        resolved_source = AstronomicalSource(
            canonical_id=canonical_id,
            primary_name=cleaned_name,
            aliases=aliases_list,
            source_type=otype,
            coordinates=coords
        )

        _SIMBAD_CACHE[cleaned_name] = resolved_source
        logger.info(f"Resolved source '{cleaned_name}' -> Canonical '{canonical_id}' with {len(aliases_list)} aliases")
        return resolved_source

    except Exception as e:
        logger.warning(f"Error querying SIMBAD for '{cleaned_name}': {e}")
        _SIMBAD_CACHE[cleaned_name] = None
        return None
