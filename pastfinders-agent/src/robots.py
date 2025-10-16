"""robots.txt utilities."""
from __future__ import annotations

import logging
from functools import lru_cache
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

from .config import load_config

logger = logging.getLogger(__name__)

_CONFIG = load_config()


@lru_cache(maxsize=256)
def _get_robot_parser(base_url: str) -> RobotFileParser:
    parsed = urlparse(base_url)
    scheme = parsed.scheme or "https"
    netloc = parsed.netloc or parsed.path
    robots_url = f"{scheme}://{netloc}/robots.txt"
    parser = RobotFileParser()
    try:
        parser.set_url(robots_url)
        parser.read()
        logger.debug("Loaded robots.txt from %s", robots_url)
    except Exception as exc:  # pragma: no cover - network issues
        logger.warning("Failed to read robots.txt %s: %s", robots_url, exc)
        parser = RobotFileParser()
        parser.parse(["User-agent: *", "Allow: /"])
    return parser


def is_fetch_allowed(base_url: str, path: str, user_agent: str | None = None) -> bool:
    parser = _get_robot_parser(base_url)
    ua = user_agent or _CONFIG.user_agent
    full_url = urljoin(base_url, path)
    allowed = parser.can_fetch(ua, full_url)
    logger.debug("Robots allowed=%s for %s", allowed, full_url)
    return allowed


__all__ = ["is_fetch_allowed"]
