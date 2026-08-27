"""Deterministic Astropy tools for unit conversion, coordinate calculations, and cosmological transformations."""

from typing import Dict, Any, Optional
from loguru import logger
import astropy.units as u
from astropy.coordinates import SkyCoord
from astropy.cosmology import Planck18
from atel_sentinel.tools.astro_coords import parse_and_validate_coordinates, calculate_approx_healpix


def convert_astronomical_units(value: float, from_unit_str: str, to_unit_str: str) -> Dict[str, Any]:
    """
    Deterministically converts astronomical values across units using Astropy.
    Supports energy, frequency, flux density, time, and angles.
    Examples:
      - convert_astronomical_units(1284, 'MHz', 'GHz') -> 1.284 GHz
      - convert_astronomical_units(3.61, 'ms', 's') -> 0.00361 s
      - convert_astronomical_units(12.4, 'Jy', 'mJy') -> 12400.0 mJy
      - convert_astronomical_units(45.0, 'arcsec', 'arcmin') -> 0.75 arcmin
    """
    try:
        # Standardize unit aliases
        clean_from = from_unit_str.replace("sec", "s").replace("msec", "ms").strip()
        clean_to = to_unit_str.replace("sec", "s").replace("msec", "ms").strip()
        
        q = value * u.Unit(clean_from)
        target = u.Unit(clean_to)
        converted = q.to(target)
        
        logger.debug(f"Unit conversion: {value} {from_unit_str} -> {converted.value} {to_unit_str}")
        return {
            "success": True,
            "original_value": value,
            "original_unit": from_unit_str,
            "converted_value": round(float(converted.value), 8),
            "target_unit": to_unit_str,
            "dimension": str(q.unit.physical_type)
        }
    except Exception as e:
        logger.warning(f"Unit conversion failed for {value} {from_unit_str} -> {to_unit_str}: {e}")
        return {
            "success": False,
            "error": str(e),
            "original_value": value,
            "original_unit": from_unit_str
        }


def standardize_timing_properties(value: float, unit_str: str) -> Dict[str, Any]:
    """
    Takes a period or frequency (e.g. 9.86 s, 3.61 ms, 298.5 Hz) and deterministically
    derives period in seconds, milliseconds, days, and frequency in Hz.
    """
    try:
        unit_lower = unit_str.lower().strip()
        if unit_lower in ['hz', 'mhz', 'khz']:
            freq_hz = value if unit_lower == 'hz' else (value / 1000.0 if unit_lower == 'mhz' else value * 1000.0)
            sec = 1.0 / freq_hz if freq_hz > 0 else 0.0
            return {
                "period_seconds": round(sec, 8),
                "period_ms": round(sec * 1000.0, 4),
                "period_days": round(sec / 86400.0, 6),
                "frequency_hz": round(freq_hz, 4)
            }
        else:
            is_ms = unit_lower in ['ms', 'msec', 'milliseconds']
            is_days = unit_lower in ['d', 'days', 'day']
            is_hours = unit_lower in ['hr', 'hours', 'hrs', 'h']
            
            if is_ms:
                sec = value / 1000.0
            elif is_days:
                sec = value * 86400.0
            elif is_hours:
                sec = value * 3600.0
            else:
                sec = value

            freq = 1.0 / sec if sec > 0 else 0.0
            return {
                "period_seconds": round(sec, 8),
                "period_ms": round(sec * 1000.0, 4),
                "period_days": round(sec / 86400.0, 6),
                "frequency_hz": round(freq, 4)
            }
    except Exception as e:
        logger.warning(f"Failed to standardize timing for {value} {unit_str}: {e}")
        return {"error": str(e)}


def calculate_luminosity_from_redshift(flux_erg_cm2_s: float, redshift_z: float) -> Dict[str, Any]:
    """
    Calculates cosmological luminosity distance and isotropic bolometric/band luminosity
    using Astropy's Planck18 cosmology model: L = 4 * pi * d_L^2 * F.
    """
    try:
        d_l_cm = Planck18.luminosity_distance(redshift_z).to(u.cm).value
        import math
        luminosity_erg_s = 4.0 * math.pi * (d_l_cm ** 2) * flux_erg_cm2_s
        d_l_mpc = Planck18.luminosity_distance(redshift_z).to(u.Mpc).value
        
        return {
            "success": True,
            "redshift_z": redshift_z,
            "luminosity_distance_mpc": round(float(d_l_mpc), 2),
            "luminosity_erg_s": f"{luminosity_erg_s:.4e}",
            "log10_luminosity": round(math.log10(luminosity_erg_s), 3) if luminosity_erg_s > 0 else None
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
