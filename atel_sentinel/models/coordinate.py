"""Pydantic data models for celestial coordinates and spatial indexing."""

from typing import Optional
from pydantic import BaseModel, Field


class SkyCoordinate(BaseModel):
    raw_text: Optional[str] = Field(default="", description="Original coordinate string from text, e.g. 'RA 12:34:56.7, Dec +10:20:30'")
    ra_sexagesimal: Optional[str] = Field(default=None, description="Right Ascension in HH:MM:SS.ss format")
    dec_sexagesimal: Optional[str] = Field(default=None, description="Declination in +DD:MM:SS.s format")
    ra_deg: Optional[float] = Field(default=None, description="Right Ascension in decimal degrees (0 to 360)")
    dec_deg: Optional[float] = Field(default=None, description="Declination in decimal degrees (-90 to +90)")
    error_radius_arcsec: Optional[float] = Field(default=None, description="Positional uncertainty radius in arcseconds")
    galactic_l_deg: Optional[float] = Field(default=None, description="Galactic Longitude l in degrees (0 to 360)")
    galactic_b_deg: Optional[float] = Field(default=None, description="Galactic Latitude b in degrees (-90 to +90)")
    healpix_idx_nside64: Optional[int] = Field(default=None, description="HEALPix pixel index at NSIDE=64 (Ring scheme)")
    coord_frame: str = Field(default="ICRS", description="Coordinate reference frame, e.g. ICRS or J2000")


class ConeSearchQuery(BaseModel):
    center_ra_deg: float = Field(description="Cone center Right Ascension in decimal degrees")
    center_dec_deg: float = Field(description="Cone center Declination in decimal degrees")
    radius_arcmin: float = Field(default=10.0, description="Cone search radius in arcminutes")
