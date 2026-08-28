"""Tests for the deterministic measurement parser — the most complex regex extraction module."""

import unittest
from atel_sentinel.tools.measurement_parser import (
    extract_timing_signals_from_text,
    extract_standardized_fluxes_from_text,
)


class TestTimingSignalExtraction(unittest.TestCase):
    """Validates spin period, orbital period, DM, and QPO extraction from free text."""

    def test_spin_period_seconds(self):
        text = "Timing analysis detects a spin period of 9.86 s (frequency 0.1014 Hz)."
        signals = extract_timing_signals_from_text(text)
        spin_signals = [s for s in signals if s.signal_type == "Spin Period"]
        self.assertGreaterEqual(len(spin_signals), 1)
        self.assertAlmostEqual(spin_signals[0].period_seconds, 9.86, places=2)
        self.assertAlmostEqual(spin_signals[0].period_ms, 9860.0, places=0)

    def test_spin_period_milliseconds(self):
        text = "The source exhibits 3.61 ms pulsations."
        signals = extract_timing_signals_from_text(text)
        spin_signals = [s for s in signals if s.signal_type == "Spin Period"]
        self.assertGreaterEqual(len(spin_signals), 1)
        self.assertAlmostEqual(spin_signals[0].period_seconds, 0.00361, places=5)
        self.assertAlmostEqual(spin_signals[0].period_ms, 3.61, places=2)

    def test_orbital_period_days(self):
        text = "Binary orbital period is estimated at P_orb = 27.6 days."
        signals = extract_timing_signals_from_text(text)
        orb_signals = [s for s in signals if s.signal_type == "Orbital Period"]
        self.assertGreaterEqual(len(orb_signals), 1)
        self.assertAlmostEqual(orb_signals[0].period_days, 27.6, places=1)

    def test_dispersion_measure(self):
        text = "a dispersion measure (DM) of 1450.2 pc/cm3"
        signals = extract_timing_signals_from_text(text)
        dm_signals = [s for s in signals if s.signal_type == "Dispersion Measure"]
        self.assertGreaterEqual(len(dm_signals), 1)
        self.assertAlmostEqual(dm_signals[0].dispersion_measure_dm, 1450.2, places=1)

    def test_qpo_extraction(self):
        text = "Timing analysis reveals a strong low-frequency QPO at 0.15 Hz."
        signals = extract_timing_signals_from_text(text)
        qpo_signals = [s for s in signals if s.signal_type == "QPO"]
        self.assertGreaterEqual(len(qpo_signals), 1)
        self.assertAlmostEqual(qpo_signals[0].frequency_hz, 0.15, places=2)

    def test_no_duplicates(self):
        text = "spin period of 9.86 s, pulsations at 9.86 s detected"
        signals = extract_timing_signals_from_text(text)
        spin_signals = [s for s in signals if s.signal_type == "Spin Period"]
        # Dedup by period_seconds should prevent duplicates
        periods = [s.period_seconds for s in spin_signals]
        self.assertEqual(len(periods), len(set(periods)))

    def test_empty_text_returns_empty(self):
        self.assertEqual(extract_timing_signals_from_text(""), [])
        self.assertEqual(extract_timing_signals_from_text("Nothing of interest here."), [])


class TestFluxExtraction(unittest.TestCase):
    """Validates mCrab, magnitude, erg/cm2/s, and radio mJy extraction."""

    def test_mcrab_with_energy_band(self):
        text = "INTEGRAL measures an intense flux of 240 mCrab in the 20-60 keV band."
        fluxes = extract_standardized_fluxes_from_text(text)
        mcrab_hits = [f for f in fluxes if f.flux_mcrab is not None]
        self.assertGreaterEqual(len(mcrab_hits), 1)
        self.assertAlmostEqual(mcrab_hits[0].flux_mcrab, 240.0, places=0)
        self.assertEqual(mcrab_hits[0].regime, "X-ray")

    def test_optical_magnitude_with_filter(self):
        text = "Optical photometry confirms V = 14.2 mag."
        fluxes = extract_standardized_fluxes_from_text(text)
        mag_hits = [f for f in fluxes if f.apparent_magnitude is not None]
        self.assertGreaterEqual(len(mag_hits), 1)
        self.assertAlmostEqual(mag_hits[0].apparent_magnitude, 14.2, places=1)
        self.assertEqual(mag_hits[0].filter_or_band_name, "V")

    def test_magnitude_with_uncertainty(self):
        text = "V = 14.8 +/- 0.1 mag"
        fluxes = extract_standardized_fluxes_from_text(text)
        mag_hits = [f for f in fluxes if f.apparent_magnitude is not None]
        self.assertGreaterEqual(len(mag_hits), 1)
        self.assertAlmostEqual(mag_hits[0].apparent_magnitude, 14.8, places=1)

    def test_radio_flux_jy(self):
        text = "peak flux density of 12.4 Jy at 1284 MHz"
        fluxes = extract_standardized_fluxes_from_text(text)
        radio_hits = [f for f in fluxes if f.regime == "Radio"]
        self.assertGreaterEqual(len(radio_hits), 1)
        # 12.4 Jy = 12400 mJy
        self.assertAlmostEqual(radio_hits[0].flux_density_mjy, 12400.0, places=0)

    def test_erg_flux(self):
        text = "unabsorbed flux of 4.2e-8 erg/cm2/s"
        fluxes = extract_standardized_fluxes_from_text(text)
        erg_hits = [f for f in fluxes if f.flux_erg_cm2_s is not None]
        self.assertGreaterEqual(len(erg_hits), 1)
        self.assertAlmostEqual(erg_hits[0].flux_erg_cm2_s, 4.2e-8, places=12)

    def test_empty_text_returns_empty(self):
        self.assertEqual(extract_standardized_fluxes_from_text(""), [])


if __name__ == "__main__":
    unittest.main()
