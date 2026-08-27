"""Main CLI entrypoint for ATel-Sentinel with Emerging Topic Discovery and Alert Engine."""

import asyncio
from loguru import logger
from atel_sentinel.ingest.sample_loader import load_sample_atels
from atel_sentinel.agents.extractor import extract_atel_notice
from atel_sentinel.agents.trend_agent import trend_engine
from atel_sentinel.storage.duckdb_store import duckdb_store
from atel_sentinel.storage.graph_store import graph_builder


async def main():
    logger.info("🌌 Starting ATel-Sentinel Autonomous Ingestion & Emerging Science Pipeline...")
    
    sample_telegrams = load_sample_atels()
    logger.info(f"Loaded {len(sample_telegrams)} benchmark telegrams for ingestion")

    # Step 1: Ingest & Extract
    for doc in sample_telegrams:
        logger.info(f"Processing ATel #{doc.telegram_number}: {doc.title}")
        extraction = await extract_atel_notice(doc)
        
        # Save to DuckDB & Knowledge Graph
        duckdb_store.save_extraction(extraction)
        graph_builder.add_extraction(extraction)
        
        timing_list = [f"{t.signal_type}: {t.period_seconds}s" if t.period_seconds else f"{t.signal_type}: DM={t.dispersion_measure_dm}" for obs in extraction.observations for t in obs.timing_signals]
        flux_list = [f"{m.filter_or_band_name}: {m.apparent_magnitude} mag" if m.apparent_magnitude else f"{m.filter_or_band_name}: {m.flux_mcrab} mCrab" for obs in extraction.observations for m in obs.measurements]

        logger.info(f"-> Sources: {[s.primary_name for s in extraction.sources]}")
        logger.info(f"-> Timing: {timing_list}")
        logger.info(f"-> Standardized Fluxes: {flux_list}")
        logger.info(f"-> Coordinates: {[(c.ra_deg, c.dec_deg) for c in extraction.coordinates]}")
        print("-" * 70)

    # Step 2: Emerging Topic Discovery Engine
    logger.info("🔬 Running Emerging Topic Discovery (ETD) Engine across Ingested Archive...")
    candidates = await trend_engine.discover_emerging_topics(sample_telegrams)
    
    logger.info(f"Discovered {len(candidates)} Emerging Astrophysics Concepts:")
    for c in candidates:
        logger.success(
            f"💡 NOVEL CONCEPT IDENTIFIED: '{c.candidate_name}' ({c.acronym or 'N/A'})\n"
            f"   - Novelty Divergence Score: {c.novelty_score:.3f}\n"
            f"   - Key Distinctive Signatures: {c.key_terms}\n"
            f"   - Nearest Parent UAT Categories: {c.nearest_uat_parents}\n"
            f"   - Description: {c.description}"
        )
        
        # Add emerging concept to graph
        concept_node = f"EmergingTopic:{c.candidate_name}"
        graph_builder.graph.add_node(
            concept_node,
            node_type="EmergingTopic",
            label=c.candidate_name,
            acronym=c.acronym,
            novelty_score=c.novelty_score,
            is_emerging=True
        )

    # Step 3: Complex Alert Rule Trigger
    logger.info("⚡ Executing User Complex Alert Rule Query:")
    logger.info("   Criteria: Has Spin Period AND (V <= 15.0 mag OR Flux >= 100 mCrab)")
    
    alert_results = duckdb_store.query_pulsar_and_flux_alerts(
        require_spin_period=True,
        max_optical_v_mag=15.0,
        min_mcrab_flux=100.0
    )

    for alert in alert_results:
        logger.success(
            f"🎯 TRIGGER MATCH: {alert['source_name']} in ATel #{alert['telegram_number']}\n"
            f"   - Spin Period: {alert['period_seconds']} s ({alert['period_ms']} ms)\n"
            f"   - Detected In: {alert['filter_or_band']} = {alert['apparent_magnitude'] or alert['flux_mcrab']} "
            f"{'mag' if alert['apparent_magnitude'] else 'mCrab'}\n"
            f"   - Title: {alert['title']}"
        )

    logger.success(f"Pipeline complete! Knowledge Graph has {graph_builder.graph.number_of_nodes()} nodes and {graph_builder.graph.number_of_edges()} edges.")


if __name__ == "__main__":
    asyncio.run(main())
