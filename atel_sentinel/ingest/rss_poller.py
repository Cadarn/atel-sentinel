"""Asynchronous live RSS feed poller for The Astronomer's Telegram (ATel)."""

import re
import asyncio
from typing import List, Optional, Any
from loguru import logger
import httpx
import feedparser
from bs4 import BeautifulSoup
from atel_sentinel.config import settings
from atel_sentinel.models.atel import ATelDocument


class ATelRSSPoller:
    def __init__(self, rss_url: Optional[str] = None):
        self.rss_url = rss_url or settings.ATEL_RSS_URL
        self.base_url = settings.ATEL_BASE_URL
        self._seen_telegrams = set()

    async def fetch_latest_feed(self) -> List[ATelDocument]:
        """Fetches the latest ATel RSS feed and retrieves full telegram contents."""
        logger.info(f"Polling ATel RSS feed from: {self.rss_url}")
        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                response = await client.get(self.rss_url)
                response.raise_for_status()
                feed = feedparser.parse(response.text)
                
                documents = []
                for entry in feed.entries:
                    doc = await self._parse_feed_entry(entry, client)
                    if doc and doc.telegram_number not in self._seen_telegrams:
                        self._seen_telegrams.add(doc.telegram_number)
                        documents.append(doc)

                logger.info(f"Discovered {len(documents)} new ATels from RSS feed")
                return documents
            except Exception as e:
                logger.error(f"Failed to fetch or parse ATel RSS feed: {e}")
                return []

    async def _parse_feed_entry(self, entry: Any, client: httpx.AsyncClient) -> Optional[ATelDocument]:
        """Parses an individual RSS entry and scrapes the full body text."""
        title = entry.get("title", "")
        link = entry.get("link", "")
        published = entry.get("published", "")
        
        match = re.search(r'ATel\s*#?\s*(\d+)', title, re.IGNORECASE) or re.search(r'read=(\d+)', link)
        if not match:
            return None
        
        telegram_number = int(match.group(1))
        
        raw_text = entry.get("summary", "")
        try:
            full_page = await client.get(link)
            if full_page.status_code == 200:
                soup = BeautifulSoup(full_page.text, "html.parser")
                body_elem = soup.find("div", {"id": "telegram"}) or soup.find("body")
                if body_elem:
                    raw_text = body_elem.get_text(separator="\n").strip()
        except Exception as e:
            logger.debug(f"Could not scrape full page for ATel #{telegram_number}: {e}")

        return ATelDocument(
            telegram_number=telegram_number,
            title=title,
            published_at=published,
            authors=[],
            subjects=[],
            raw_text=raw_text,
            url=link
        )
