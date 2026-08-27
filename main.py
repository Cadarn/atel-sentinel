"""Main CLI entrypoint for ATel-Sentinel."""

import asyncio
from loguru import logger
from atel_sentinel.ingest.sample_loader import load_sample_atels
from atel_sentinel.agents.extractor import extract_atel_notice
from atel_sentinel.storage.duckdb_store import duckdb_store
from atel_sentinel.storage.graph_store import graph_builder


async def main():
    logger.info("🌌 Starting ATel-Sentinel Autonomous Pipeline...")
    
    # Load sample ATel dataset
    sample_telegrams = load_sample_atels()
    logger.info(f"Loaded {len(sample_telegrams)} benchmark telegrams for ingestion")

    for doc in sample_telegrams:
        logger.info(f"Processing ATel #{doc.telegram_number}: {doc.title}")
        extraction = await extract_atel_notice(doc)
        
        # Save to DuckDB & Knowledge Graph
        duckdb_store.save_extraction(extraction)
        graph_builder.add_extraction(extraction)
        
        logger.info(f"-> Sources: {[s.primary_name for s in extraction.sources]}")
        logger.info(f"-> Coordinates: {[(c.ra_deg, c.dec_deg, f'HP:{c.healpix_idx_nside64}') for c in extraction.coordinates]}")
        logger.info(f"-> UAT Topics: {[t.name for t in extraction.topics.uat_concepts]}")
        logger.info(f"-> Citations: {extraction.citations.referenced_atels}")
        print("-" * 70)

    # Test spatial cone search
    logger.info("🔭 Testing Spatial Cone Search at M101 / SN 2023ixf (RA=210.91°, Dec=+54.31°)...")
    results = duckdb_store.query_cone_search(center_ra_deg=210.91, center_dec_deg=54.31, radius_arcmin=60.0)
    for res in results:
        logger.success(f"Matched Transient: {res['primary_name']} in ATel #{res['telegram_number']} (Separation: {res['separation_arcmin']} arcmin)")

    logger.success(f"Pipeline complete! Knowledge Graph has {graph_builder.graph.number_of_nodes()} nodes and {graph_builder.graph.number_of_edges()} edges.")


if __name__ == "__main__":
    asyncio.run(main())
