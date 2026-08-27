"""DuckDB analytical storage engine for astronomical metadata, photometry, and spatial cone searches."""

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
                    filter_band VARCHAR,
                    magnitude_or_flux DOUBLE,
                    is_upper_limit BOOLEAN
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
            conn.execute("DELETE FROM topics WHERE telegram_number = ?", [extraction.telegram_number])

            # Insert sources & coordinates
            for src in extraction.sources:
                ra = src.coordinates.ra_deg if src.coordinates else None
                dec = src.coordinates.dec_deg if src.coordinates else None
                hp = src.coordinates.healpix_idx_nside64 if src.coordinates else None
                
                # If source coords not set, take first extracted coordinate if available
                if ra is None and extraction.coordinates:
                    ra = extraction.coordinates[0].ra_deg
                    dec = extraction.coordinates[0].dec_deg
                    hp = extraction.coordinates[0].healpix_idx_nside64

                conn.execute("""
                    INSERT INTO sources (source_id, telegram_number, primary_name, canonical_id, source_type, ra_deg, dec_deg, healpix_idx)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, [src.canonical_id, extraction.telegram_number, src.primary_name, src.canonical_id, src.source_type, ra, dec, hp])

            # Insert observations
            for obs in extraction.observations:
                for fac in obs.facilities:
                    conn.execute("""
                        INSERT INTO observations (telegram_number, event_type, facility, regime, instrument, filter_band, magnitude_or_flux, is_upper_limit)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, [extraction.telegram_number, obs.event_type, fac.name, fac.regime, ", ".join(obs.instruments), ", ".join(obs.spectral_bands), None, False])

            # Insert topics
            for topic in extraction.topics.uat_concepts:
                conn.execute("""
                    INSERT INTO topics (telegram_number, uat_id, concept_name, hierarchical_path, confidence)
                    VALUES (?, ?, ?, ?, ?)
                """, [extraction.telegram_number, topic.uat_id, topic.name, topic.hierarchical_path, topic.confidence])

        logger.info(f"Saved ATel #{extraction.telegram_number} to DuckDB")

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

    def get_all_atels(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns the most recent ATels."""
        with duckdb.connect(self.db_path) as conn:
            rows = conn.execute("""
                SELECT telegram_number, title, published_at, model_used, raw_json
                FROM atels
                ORDER BY telegram_number DESC
                LIMIT ?
            """, [limit]).fetchall()
            
            results = []
            for r in rows:
                results.append({
                    "telegram_number": r[0],
                    "title": r[1],
                    "published_at": r[2],
                    "model_used": r[3],
                    "data": json.loads(r[4]) if r[4] else {}
                })
            return results


duckdb_store = DuckDBStore()
