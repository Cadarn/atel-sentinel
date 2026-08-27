"""DuckDB analytical storage engine for astronomical metadata, photometry, timing signals, and alert filters."""

import json
from pathlib import Path
from typing import List, Optional, Dict, Any
from loguru import logger
import duckdb
from atel_sentinel.config import settings
from atel_sentinel.models.atel import ATelExtractionResult
from atel_sentinel.tools.astro_coords import angular_separation_arcmin


class DuckDBStore:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = str(db_path or settings.DUCKDB_PATH)
        self._init_db()

    def _init_db(self):
        """Initializes database tables if they do not exist."""
        logger.info(f"Initializing DuckDB storage at: {self.db_path}")
        with duckdb.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS atels (
                    telegram_number INTEGER PRIMARY KEY,
                    title VARCHAR,
                    published_at VARCHAR,
                    model_used VARCHAR,
                    raw_json JSON,
                    extracted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE TABLE IF NOT EXISTS sources (
                    source_id VARCHAR,
                    telegram_number INTEGER,
                    primary_name VARCHAR,
                    canonical_id VARCHAR,
                    source_type VARCHAR,
                    ra_deg DOUBLE,
                    dec_deg DOUBLE,
                    healpix_idx INTEGER
                );

                CREATE TABLE IF NOT EXISTS observations (
                    telegram_number INTEGER,
                    event_type VARCHAR,
                    facility VARCHAR,
                    regime VARCHAR,
                    instrument VARCHAR,
                    filter_band VARCHAR
                );

                CREATE TABLE IF NOT EXISTS measurements (
                    telegram_number INTEGER,
                    filter_or_band VARCHAR,
                    regime VARCHAR,
                    apparent_magnitude DOUBLE,
                    flux_mcrab DOUBLE,
                    flux_erg_cm2_s DOUBLE,
                    flux_density_mjy DOUBLE,
                    energy_min_kev DOUBLE,
                    energy_max_kev DOUBLE,
                    is_upper_limit BOOLEAN
                );

                CREATE TABLE IF NOT EXISTS timing_signals (
                    telegram_number INTEGER,
                    signal_type VARCHAR,
                    period_seconds DOUBLE,
                    period_ms DOUBLE,
                    period_days DOUBLE,
                    frequency_hz DOUBLE,
                    dispersion_measure_dm DOUBLE
                );

                CREATE TABLE IF NOT EXISTS topics (
                    telegram_number INTEGER,
                    uat_id VARCHAR,
                    concept_name VARCHAR,
                    hierarchical_path VARCHAR,
                    confidence DOUBLE
                );
            """)

    def save_extraction(self, extraction: ATelExtractionResult):
        """Saves a structured extraction result across DuckDB tables."""
        raw_json = extraction.model_dump_json()
        with duckdb.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO atels (telegram_number, title, published_at, model_used, raw_json)
                VALUES (?, ?, ?, ?, ?)
            """, [extraction.telegram_number, extraction.title, extraction.published_at, extraction.model_used, raw_json])

            conn.execute("DELETE FROM sources WHERE telegram_number = ?", [extraction.telegram_number])
            conn.execute("DELETE FROM observations WHERE telegram_number = ?", [extraction.telegram_number])
            conn.execute("DELETE FROM measurements WHERE telegram_number = ?", [extraction.telegram_number])
            conn.execute("DELETE FROM timing_signals WHERE telegram_number = ?", [extraction.telegram_number])
            conn.execute("DELETE FROM topics WHERE telegram_number = ?", [extraction.telegram_number])

            for src in extraction.sources:
                ra = src.coordinates.ra_deg if src.coordinates else None
                dec = src.coordinates.dec_deg if src.coordinates else None
                hp = src.coordinates.healpix_idx_nside64 if src.coordinates else None
                
                if ra is None and extraction.coordinates:
                    ra = extraction.coordinates[0].ra_deg
                    dec = extraction.coordinates[0].dec_deg
                    hp = extraction.coordinates[0].healpix_idx_nside64

                conn.execute("""
                    INSERT INTO sources (source_id, telegram_number, primary_name, canonical_id, source_type, ra_deg, dec_deg, healpix_idx)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, [src.canonical_id, extraction.telegram_number, src.primary_name, src.canonical_id, src.source_type, ra, dec, hp])

            for obs in extraction.observations:
                for fac in obs.facilities:
                    conn.execute("""
                        INSERT INTO observations (telegram_number, event_type, facility, regime, instrument, filter_band)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, [extraction.telegram_number, obs.event_type, fac.name, fac.regime, ", ".join(obs.instruments), ", ".join(obs.spectral_bands)])

                for m in obs.measurements:
                    conn.execute("""
                        INSERT INTO measurements (telegram_number, filter_or_band, regime, apparent_magnitude, flux_mcrab, flux_erg_cm2_s, flux_density_mjy, energy_min_kev, energy_max_kev, is_upper_limit)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, [extraction.telegram_number, m.filter_or_band_name, m.regime, m.apparent_magnitude, m.flux_mcrab, m.flux_erg_cm2_s, m.flux_density_mjy, m.energy_min_kev, m.energy_max_kev, m.is_upper_limit])

                for t in obs.timing_signals:
                    conn.execute("""
                        INSERT INTO timing_signals (telegram_number, signal_type, period_seconds, period_ms, period_days, frequency_hz, dispersion_measure_dm)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, [extraction.telegram_number, t.signal_type, t.period_seconds, t.period_ms, t.period_days, t.frequency_hz, t.dispersion_measure_dm])

            for topic in extraction.topics.uat_concepts:
                conn.execute("""
                    INSERT INTO topics (telegram_number, uat_id, concept_name, hierarchical_path, confidence)
                    VALUES (?, ?, ?, ?, ?)
                """, [extraction.telegram_number, topic.uat_id, topic.name, topic.hierarchical_path, topic.confidence])

        logger.info(f"Saved ATel #{extraction.telegram_number} to DuckDB")

    def query_pulsar_and_flux_alerts(
        self,
        require_spin_period: bool = True,
        max_optical_v_mag: Optional[float] = None,
        min_mcrab_flux: Optional[float] = None,
        match_mode: str = "OR"
    ) -> List[Dict[str, Any]]:
        """
        Queries and aggregates alerts into deduplicated transient cards with flexible AND/OR boolean logic.
        """
        with duckdb.connect(self.db_path) as conn:
            # Fetch all telegrams with timing and measurements
            rows = conn.execute("""
                SELECT 
                    a.telegram_number,
                    a.title,
                    a.published_at,
                    a.raw_json,
                    s.primary_name,
                    s.canonical_id,
                    s.source_type,
                    t.signal_type,
                    t.period_seconds,
                    t.period_ms,
                    m.filter_or_band,
                    m.apparent_magnitude,
                    m.flux_mcrab
                FROM atels a
                LEFT JOIN sources s ON a.telegram_number = s.telegram_number
                LEFT JOIN timing_signals t ON a.telegram_number = t.telegram_number
                LEFT JOIN measurements m ON a.telegram_number = m.telegram_number
            """).fetchall()

        # Aggregate by telegram_number
        grouped: Dict[int, Dict[str, Any]] = {}
        for r in rows:
            t_num, title, pub, raw_json_str, p_name, c_id, s_type, sig_type, p_sec, p_ms, band, mag, mcrab = r
            if t_num not in grouped:
                extracted = json.loads(raw_json_str) if raw_json_str else {}
                grouped[t_num] = {
                    "telegram_number": t_num,
                    "title": title,
                    "published_at": pub,
                    "primary_name": p_name or "Unknown Source",
                    "canonical_id": c_id or "—",
                    "source_type": s_type or "Transient",
                    "url": f"https://www.astronomerstelegram.org/?read={t_num}",
                    "timing_signals": [],
                    "measurements": [],
                    "extracted_data": extracted,
                    "matched_criteria": set()
                }

            if p_sec is not None:
                timing_str = f"{sig_type or 'Period'}: {p_sec} s ({p_ms} ms)"
                if timing_str not in grouped[t_num]["timing_signals"]:
                    grouped[t_num]["timing_signals"].append(timing_str)

            if band is not None:
                val_str = f"{band} = {mag} mag" if mag is not None else f"{band} = {mcrab} mCrab"
                if val_str not in grouped[t_num]["measurements"]:
                    grouped[t_num]["measurements"].append(val_str)

            # Evaluate individual conditions for this row
            if require_spin_period and p_sec is not None:
                grouped[t_num]["matched_criteria"].add("Spin Period Detected")
            if max_optical_v_mag is not None and mag is not None and mag <= max_optical_v_mag:
                grouped[t_num]["matched_criteria"].add(f"Optical Brightness: {band} = {mag} mag (<= {max_optical_v_mag})")
            if min_mcrab_flux is not None and mcrab is not None and mcrab >= min_mcrab_flux:
                grouped[t_num]["matched_criteria"].add(f"High-Energy Flux: {mcrab} mCrab (>= {min_mcrab_flux})")

        # Filter according to AND / OR logic
        results: List[Dict[str, Any]] = []
        for t_num, data in grouped.items():
            has_spin = any("Spin Period Detected" in c for c in data["matched_criteria"]) if require_spin_period else True
            has_v_match = any("Optical Brightness" in c for c in data["matched_criteria"]) if max_optical_v_mag is not None else False
            has_mcrab_match = any("High-Energy Flux" in c for c in data["matched_criteria"]) if min_mcrab_flux is not None else False

            if not has_spin:
                continue

            if match_mode.upper() == "AND":
                # Must satisfy both flux conditions if both provided
                qualifies = True
                if max_optical_v_mag is not None and not has_v_match:
                    qualifies = False
                if min_mcrab_flux is not None and not has_mcrab_match:
                    qualifies = False
            else:  # OR mode
                qualifies = has_v_match or has_mcrab_match if (max_optical_v_mag is not None or min_mcrab_flux is not None) else True

            if qualifies:
                data["matched_reasons"] = list(data["matched_criteria"])
                results.append(data)

        return results

    def query_cone_search(self, center_ra_deg: float, center_dec_deg: float, radius_arcmin: float = 30.0) -> List[Dict[str, Any]]:
        """Performs a spatial cone search against all indexed astronomical sources."""
        with duckdb.connect(self.db_path) as conn:
            rows = conn.execute("""
                SELECT s.telegram_number, a.title, a.published_at, s.primary_name, s.canonical_id, s.source_type, s.ra_deg, s.dec_deg
                FROM sources s
                JOIN atels a ON s.telegram_number = a.telegram_number
                WHERE s.ra_deg IS NOT NULL AND s.dec_deg IS NOT NULL
            """).fetchall()

            matched = []
            for r in rows:
                t_num, title, pub, p_name, c_id, s_type, ra, dec = r
                sep_arcmin = angular_separation_arcmin(center_ra_deg, center_dec_deg, ra, dec)
                if sep_arcmin <= radius_arcmin:
                    matched.append({
                        "telegram_number": t_num,
                        "title": title,
                        "published_at": pub,
                        "primary_name": p_name,
                        "canonical_id": c_id,
                        "source_type": s_type,
                        "ra_deg": round(ra, 4),
                        "dec_deg": round(dec, 4),
                        "separation_arcmin": round(sep_arcmin, 3),
                        "url": f"https://www.astronomerstelegram.org/?read={t_num}"
                    })
            
            matched.sort(key=lambda x: x["separation_arcmin"])
            return matched


duckdb_store = DuckDBStore()
