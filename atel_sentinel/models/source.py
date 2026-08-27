"""Pydantic data models for astronomical sources, transients, and multi-catalog aliases."""

from typing import List, Optional
from pydantic import BaseModel, Field
from atel_sentinel.models.coordinate import SkyCoordinate


class SourceAlias(BaseModel):
    name: str = Field(description="Alias name, e.g. 'SN 2023ixf', 'ZTF23aabslsp', 'Gaia23bip'")
    catalog: str = Field(default="Unknown", description="Originating catalog or survey, e.g. TNS, SIMBAD, ZTF, Gaia, NED")
    is_canonical: bool = Field(default=False, description="Whether this is the canonical primary identifier")


class AstronomicalSource(BaseModel):
    canonical_id: str = Field(description="Primary standardized identifier (e.g. SIMBAD main id or TNS name)")
    primary_name: str = Field(description="Name as most prominently mentioned in the text")
    aliases: List[SourceAlias] = Field(default_factory=list, description="Known aliases across telescope surveys")
    source_type: Optional[str] = Field(default=None, description="Astrophysical classification: Supernova, Blazar, FRB, X-ray Binary, Pulsar, TDE, Magnetar, etc.")
    sub_type: Optional[str] = Field(default=None, description="Detailed subtype: e.g. Type Ia, Type II-P, Low-Mass X-ray Binary, Repeating FRB")
    redshift_z: Optional[float] = Field(default=None, description="Spectroscopic or photometric redshift z")
    coordinates: Optional[SkyCoordinate] = Field(default=None, description="Best available sky coordinate for this source")
    host_galaxy: Optional[str] = Field(default=None, description="Host galaxy name if extragalactic (e.g. M101, NGC 3034)")
