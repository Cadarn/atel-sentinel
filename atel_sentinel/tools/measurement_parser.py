"""Deterministic regex extraction and normalization for timing signals, flux measurements, and energy bands."""

import re
from typing import List
from loguru import logger
from atel_sentinel.models.observation import TimingSignal, StandardizedFlux


def extract_timing_signals_from_text(text: str) -> List[TimingSignal]:
    """
    Extracts spin periods, pulses, orbital periods, dispersion measures, and QPOs from text.
    """
    signals: List[TimingSignal] = []
    seen_periods = set()

    # 1. Spin / Pulse Period (e.g. "spin period of 9.86 s", "9.86s pulsations", "pulse period P = 3.61 ms")
    p1 = re.findall(r'(?i)(?:spin\s+period|pulse\s+period|pulsations?)\s*(?:of|is|at|[:=~])?\s*(\d+(?:\.\d+)?)\s*(s|sec|seconds|ms|milliseconds)\b', text)
    p2 = re.findall(r'(?i)\b(\d+(?:\.\d+)?)\s*(s|sec|ms)\s+(?:pulsations?|spin|pulse|period)\b', text)
    
    for val_str, unit in p1 + p2:
        try:
            val = float(val_str)
            is_ms = unit.lower() in ['ms', 'milliseconds']
            sec = val / 1000.0 if is_ms else val
            ms = val if is_ms else val * 1000.0
            
            if sec not in seen_periods:
                seen_periods.add(sec)
                freq = 1.0 / sec if sec > 0 else None
                signals.append(TimingSignal(
                    signal_type="Spin Period",
                    period_seconds=round(sec, 8),
                    period_ms=round(ms, 4),
                    frequency_hz=round(freq, 4) if freq else None
                ))
        except Exception:
            pass

    # 2. Orbital Period (e.g. "orbital period of 27.6 days", "P_orb = 3.4 d")
    p_orb = re.findall(r'(?i)(?:orbital\s+period|binary\s+period|P_orb)\s*(?:of|is|estimated\s+at|[:=~])?\s*(\d+(?:\.\d+)?)\s*(d|days|hr|hours|hrs)\b', text)
    for val_str, unit in p_orb:
        try:
            val = float(val_str)
            days = val if unit.lower() in ['d', 'days'] else val / 24.0
            if days not in seen_periods:
                seen_periods.add(days)
                signals.append(TimingSignal(
                    signal_type="Orbital Period",
                    period_days=round(days, 4),
                    period_seconds=round(days * 86400.0, 2)
                ))
        except Exception:
            pass

    # 3. Dispersion Measure (DM) for FRBs / Pulsars
    dm_matches = re.findall(r'(?i)(?:dispersion\s+measure|DM)\s*(?:\(DM\))?\s*(?:of|is|at|[:=~])?\s*(\d+(?:\.\d+)?)\s*(?:pc[\s/]*cm[\^3]*-3|pc/cm3|pc\s*cm\^-3)?', text)
    for val_str in dm_matches:
        try:
            val = float(val_str)
            if val > 5.0 and val not in seen_periods:
                seen_periods.add(val)
                signals.append(TimingSignal(
                    signal_type="Dispersion Measure",
                    dispersion_measure_dm=val
                ))
        except Exception:
            pass

    # 4. Quasi-Periodic Oscillations (QPOs)
    qpo_matches = re.findall(r'(?i)(?:QPO|quasi-periodic\s+oscillation)\s*(?:at|frequency\s*of|frequency)?\s*[:=~]?\s*(\d+(?:\.\d+)?)\s*(Hz|mHz|kHz)\b', text)
    for val_str, unit in qpo_matches:
        try:
            val = float(val_str)
            hz = val if unit.lower() == 'hz' else (val / 1000.0 if unit.lower() == 'mhz' else val * 1000.0)
            signals.append(TimingSignal(
                signal_type="QPO",
                frequency_hz=hz,
                period_seconds=round(1.0 / hz, 4) if hz > 0 else None
            ))
        except Exception:
            pass

    if signals:
        logger.debug(f"Extracted {len(signals)} timing signals from text")
    return signals


