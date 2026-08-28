"""FastAPI REST and WebSocket endpoints for ATel-Sentinel."""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, BackgroundTasks
from loguru import logger
import duckdb

from atel_sentinel.config import settings
from atel_sentinel.models.atel import ATelExtractionResult
from atel_sentinel.models.topic import EmergingTopicCandidate
from atel_sentinel.ingest.sample_loader import load_sample_atels
from atel_sentinel.ingest.rss_poller import poll_recent_telegrams, ingest_live_feed
from atel_sentinel.agents.extractor import extract_atel_notice
from atel_sentinel.agents.trend_agent import trend_engine
from atel_sentinel.storage.duckdb_store import duckdb_store
from atel_sentinel.storage.graph_store import graph_builder
from atel_sentinel.storage.lancedb_store import lancedb_store
from atel_sentinel.storage.memgraph_store import memgraph_store
from atel_sentinel.api.websocket_manager import ws_manager

router = APIRouter()


@router.get("/health")
async def health_check():
    """Service health check."""
    return {"status": "ok", "service": "ATel-Sentinel Backend API", "version": "0.1.0"}


@router.get("/api/v1/telegrams")
async def list_telegrams(limit: int = 50, offset: int = 0) -> Dict[str, Any]:
    """Lists indexed astronomical telegrams with summary metadata."""
    with duckdb.connect(str(settings.DUCKDB_PATH), read_only=True) as conn:
        rows = conn.execute("""
            SELECT telegram_number, title, published_at, model_used, extracted_at
            FROM atels
            ORDER BY telegram_number DESC
            LIMIT ? OFFSET ?
        """, [limit, offset]).fetchall()

        total = conn.execute("SELECT COUNT(*) FROM atels").fetchone()[0]

    telegrams = [
        {
            "telegram_number": r[0],
            "title": r[1],
            "published_at": r[2],
            "model_used": r[3],
            "extracted_at": str(r[4])
        }
        for r in rows
    ]
    return {"total": total, "count": len(telegrams), "telegrams": telegrams}


@router.post("/api/v1/telegrams/ingest")
async def trigger_ingestion(
    background_tasks: BackgroundTasks,
    use_live_rss: bool = Query(False, description="Poll live RSS stream if true"),
    limit: int = Query(5, description="Number of telegrams to process")
):
    """Triggers asynchronous telegram ingestion and broadcasts updates via WebSocket."""
    async def _process():
        logger.info(f"Background ingestion initiated (live_rss={use_live_rss}, limit={limit})")
        if use_live_rss:
            docs = await poll_recent_telegrams(limit=limit)
        else:
            docs = load_sample_atels()[:limit]

        for doc in docs:
            extraction = await extract_atel_notice(doc)
            duckdb_store.save_extraction(extraction)
            graph_builder.add_extraction(extraction)
            
            # Broadcast to connected clients
            await ws_manager.broadcast_json({
                "type": "NEW_EXTRACTION",
                "telegram_number": extraction.telegram_number,
                "title": extraction.title,
                "sources": [s.primary_name for s in extraction.sources],
                "coordinates": [(c.ra_deg, c.dec_deg) for c in extraction.coordinates],
                "timing": [t.model_dump() for obs in extraction.observations for t in obs.timing_signals],
                "fluxes": [m.model_dump() for obs in extraction.observations for m in obs.measurements]
            })

    background_tasks.add_task(_process)
    return {"status": "accepted", "message": f"Ingestion task started for {limit} telegrams"}


@router.get("/api/v1/alerts/query")
async def query_alerts(
    require_spin_period: bool = Query(True, description="Require detected spin period"),
    max_optical_v_mag: Optional[float] = Query(15.0, description="Max optical magnitude threshold"),
    min_mcrab_flux: Optional[float] = Query(100.0, description="Min mCrab flux threshold")
) -> List[Dict[str, Any]]:
    """Evaluates multi-parameter alert rule across the DuckDB store."""
    return duckdb_store.query_pulsar_and_flux_alerts(
        require_spin_period=require_spin_period,
        max_optical_v_mag=max_optical_v_mag,
        min_mcrab_flux=min_mcrab_flux
    )


@router.get("/api/v1/spatial/cone")
async def spatial_cone_search(
    ra_deg: float = Query(..., description="Right Ascension in decimal degrees"),
    dec_deg: float = Query(..., description="Declination in decimal degrees"),
    radius_arcmin: float = Query(30.0, description="Search radius in arcminutes")
) -> List[Dict[str, Any]]:
    """Performs celestial cone search around target coordinates."""
    return duckdb_store.query_cone_search(
        center_ra_deg=ra_deg,
        center_dec_deg=dec_deg,
        radius_arcmin=radius_arcmin
    )


@router.post("/api/v1/discover/emerging-topics")
async def discover_emerging_topics(
    novelty_threshold: float = Query(0.35, description="Taxonomic novelty threshold")
) -> List[Dict[str, Any]]:
    """Executes the Emerging Topic Discovery engine over ingested documents."""
    telegrams = load_sample_atels()
    trend_engine.novelty_threshold = novelty_threshold
    candidates = await trend_engine.discover_emerging_topics(telegrams)
    return [c.model_dump() for c in candidates]


@router.get("/api/v1/graph/stats")
async def get_graph_stats() -> Dict[str, Any]:
    """Returns Knowledge Graph summary metrics and node distributions."""
    g = graph_builder.graph
    node_types = {}
    for _, data in g.nodes(data=True):
        t = data.get("node_type", "Unknown")
        node_types[t] = node_types.get(t, 0) + 1

    return {
        "total_nodes": g.number_of_nodes(),
        "total_edges": g.number_of_edges(),
        "node_breakdown": node_types
    }


@router.get("/api/v1/search/semantic")
async def semantic_search(
    q: str = Query(..., description="Natural language semantic search query"),
    limit: int = Query(5, description="Number of results to return")
) -> List[Dict[str, Any]]:
    """Performs dense vector semantic search over all indexed ATels via LanceDB."""
    return lancedb_store.semantic_search(query=q, limit=limit)


@router.post("/api/v1/graph/cypher")
async def execute_cypher(
    payload: Dict[str, Any]
) -> Dict[str, Any]:
    """Executes a Cypher query against Memgraph."""
    query = payload.get("query", "")
    params = payload.get("parameters", {})
    if not query:
        return {"error": "Query cannot be empty", "records": []}
    
    records = memgraph_store.execute_cypher(query, params)
    return {"query": query, "count": len(records), "records": records}


@router.get("/api/v1/graph/export/cypher")
async def export_cypher_script() -> Dict[str, Any]:
    """Generates a complete standalone Cypher script for Memgraph Lab."""
    import json
    with duckdb.connect(str(settings.DUCKDB_PATH), read_only=True) as conn:
        rows = conn.execute("SELECT raw_json FROM atels WHERE raw_json IS NOT NULL").fetchall()
    
    extractions = []
    for (r_json,) in rows:
        try:
            extractions.append(ATelExtractionResult.model_validate(json.loads(r_json)))
        except Exception:
            pass
            
    script = memgraph_store.export_cypher_script(extractions)
    return {"cypher_script": script, "atels_exported": len(extractions)}


@router.websocket("/ws/telegrams/stream")
async def websocket_stream(websocket: WebSocket):
    """Live WebSocket stream for real-time transient announcements."""
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep-alive receive
            _ = await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
