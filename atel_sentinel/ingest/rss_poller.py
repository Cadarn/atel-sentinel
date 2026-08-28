"""Live ATel RSS feed poller, HTML scraper, and real-time ingestion pipeline."""

import re
import asyncio
from typing import List, Set, Optional
from loguru import logger
import feedparser
import httpx
from bs4 import BeautifulSoup
import duckdb
from atel_sentinel.config import settings
from atel_sentinel.models.atel import ATelDocument
from atel_sentinel.agents.extractor import extract_atel_notice
from atel_sentinel.storage.duckdb_store import duckdb_store
from atel_sentinel.storage.graph_store import graph_builder
from atel_sentinel.storage.lancedb_store import lancedb_store
from atel_sentinel.storage.memgraph_store import memgraph_store


def get_indexed_telegram_numbers() -> Set[int]:
    """Retrieves the set of telegram numbers already stored in DuckDB to prevent duplicate extractions."""
    try:
        with duckdb.connect(str(settings.DUCKDB_PATH), read_only=True) as conn:
            rows = conn.execute("SELECT telegram_number FROM atels").fetchall()
            return {r[0] for r in rows if r[0]}
    except Exception as e:
        logger.debug(f"DuckDB check note: {e}")
        return set()


async def fetch_full_telegram_text(url: str) -> str:
    """Fetches the full HTML text of an individual ATel and extracts the clean body without nav junk."""
    try:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            response = await client.get(url)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, "html.parser")
                body = soup.find("div", {"id": "telegram"}) or soup.find("body")
                if body:
                    # Remove navigation header links
                    for nav in body.find_all(["div", "p"], class_=["nav", "header"]):
                        nav.decompose()
                    text = body.get_text(separator="\n").strip()
                    # Clean repeated blank lines
                    return re.sub(r'\n{3,}', '\n\n', text)
    except Exception as e:
        logger.warning(f"Failed to scrape full text from {url}: {e}")
    return ""


async def poll_recent_telegrams(limit: int = 10, skip_existing: bool = True) -> List[ATelDocument]:
    """
    Polls the latest Astronomer's Telegram RSS feed.
    If skip_existing is True, filters out telegram numbers already present in DuckDB.
    """
    logger.info(f"Polling live ATel RSS feed: {settings.ATEL_RSS_URL}")
    feed = feedparser.parse(settings.ATEL_RSS_URL)
    
    if not feed.entries:
        logger.warning("No entries retrieved from ATel RSS feed")
        return []

    existing_nums = get_indexed_telegram_numbers() if skip_existing else set()
    documents: List[ATelDocument] = []

    for entry in feed.entries:
        if len(documents) >= limit:
            break

        title = entry.get("title", "").strip()
        match = re.search(r"ATel\s*#?(\d+)", title)
        telegram_num = int(match.group(1)) if match else 0

        if skip_existing and telegram_num in existing_nums:
            logger.debug(f"Skipping already indexed ATel #{telegram_num}")
            continue

        link = entry.get("link", f"{settings.ATEL_BASE_URL}/?read={telegram_num}")
        summary = entry.get("summary", "")
        published = entry.get("published", "")
        
        # Scrape full clean text
        full_text = await fetch_full_telegram_text(link) if link else summary
        if not full_text:
            full_text = summary

        # Extract authors from summary or title if present
        authors = []
        author_match = re.search(r"Author[s]?:\s*(.*?)(?:\n|$)", full_text, re.IGNORECASE)
        if author_match:
            authors = [a.strip() for a in author_match.group(1).split(",") if a.strip()]

        doc = ATelDocument(
            telegram_number=telegram_num,
            title=title,
            published_at=published,
            authors=authors,
            subjects=[],
            raw_text=full_text,
            url=link
        )
        documents.append(doc)

    logger.info(f"Retrieved {len(documents)} new telegrams from live RSS feed")
    return documents


async def ingest_live_feed(limit: int = 5, skip_existing: bool = True) -> int:
    """
    Polls the live ATel RSS feed, processes new notices with Pydantic-AI/Astropy,
    and indexes them into DuckDB and the Knowledge Graph.
    Returns the count of newly indexed telegrams.
    """
    docs = await poll_recent_telegrams(limit=limit, skip_existing=skip_existing)
    if not docs:
        logger.info("No new unindexed telegrams to ingest.")
        return 0

    indexed_count = 0
    for doc in docs:
        try:
            logger.info(f"Extracting live ATel #{doc.telegram_number}: '{doc.title}'")
            extraction = await extract_atel_notice(doc)
            duckdb_store.save_extraction(extraction)
            lancedb_store.index_telegram(doc, extraction)
            graph_builder.add_extraction(extraction)
            memgraph_store.sync_extraction(extraction)
            indexed_count += 1
        except Exception as e:
            logger.error(f"Error ingesting ATel #{doc.telegram_number}: {e}")

    logger.info(f"✓ Successfully indexed {indexed_count} live ATel notices.")
    return indexed_count


async def watch_live_feed(poll_interval_seconds: int = 300, batch_limit: int = 5):
    """Continuous background watcher loop polling for new ATel publications."""
    logger.info(f"Starting continuous ATel RSS live watcher (poll interval: {poll_interval_seconds}s)...")
    while True:
        try:
            new_count = await ingest_live_feed(limit=batch_limit, skip_existing=True)
            if new_count > 0:
                logger.success(f"Ingested {new_count} new telegrams in this cycle.")
        except Exception as e:
            logger.error(f"Watcher loop error: {e}")
        
        await asyncio.sleep(poll_interval_seconds)
