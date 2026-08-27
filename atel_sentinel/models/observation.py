"""Pydantic data models for astronomical facilities, instruments, and photometric/spectroscopic observations."""

from typing import List, Optional
from pydantic import BaseModel, Field


class PhotometryMeasurement(BaseModel):
    filter_band: str = Field(description="Filter or energy band: e.g. V, g, r, i, z, Swift/XRT 0.3-10 keV, Radio 1.4 GHz")
    magnitude_or_flux: Optional[float] = Field(default=None, description="Observed magnitude, flux (erg/cm2/s), or flux density (mJy)")
    uncertainty: Optional[float] = Field(default=None, description="Reported 1-sigma uncertainty")
    unit: str = Field(default="mag", description="Measurement unit: mag, AB mag, mJy, Jy, count/s, erg/cm2/s")
    is_upper_limit: bool = Field(default=False, description="True if value represents an upper limit non-detection")
    observation_epoch_utc: Optional[str] = Field(default=None, description="Observation date/time in UTC or MJD string")


class Facility(BaseModel):
    name: str = Field(description="Name of the observatory or space mission: Swift, Fermi, Chandra, JWST, ZTF, MeerKAT, VLA, Keck, etc.")
    facility_type: str = Field(default="Ground", description="Ground, Space, Airborne, or Sub-orbital")
    regime: str = Field(default="Optical", description="Wavelength regime: Gamma-ray, X-ray, UV, Optical, NIR, FIR, Sub-mm, Radio, Gravitational Wave, Neutrino")


class ObservationEvent(BaseModel):
    event_type: str = Field(description="Nature of announcement: Discovery, Follow-up, Outburst, Non-detection, Spectral Classification, Flare, State Transition")
    facilities: List[Facility] = Field(default_factory=list, description="Observing facilities utilized")
    instruments: List[str] = Field(default_factory=list, description="Specific detectors or spectrographs (e.g. UVOT, XRT, LAT, NIRSpec, GMOS)")
    spectral_bands: List[str] = Field(default_factory=list, description="Energy/wavelength bands mentioned")
    photometry: List[PhotometryMeasurement] = Field(default_factory=list, description="Extracted photometric values or upper limits")
    detected_spectral_lines: List[str] = Field(default_factory=list, description="Key spectral lines detected (e.g. H-alpha, Fe K-alpha, [O III], Si II 6355)")
    summary_finding: Optional[str] = Field(default=None, description="Concise one-sentence summary of the observational finding")