def extract_standardized_fluxes_from_text(text: str) -> List[StandardizedFlux]:
    """
    Extracts optical magnitudes, mCrab fluxes, X-ray erg/cm2/s values, and radio flux densities.
    """
    fluxes: List[StandardizedFlux] = []

    # 1. mCrab X-ray fluxes (e.g. "240 mCrab in the 20-60 keV band", "150 mCrab")
    mcrab_matches = re.findall(r'(?i)(\d+(?:\.\d+)?)\s*(mCrab|Crab)\s*(?:\(?\s*(?:in\s+the\s+)?(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*keV\s*\)?)?', text)
    for val_str, unit, e_min_str, e_max_str in mcrab_matches:
        try:
            val = float(val_str)
            mcrab = val if unit.lower() == 'mcrab' else val * 1000.0
            e_min = float(e_min_str) if e_min_str else 20.0
            e_max = float(e_max_str) if e_max_str else 60.0
            fluxes.append(StandardizedFlux(
                filter_or_band_name=f"{int(e_min)}-{int(e_max)} keV" if e_min_str else "X-ray",
                regime="X-ray",
                energy_min_kev=e_min,
                energy_max_kev=e_max,
                flux_mcrab=mcrab
            ))
        except Exception:
            pass

    # 2. Optical / UV Apparent Magnitudes (e.g. "V = 14.2 mag", "V = 14.8 +/- 0.1", "unfiltered magnitude of 14.9")
    mag_filter_matches = re.findall(r'(?i)\b([UBVRIugriz]|UVW1|UVM2|UVW2)\s*[:=~]\s*(\d+(?:\.\d+)?)(?:\s*(?:\+\/-|\+/-|\+-)\s*(\d+(?:\.\d+)?))?', text)
    for band, val_str, err_str in mag_filter_matches:
        try:
            mag = float(val_str)
            err = float(err_str) if err_str else None
            fluxes.append(StandardizedFlux(
                filter_or_band_name=band.upper(),
                regime="Optical/UV",
                apparent_magnitude=mag,
                magnitude_uncertainty=err
            ))
        except Exception:
            pass

    gen_mag_matches = re.findall(r'(?i)(?:magnitude\s+(?:of\s+)?|mag\s*[:=~]?\s*)(\d{1,2}(?:\.\d+)?)', text)
    if not mag_filter_matches and gen_mag_matches:
        for val_str in gen_mag_matches[:2]:
            try:
                mag = float(val_str)
                if 5.0 <= mag <= 24.0:
                    fluxes.append(StandardizedFlux(
                        filter_or_band_name="Optical (unfiltered)",
                        regime="Optical",
                        apparent_magnitude=mag
                    ))
            except Exception:
                pass

    # 3. Erg/cm2/s Unabsorbed X-ray / Gamma-ray Fluxes
    erg_matches = re.findall(r'(?i)(\d+(?:\.\d+)?(?:e[+-]?\d+|\s*[xX*]\s*10\^?[+-]?\d+)?)\s*(?:erg[\s/]*cm[\^2]*-2[\s/]*s[\^1]*-1|erg/cm2/s)\s*(?:\(?\s*(?:in\s+the\s+)?(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*keV\s*\)?)?', text)
    for val_str, e_min_str, e_max_str in erg_matches:
        try:
            clean_val = val_str.replace(" ", "").replace("x10^", "e").replace("X10^", "e")
            val = float(clean_val)
            e_min = float(e_min_str) if e_min_str else 0.5
            e_max = float(e_max_str) if e_max_str else 10.0
            fluxes.append(StandardizedFlux(
                filter_or_band_name=f"{e_min}-{e_max} keV" if e_min_str else "0.5-10 keV",
                regime="X-ray",
                energy_min_kev=e_min,
                energy_max_kev=e_max,
                flux_erg_cm2_s=val
            ))
        except Exception:
            pass

    # 4. Radio Flux Densities in mJy or Jy
    radio_matches = re.findall(r'(?i)(\d+(?:\.\d+)?)\s*(mJy|Jy)\s*(?:\(?\s*(?:at\s+)?(\d+(?:\.\d+)?)\s*(MHz|GHz)\s*\)?)?', text)
    for val_str, unit, freq_str, freq_unit in radio_matches:
        try:
            val = float(val_str)
            mjy = val if unit.lower() == 'mjy' else val * 1000.0
            freq_ghz = None
            if freq_str:
                f_val = float(freq_str)
                freq_ghz = f_val if freq_unit.lower() == 'ghz' else f_val / 1000.0
            fluxes.append(StandardizedFlux(
                filter_or_band_name=f"{freq_str} {freq_unit}" if freq_str else "Radio",
                regime="Radio",
                frequency_ghz=freq_ghz,
                flux_density_mjy=mjy
            ))
        except Exception:
            pass

    if fluxes:
        logger.debug(f"Extracted {len(fluxes)} standardized fluxes from text")
    return fluxes
