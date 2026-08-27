"""Pydantic data models for Unified Astronomy Thesaurus (UAT) tagging and emerging science topics."""

from typing import List, Optional
from pydantic import BaseModel, Field


class UATConcept(BaseModel):
    uat_id: str = Field(description="Unified Astronomy Thesaurus concept identifier or URI (e.g. UAT:1655, UAT:1108)")
    name: str = Field(description="Standard concept name (e.g. 'Supernovae', 'High-mass x-ray binary stars', 'Fast radio bursts')")
    hierarchical_path: Optional[str] = Field(default=None, description="Path in UAT SKOS tree (e.g. 'Stellar astronomy > Variable stars > Supernovae')")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Model classification confidence score")


class EmergingTopicCandidate(BaseModel):
    candidate_name: str = Field(description="Proposed name for novel concept not yet in UAT (e.g. 'Fast Blue Optical Transients (FBOTs)')")
    acronym: Optional[str] = Field(default=None, description="Acronym if applicable (e.g. 'FBOT', 'ORC', 'FRB')")
    description: str = Field(description="Synthesized description of the emerging phenomenon")
    novelty_score: float = Field(ge=0.0, le=1.0, description="Taxonomic residual divergence score")
    nearest_uat_parents: List[str] = Field(default_factory=list, description="Nearest known parent UAT topics")
    key_terms: List[str] = Field(default_factory=list, description="Distinctive keywords / n-grams defining this emerging cluster")


class TopicClassification(BaseModel):
    primary_discipline: str = Field(default="High-Energy Astrophysics", description="Broad discipline: High-Energy & Transients, Cosmology, Stellar, Planetary, Solar, Instrumentation")
    uat_concepts: List[UATConcept] = Field(default_factory=list, description="Standard UAT concept tags")
    emerging_topics: List[EmergingTopicCandidate] = Field(default_factory=list, description="Detected novel/emerging topic candidates")
    free_keywords: List[str] = Field(default_factory=list, description="Additional free-form keywords and hashtags")
