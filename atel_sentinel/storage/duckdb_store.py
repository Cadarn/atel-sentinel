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

            # Delete prior records for this telegram
            conn.execute("DELETE FROM sources WHERE telegram_number = ?", [extraction.telegram_number])
            conn.execute("DELETE FROM observations WHERE telegram_number = ?", [extraction.telegram_number])
            conn.execute("DELETE FROM measurements WHERE telegram_number = ?", [extraction.telegram_number])
            conn.execute("DELETE FROM timing_signals WHERE telegram_number = ?", [extraction.telegram_number])
            conn.execute("DELETE FROM topics WHERE telegram_number = ?", [extraction.telegram_number])

            # Insert sources & coordinates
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

            # Insert observations, measurements, and timing signals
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

            # Insert topics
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
        min_mcrab_flux: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        Queries for sources meeting timing and flux constraints:
        e.g. Detect pulsars/periodic sources with (V <= 15 mag OR flux >= 100 mCrab).
        """
        with duckdb.connect(self.db_path) as conn:
            query = """
                SELECT DISTINCT 
                    a.telegram_number, 
                    a.title,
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
                JOIN timing_signals t ON a.telegram_number = t.telegram_number
                JOIN measurements m ON a.telegram_number = m.telegram_number
                WHERE 1=1
            """
            params = []
            if require_spin_period:
                query += " AND t.signal_type = 'Spin Period' AND t.period_seconds IS NOT NULL"
            
            # Complex condition: (V <= max_mag OR mCrab >= min_flux)
            conds = []
            if max_optical_v_mag is not None:
                conds.append("(m.apparent_magnitude IS NOT NULL AND m.apparent_magnitude <= ?)")
                params.append(max_optical_v_mag)
            if min_mcrab_flux is not None:
                conds.append("(m.flux_mcrab IS NOT NULL AND m.flux_mcrab >= ?)")
                params.append(min_mcrab_flux)

            if conds:
                query += f" AND ({' OR '.join(conds)})"

            rows = conn.execute(query, params).fetchall()
            results = []
            for r in rows:
                results.append({
                    "telegram_number": r[0],
                    "title": r[1],
                    "source_name": r[2],
                    "canonical_id": r[3],
                    "source_type": r[4],
                    "signal_type": r[5],
                    "period_seconds": r[6],
                    "period_ms": r[7],
                    "filter_or_band": r[8],
                    "apparent_magnitude": r[9],
                    "flux_mcrab": r[10]
                })
            return results

    def query_cone_search(self, center_ra_deg: float, center_dec_deg: float, radius_arcmin: float = 30.0) -> List[Dict[str, Any]]:
        """Performs a spatial cone search against all indexed astronomical sources."""
        with duckdb.connect(self.db_path) as conn:
            rows = conn.execute("""
                SELECT s.telegram_number, a.title, s.primary_name, s.canonical_id, s.source_type, s.ra_deg, s.dec_deg
                FROM sources s
                JOIN atels a ON s.telegram_number = a.telegram_number
                WHERE s.ra_deg IS NOT NULL AND s.dec_deg IS NOT NULL
            """).fetchall()

            matched = []
            for r in rows:
                t_num, title, p_name, c_id, s_type, ra, dec = r
                sep_arcmin = angular_separation_arcmin(center_ra_deg, center_dec_deg, ra, dec)
                if sep_arcmin <= radius_arcmin:
                    matched.append({
                        "telegram_number": t_num,
                        "title": title,
                        "primary_name": p_name,
                        "canonical_id": c_id,
                        "source_type": s_type,
                        "ra_deg": ra,
                        "dec_deg": dec,
                        "separation_arcmin": round(sep_arcmin, 3)
                    })
            
            matched.sort(key=lambda x: x["separation_arcmin"])
            return matched


duckdb_store = DuckDBStore()
