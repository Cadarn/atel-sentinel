"""Live ATel RSS feed poller and scraper."""

import re
from typing import List
from loguru import logger
import feedparser
import httpx
from bs4 import BeautifulSoup
from atel_sentinel.config import settings
from atel_sentinel.models.atel import ATelDocument


async def fetch_full_telegram_text(url: str) -> str:
    """Fetches the full HTML text of an individual ATel and extracts the clean body."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, "html.parser")
                body = soup.find("div", {"id": "telegram"}) or soup.find("body")
                return body.get_text(separator="\n").strip() if body else ""
    except Exception as e:
        logger.warning(f"Failed to scrape full text from {url}: {e}")
    return ""


async def poll_recent_telegrams(limit: int = 5) -> List[ATelDocument]:
    """Polls the latest Astronomer's Telegram RSS feed."""
    logger.info(f"Polling live ATel RSS feed: {settings.ATEL_RSS_URL}")
    feed = feedparser.parse(settings.ATEL_RSS_URL)
    
    if not feed.entries:
        logger.warning("No entries retrieved from ATel RSS feed")
        return []

    documents: List[ATelDocument] = []
    for entry in feed.entries[:limit]:
        title = entry.get("title", "")
        match = re.search(r"ATel\s*#?(\d+)", title)
        telegram_num = int(match.group(1)) if match else 0
        link = entry.get("link", "")
        summary = entry.get("summary", "")
        published = entry.get("published", "")
        
        # Scrape full text if link available
        full_text = await fetch_full_telegram_text(link) if link else summary
        if not full_text:
            full_text = summary

        doc = ATelDocument(
            telegram_number=telegram_num,
            title=title,
            published_at=published,
            authors=[],
            subjects=[],
            raw_text=full_text,
            url=link
        )
        documents.append(doc)

    logger.info(f"Retrieved {len(documents)} telegrams from live RSS")
    return documents
