"""Unified Astronomy Thesaurus (UAT) concept matcher and hierarchical taxonomies."""

from typing import Dict, List
from loguru import logger
from atel_sentinel.models.topic import UATConcept

CANONICAL_UAT_CONCEPTS: Dict[str, Dict[str, str]] = {
    "supernovae": {"id": "UAT:1668", "name": "Supernovae", "path": "Stars > Variable stars > Supernovae"},
    "core-collapse supernovae": {"id": "UAT:304", "name": "Core-collapse supernovae", "path": "Stars > Supernovae > Core-collapse supernovae"},
    "type ia supernovae": {"id": "UAT:1728", "name": "Type Ia supernovae", "path": "Stars > Supernovae > Type Ia supernovae"},
    "gamma-ray bursts": {"id": "UAT:629", "name": "Gamma-ray bursts", "path": "High-energy astrophysics > Gamma-ray bursts"},
    "fast radio bursts": {"id": "UAT:2008", "name": "Fast radio bursts", "path": "High-energy astrophysics > Radio transients > Fast radio bursts"},
    "x-ray binaries": {"id": "UAT:1810", "name": "X-ray binaries", "path": "High-energy astrophysics > X-ray sources > X-ray binaries"},
    "black hole physics": {"id": "UAT:159", "name": "Black hole physics", "path": "High-energy astrophysics > Black holes"},
    "magnetars": {"id": "UAT:992", "name": "Magnetars", "path": "Stars > Neutron stars > Magnetars"},
    "pulsars": {"id": "UAT:1306", "name": "Pulsars", "path": "Stars > Neutron stars > Pulsars"},
    "blazars": {"id": "UAT:164", "name": "Blazars", "path": "Galaxies > Active galaxies > Blazars"},
    "active galactic nuclei": {"id": "UAT:16", "name": "Active galactic nuclei", "path": "Galaxies > Active galaxies"},
    "gravitational wave astronomy": {"id": "UAT:675", "name": "Gravitational wave astronomy", "path": "High-energy astrophysics > Gravitational waves"},
    "tidal disruption events": {"id": "UAT:1696", "name": "Tidal disruption events", "path": "High-energy astrophysics > Transients > Tidal disruption events"},
    "novae": {"id": "UAT:1127", "name": "Novae", "path": "Stars > Variable stars > Cataclysmic variables > Novae"},
    "cataclysmic variable stars": {"id": "UAT:203", "name": "Cataclysmic variable stars", "path": "Stars > Variable stars > Cataclysmic variable stars"},
    "interstellar medium": {"id": "UAT:847", "name": "Interstellar medium", "path": "Interstellar medium"},
    "cosmology": {"id": "UAT:343", "name": "Cosmology", "path": "Cosmology"},
    "exoplanet atmospheres": {"id": "UAT:487", "name": "Exoplanet atmospheres", "path": "Planetary systems > Exoplanets > Exoplanet atmospheres"},
    "radio interferometry": {"id": "UAT:1346", "name": "Radio interferometry", "path": "Astronomical instrumentation > Radio telescopes"},
    "astronomical instrumentation": {"id": "UAT:799", "name": "Astronomical instrumentation", "path": "Astronomical instrumentation"}
}


def match_uat_concepts(text: str) -> List[UATConcept]:
    """Matches text against standard Unified Astronomy Thesaurus terms."""
    matched = []
    lower_text = text.lower()
    for keyword, info in CANONICAL_UAT_CONCEPTS.items():
        if keyword in lower_text:
            matched.append(UATConcept(
                uat_id=info["id"],
                name=info["name"],
                hierarchical_path=info["path"],
                confidence=0.95
            ))
    return matched
