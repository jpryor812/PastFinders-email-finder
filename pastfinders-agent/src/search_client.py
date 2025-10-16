"""Pluggable search client abstraction."""
from __future__ import annotations

import logging
from typing import List

try:  # pragma: no cover - optional dependency
    import requests  # type: ignore
except Exception:  # pragma: no cover - requests missing
    requests = None  # type: ignore

from .config import load_config

logger = logging.getLogger(__name__)

_CONFIG = load_config()


def _serpapi_search(query: str) -> List[str]:
    if not _CONFIG.search_api_key:
        return []
    if not requests:
        logger.warning("requests not installed; unable to call SerpAPI")
        return []
    params = {
        "engine": "google",
        "q": query,
        "api_key": _CONFIG.search_api_key,
        "num": 5,
    }
    try:
        resp = requests.get(
            "https://serpapi.com/search", params=params, timeout=_CONFIG.timeout_s
        )
    except requests.RequestException as exc:  # type: ignore[union-attr]
        logger.warning("SerpAPI request failed: %s", exc)
        return []
    if not resp.ok:
        logger.warning("SerpAPI non-200: %s %s", resp.status_code, resp.text[:200])
        return []
    results = resp.json().get("organic_results", [])
    urls = [item.get("link") for item in results if item.get("link")]
    return urls


def search_websites(query: str) -> List[str]:
    """Search for candidate website URLs for a query."""
    if _CONFIG.search_api_key:
        urls = _serpapi_search(query)
        logger.info("Search results for '%s': %s", query, urls)
        return urls
    logger.info(
        "Search API key not configured; returning no results for '%s'", query
    )
    return []


__all__ = ["search_websites"]
