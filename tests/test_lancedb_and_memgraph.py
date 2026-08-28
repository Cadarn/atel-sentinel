"""Tests for LanceDB embedded vector store and Memgraph Cypher Knowledge Graph generation."""

import unittest
import numpy as np
from atel_sentinel.models.atel import ATelDocument, ATelExtractionResult, Citation
from atel_sentinel.models.source import AstronomicalSource, SourceAlias
from atel_sentinel.models.coordinate import SkyCoordinate
from atel_sentinel.models.observation import ObservationEvent, Facility
from atel_sentinel.models.topic import TopicClassification, UATConcept, EmergingTopicCandidate
from atel_sentinel.storage.lancedb_store import LanceDBStore
from atel_sentinel.storage.memgraph_store import MemgraphStore
from atel_sentinel.ingest.sample_loader import load_sample_atels


class TestLanceDBStore(unittest.TestCase):
    """Validates embedded LanceDB vector storage, semantic search, and residual persistence."""

    def setUp(self):
        import tempfile
        from pathlib import Path
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = LanceDBStore(db_uri=Path(self.temp_dir.name))

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_index_and_semantic_search(self):
        samples = load_sample_atels()[:3]
        for doc in samples:
            success = self.store.index_telegram(doc)
            self.assertTrue(success)

        counts = self.store.count()
        self.assertEqual(counts["telegrams_indexed"], 3)

        # Semantic query
        results = self.store.semantic_search("bright optical supernova transient in M101", limit=2)
        self.assertGreaterEqual(len(results), 1)
        self.assertIn("telegram_number", results[0])
        self.assertIn("similarity_score", results[0])

    def test_residual_indexing(self):
        residual_vec = np.random.randn(768).astype(np.float32)
        self.store.index_residual(
            telegram_number=11727,
            title="ATLAS18qqn (AT2018cow): Fast Blue Optical Transient",
            novelty_score=0.482,
            residual_vector=residual_vec,
            nearest_parents=["Supernovae", "Transients"]
        )

        counts = self.store.count()
        self.assertEqual(counts["residuals_indexed"], 1)


class TestMemgraphCypherExport(unittest.TestCase):
    """Validates Cypher statement generation for Memgraph Lab and Cypher Shell."""

    def setUp(self):
        self.store = MemgraphStore()

    def test_export_cypher_script(self):
        extraction = ATelExtractionResult(
            telegram_number=16042,
            title="Optical Discovery of SN 2023ixf in M101",
            published_at="2023-05-19 18:24:00 UTC",
            sources=[
                AstronomicalSource(
                    canonical_id="SN 2023ixf",
                    primary_name="SN 2023ixf",
                    source_type="Supernova",
                    coordinates=SkyCoordinate(ra_deg=210.91, dec_deg=54.31, healpix_idx_nside64=1234),
                    aliases=[
                        SourceAlias(name="ZTF23aabslsp", catalog="ZTF"),
                        SourceAlias(name="Gaia23bip", catalog="Gaia")
                    ]
                )
            ],
            observations=[
                ObservationEvent(
                    event_type="Astronomical Report",
                    facilities=[Facility(name="Liverpool Telescope", regime="Optical")]
                )
            ],
            topics=TopicClassification(
                primary_discipline="High-Energy Astrophysics",
                uat_concepts=[UATConcept(uat_id="1668", name="Supernovae", hierarchical_path="Transients/Supernovae")]
            ),
            citations=Citation(referenced_atels=[16040, 16041])
        )

        script = self.store.export_cypher_script([extraction])
        self.assertIn("MERGE (a_16042:ATel {telegram_number: 16042})", script)
        self.assertIn("MERGE (s_SN_2023ixf:Source", script)
        self.assertIn("MERGE (a)-[:REPORTS_ON]->(s);", script)
        self.assertIn("MERGE (s)-[:HAS_ALIAS]->(al);", script)
        self.assertIn("MERGE (a)-[:OBSERVED_WITH]->(f);", script)
        self.assertIn("MERGE (a)-[:REFERENCES]->(ref);", script)


if __name__ == "__main__":
    unittest.main()
