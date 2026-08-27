"""Pydantic data models for Astronomer's Telegram (ATel) documents and structured extraction results."""

from typing import List, Optional
from pydantic import BaseModel, Field
from atel_sentinel.models.coordinate import SkyCoordinate
from atel_sentinel.models.source import AstronomicalSource
from atel_sentinel.models.observation import ObservationEvent
from atel_sentinel.models.topic import TopicClassification


class Citation(BaseModel):
    referenced_atels: List[int] = Field(default_factory=list, description="Referenced ATel numbers (e.g. ATel #16000)")
    referenced_gcns: List[int] = Field(default_factory=list, description="Referenced GCN Circular numbers")
    referenced_iaucs: List[int] = Field(default_factory=list, description="Referenced IAU Circular numbers")
    referenced_ads_bibcodes: List[str] = Field(default_factory=list, description="Referenced NASA ADS bibcodes")


class ATelDocument(BaseModel):
    telegram_number: int = Field(description="Official ATel number (e.g. 16500)")
    title: str = Field(description="Title of the telegram")
    published_at: str = Field(description="Publication timestamp in UTC (e.g. '2026-08-20 14:32:00')")
    authors: List[str] = Field(default_factory=list, description="Authors and affiliations listed")
    subjects: List[str] = Field(default_factory=list, description="Subjects/keywords tagged on the ATel website")
    raw_text: str = Field(description="Full unformatted text body of the telegram")
    url: str = Field(description="Canonical URL to the telegram (https://www.astronomerstelegram.org/?read=XXXXX)")


class ATelExtractionResult(BaseModel):
    telegram_number: int = Field(description="ATel number")
    title: str = Field(description="Title of the telegram")
    published_at: str = Field(description="Publication timestamp")
    sources: List[AstronomicalSource] = Field(default_factory=list, description="Extracted astronomical objects/transients with resolved aliases")
    coordinates: List[SkyCoordinate] = Field(default_factory=list, description="Extracted and validated celestial coordinates")
    observations: List[ObservationEvent] = Field(default_factory=list, description="Extracted observational events, instruments, and measurements")
    topics: TopicClassification = Field(default_factory=TopicClassification, description="Topic classification and emerging concepts")
    citations: Citation = Field(default_factory=Citation, description="Extracted cross-references and citations")
    model_used: str = Field(default="gemini-3.7-flash", description="LLM model used for structured extraction")
    extraction_timestamp_utc: Optional[str] = Field(default=None, description="ISO timestamp when extraction was performed")
