"""Pydantic data models for standardized photometric, spectroscopic, timing, and energetic measurements."""

from typing import List, Optional
from pydantic import BaseModel, Field


class TimingSignal(BaseModel):
    """Standardized periodic, pulsing, orbital, or quasi-periodic timing properties."""
    signal_type: str = Field(description="Nature of signal: 'Spin Period', 'Pulse Period', 'Orbital Period', 'QPO', 'Dispersion Measure', 'Eclipse Duration'")
    period_seconds: Optional[float] = Field(default=None, description="Period in seconds (e.g. 0.00361 s for 3.61 ms)")
    period_ms: Optional[float] = Field(default=None, description="Period in milliseconds (e.g. 3.61 ms)")
    period_days: Optional[float] = Field(default=None, description="Period in days (for binary orbital periods, e.g. 3.4 days)")
    frequency_hz: Optional[float] = Field(default=None, description="Frequency in Hz (e.g. for QPOs or spin frequency)")
    period_derivative_pdot: Optional[float] = Field(default=None, description="Period derivative P-dot (s/s)")
    dispersion_measure_dm: Optional[float] = Field(default=None, description="Dispersion Measure in pc/cm3 for FRBs and Radio Pulsars")
    epoch_mjd_or_utc: Optional[str] = Field(default=None, description="Reference epoch of detection (MJD or UTC)")
    uncertainty: Optional[float] = Field(default=None, description="Reported measurement uncertainty")


class StandardizedFlux(BaseModel):
    """Standardized photometric, flux, count rate, or energy-band measurement."""
    filter_or_band_name: str = Field(description="Filter or energy band: e.g. 'V', 'r', 'UVW1', '20-60 keV', '0.5-10 keV', '1.4 GHz'")
    regime: str = Field(default="Optical", description="Wavelength regime: 'Gamma-ray', 'X-ray', 'UV', 'Optical', 'NIR', 'FIR', 'Radio'")
    
    # Energy / Frequency bounds
    energy_min_kev: Optional[float] = Field(default=None, description="Lower energy bound in keV (for X-ray/Gamma-ray)")
    energy_max_kev: Optional[float] = Field(default=None, description="Upper energy bound in keV (for X-ray/Gamma-ray)")
    frequency_ghz: Optional[float] = Field(default=None, description="Radio frequency in GHz")

    # Standardized quantities
    apparent_magnitude: Optional[float] = Field(default=None, description="Apparent optical/NIR/UV magnitude (e.g. 14.5)")
    magnitude_uncertainty: Optional[float] = Field(default=None, description="Magnitude uncertainty")
    
    flux_mcrab: Optional[float] = Field(default=None, description="X-ray flux normalized to mCrab (e.g. 120.0 mCrab)")
    flux_erg_cm2_s: Optional[float] = Field(default=None, description="Unabsorbed flux in erg/cm2/s (e.g. 4.2e-9)")
    flux_density_mjy: Optional[float] = Field(default=None, description="Radio/IR flux density in mJy (e.g. 15.2 mJy)")
    count_rate_cps: Optional[float] = Field(default=None, description="Detector count rate in counts/sec")

    is_upper_limit: bool = Field(default=False, description="True if value represents a 3-sigma non-detection upper limit")
    observation_epoch_utc: Optional[str] = Field(default=None, description="Observation timestamp")


class Facility(BaseModel):
    name: str = Field(description="Observatory or mission name: e.g. Swift, Fermi, Chandra, INTEGRAL, NICER, MeerKAT, VLA, ZTF, JWST")
    facility_type: str = Field(default="Ground", description="Ground, Space, Airborne, Sub-orbital")
    regime: str = Field(default="Optical", description="Primary regime: Gamma-ray, X-ray, UV, Optical, NIR, FIR, Radio, Multi-wavelength")


class ObservationEvent(BaseModel):
    event_type: str = Field(description="Event nature: Discovery, Follow-up, Outburst, Pulsar Detection, Flare, Spectral Classification, Non-detection")
    facilities: List[Facility] = Field(default_factory=list, description="Observatories utilized")
    instruments: List[str] = Field(default_factory=list, description="Detectors or spectrographs (e.g. XRT, BAT, IBIS, SPI, UVOT, LAT, MeerTRAP)")
    spectral_bands: List[str] = Field(default_factory=list, description="Energy/wavelength bands reported")
    
    # Detailed standardized measurements
    measurements: List[StandardizedFlux] = Field(default_factory=list, description="Standardized flux, magnitude, and mCrab measurements")
    timing_signals: List[TimingSignal] = Field(default_factory=list, description="Extracted spin periods, pulses, orbital periods, and QPOs")
    
    detected_spectral_lines: List[str] = Field(default_factory=list, description="Prominent emission/absorption lines (e.g. H-alpha, Fe K-alpha, Cyclotron line at 30 keV)")
    summary_finding: Optional[str] = Field(default=None, description="Concise summary of findings")
