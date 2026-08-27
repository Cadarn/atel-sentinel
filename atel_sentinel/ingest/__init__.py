"""Ingestion modules for ATel-Sentinel."""

from atel_sentinel.ingest.sample_loader import load_sample_atels
from atel_sentinel.ingest.rss_poller import poll_recent_telegrams

__all__ = ["load_sample_atels", "poll_recent_telegrams"]
