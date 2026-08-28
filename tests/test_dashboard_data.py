"""Tests for ATel-Sentinel Dashboard Data & Coordinate Engine."""

import unittest
from atel_sentinel.atel_sentinel import calculate_aitoff_svg_coords, TARGET_PRESETS
from atel_sentinel.tools.astro_coords import parse_and_validate_coordinates, angular_separation_arcmin
from atel_sentinel.tools.simbad_resolver import standardize_simbad_otype


class TestDashboardDataEngine(unittest.TestCase):
    def test_standardize_simbad_otype(self):
        self.assertEqual(standardize_simbad_otype("LXB"), "LMXB (Low-Mass X-ray Binary)")
        self.assertEqual(standardize_simbad_otype("HXB"), "HMXB (High-Mass X-ray Binary)")
        self.assertEqual(standardize_simbad_otype("XRB"), "X-ray Binary")
        self.assertEqual(standardize_simbad_otype("SN"), "Supernova")
        self.assertEqual(standardize_simbad_otype("FRB"), "Fast Radio Burst")

    def test_aitoff_projection_math(self):
        # Center (RA 180, Dec 0) should project to center of SVG (340, 170)
        pt_center = calculate_aitoff_svg_coords(180.0, 0.0, width=680, height=340)
        self.assertLess(abs(pt_center["x"] - 340.0), 1.0)
        self.assertLess(abs(pt_center["y"] - 170.0), 1.0)

        # North pole (Dec +90) should project to top center
        pt_north = calculate_aitoff_svg_coords(180.0, 90.0, width=680, height=340)
        self.assertLess(abs(pt_north["x"] - 340.0), 1.0)
        self.assertLess(pt_north["y"], 170.0)

    def test_sexagesimal_parsing(self):
        coord_str = "14:03:38.58, +54:18:42.1"
        parsed = parse_and_validate_coordinates(coord_str)
        self.assertIsNotNone(parsed)
        self.assertEqual(round(parsed.ra_deg, 2), 210.91)
        self.assertEqual(round(parsed.dec_deg, 2), 54.31)

    def test_angular_separation(self):
        # SN 2023ixf and center of M101
        sep = angular_separation_arcmin(210.9108, 54.3117, 210.9108, 54.3117)
        self.assertEqual(sep, 0.0)

        # Separation to offset target
        sep_offset = angular_separation_arcmin(210.9108, 54.3117, 210.95, 54.35)
        self.assertGreater(sep_offset, 0.0)

    def test_target_presets(self):
        self.assertIn("SN 2023ixf (M101)", TARGET_PRESETS)
        self.assertIn("MAXI J1820+070 (ASASSN-18ey)", TARGET_PRESETS)
        self.assertGreater(TARGET_PRESETS["SN 2023ixf (M101)"]["ra"], 0)

    def test_rss_poller_dedup(self):
        from atel_sentinel.ingest.rss_poller import get_indexed_telegram_numbers
        nums = get_indexed_telegram_numbers()
        self.assertIsInstance(nums, set)


if __name__ == "__main__":
    unittest.main()
