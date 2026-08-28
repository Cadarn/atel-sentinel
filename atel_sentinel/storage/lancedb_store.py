"""Embedded serverless LanceDB vector store for dense embeddings, hybrid search, and ETD residuals."""

import os
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from loguru import logger
import numpy as np
import pyarrow as pa
import lancedb

from atel_sentinel.config import settings
from atel_sentinel.models.atel import ATelDocument, ATelExtractionResult
from atel_sentinel.tools.embedder import astro_embedder

EMBEDDING_DIM = 768


class LanceDBStore:
    def __init__(self, db_uri: Optional[Path] = None):
        self.db_uri = str(db_uri or settings.LANCEDB_URI)
        Path(self.db_uri).mkdir(parents=True, exist_ok=True)
        self._db = lancedb.connect(self.db_uri)
        self._init_tables()

    def _init_tables(self):
        """Initializes or opens vector tables in LanceDB."""
        try:
            # 1. Telegrams Vector Table
            if "telegrams" not in self._db.list_tables():
                schema = pa.schema([
                    pa.field("telegram_number", pa.int64()),
                    pa.field("title", pa.string()),
                    pa.field("published_at", pa.string()),
                    pa.field("primary_source", pa.string()),
                    pa.field("subjects", pa.string()),
                    pa.field("vector", pa.list_(pa.float32(), EMBEDDING_DIM)),
                    pa.field("raw_text", pa.string()),
                    pa.field("indexed_at", pa.string()),
                ])
                self._db.create_table("telegrams", schema=schema)
                logger.info(f"Created LanceDB 'telegrams' vector table at {self.db_uri}")

            # 2. Emerging Topic Residuals Table
            if "residuals" not in self._db.list_tables():
                res_schema = pa.schema([
                    pa.field("telegram_number", pa.int64()),
                    pa.field("title", pa.string()),
                    pa.field("novelty_score", pa.float64()),
                    pa.field("nearest_parents", pa.string()),
                    pa.field("residual_vector", pa.list_(pa.float32(), EMBEDDING_DIM)),
                    pa.field("indexed_at", pa.string()),
                ])
                self._db.create_table("residuals", schema=res_schema)
                logger.info(f"Created LanceDB 'residuals' vector table at {self.db_uri}")
        except Exception as e:
            logger.warning(f"LanceDB init note: {e}")

    @property
    def telegrams_table(self):
        return self._db.open_table("telegrams")

    @property
    def residuals_table(self):
        return self._db.open_table("residuals")

    def index_telegram(self, doc: ATelDocument, extraction: Optional[ATelExtractionResult] = None) -> bool:
        """Embeds and indexes an ATel document into LanceDB."""
        try:
            full_text = f"{doc.title}\n{doc.raw_text}"
            vec = astro_embedder.get_embedding(full_text)
            if len(vec) != EMBEDDING_DIM:
                # Pad or slice to EMBEDDING_DIM if needed
                if len(vec) < EMBEDDING_DIM:
                    vec = np.pad(vec, (0, EMBEDDING_DIM - len(vec)), 'constant')
                else:
                    vec = vec[:EMBEDDING_DIM]

            primary_src = extraction.sources[0].primary_name if extraction and extraction.sources else "Unknown"
            tbl = self.telegrams_table

            # Check if exists and delete for upsert
            try:
                tbl.delete(f"telegram_number = {doc.telegram_number}")
            except Exception:
                pass

            tbl.add([{
                "telegram_number": doc.telegram_number,
                "title": doc.title,
                "published_at": doc.published_at,
                "primary_source": primary_src,
                "subjects": ", ".join(doc.subjects),
                "vector": vec.tolist(),
                "raw_text": doc.raw_text[:1000],
                "indexed_at": datetime.now(timezone.utc).isoformat()
            }])
            logger.debug(f"Indexed ATel #{doc.telegram_number} into LanceDB vector table")
            return True
        except Exception as e:
            logger.warning(f"Failed to index ATel #{doc.telegram_number} in LanceDB: {e}")
            return False

    def semantic_search(
        self,
        query: str,
        limit: int = 5,
        min_score: float = 0.0
    ) -> List[Dict[str, Any]]:
        """Performs fast semantic vector search over all indexed Astronomer's Telegrams."""
        try:
            query_vec = astro_embedder.get_embedding(query)
            if len(query_vec) != EMBEDDING_DIM:
                if len(query_vec) < EMBEDDING_DIM:
                    query_vec = np.pad(query_vec, (0, EMBEDDING_DIM - len(query_vec)), 'constant')
                else:
                    query_vec = query_vec[:EMBEDDING_DIM]

            tbl = self.telegrams_table
            if tbl.count_rows() == 0:
                return []

            results = tbl.search(query_vec.tolist()).limit(limit).to_pandas()
            
            matched = []
            for _, row in results.iterrows():
                # LanceDB distance is L2 by default or cosine distance _distance
                dist = row.get("_distance", 0.0)
                # Approximate cosine similarity from distance
                similarity = max(0.0, 1.0 - float(dist)) if dist <= 2.0 else float(dist)
                
                matched.append({
                    "telegram_number": int(row["telegram_number"]),
                    "title": str(row["title"]),
                    "published_at": str(row["published_at"]),
                    "primary_source": str(row["primary_source"]),
                    "subjects": str(row["subjects"]),
                    "similarity_score": round(similarity, 4),
                    "url": f"https://www.astronomerstelegram.org/?read={int(row['telegram_number'])}"
                })
            return matched
        except Exception as e:
            logger.warning(f"LanceDB semantic search note: {e}")
            return []

    def index_residual(
        self,
        telegram_number: int,
        title: str,
        novelty_score: float,
        residual_vector: np.ndarray,
        nearest_parents: List[str]
    ):
        """Indexes an Emerging Topic Discovery semantic residual vector into LanceDB."""
        try:
            tbl = self.residuals_table
            vec = residual_vector.astype(np.float32)
            if len(vec) != EMBEDDING_DIM:
                if len(vec) < EMBEDDING_DIM:
                    vec = np.pad(vec, (0, EMBEDDING_DIM - len(vec)), 'constant')
                else:
                    vec = vec[:EMBEDDING_DIM]

            try:
                tbl.delete(f"telegram_number = {telegram_number}")
            except Exception:
                pass

            tbl.add([{
                "telegram_number": telegram_number,
                "title": title,
                "novelty_score": float(novelty_score),
                "nearest_parents": ", ".join(nearest_parents),
                "residual_vector": vec.tolist(),
                "indexed_at": datetime.now(timezone.utc).isoformat()
            }])
            logger.debug(f"Saved ETD residual for ATel #{telegram_number} to LanceDB (Novelty={novelty_score:.3f})")
        except Exception as e:
            logger.warning(f"Failed to save residual to LanceDB: {e}")

    def count(self) -> Dict[str, int]:
        """Returns row counts of LanceDB vector tables."""
        try:
            return {
                "telegrams_indexed": self.telegrams_table.count_rows(),
                "residuals_indexed": self.residuals_table.count_rows()
            }
        except Exception:
            return {"telegrams_indexed": 0, "residuals_indexed": 0}


lancedb_store = LanceDBStore()
