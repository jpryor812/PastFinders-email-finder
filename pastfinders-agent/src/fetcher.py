"""HTTP fetching utilities with throttling and robots compliance."""
from __future__ import annotations

import logging
import time
from collections import defaultdict
from typing import Dict, Iterable
from urllib.parse import urljoin, urlparse

try:  # pragma: no cover - optional dependency
    import requests  # type: ignore
except Exception:  # pragma: no cover - requests missing
    requests = None  # type: ignore

from .config import load_config
from .robots import is_fetch_allowed

logger = logging.getLogger(__name__)

_CONFIG = load_config()
if requests:
    _SESSION = requests.Session()
    _SESSION.headers.update({"User-Agent": _CONFIG.user_agent})
else:
    _SESSION = None

_last_request: Dict[str, float] = defaultdict(lambda: 0.0)


def _throttle(domain: str) -> None:
    min_interval = 60.0 / max(_CONFIG.requests_per_domain_per_min, 1)
    elapsed = time.time() - _last_request[domain]
    if elapsed < min_interval:
        sleep = min_interval - elapsed
        logger.debug("Throttling %.2fs for domain %s", sleep, domain)
        time.sleep(sleep)
    _last_request[domain] = time.time()


def fetch_urls(base_url: str, paths: Iterable[str]) -> Dict[str, str]:
    results: Dict[str, str] = {}
    parsed = urlparse(base_url)
    scheme = parsed.scheme or "https"
    netloc = parsed.netloc or parsed.path
    root_url = f"{scheme}://{netloc}"
    domain = netloc

    for idx, path in enumerate(paths):
        if idx >= _CONFIG.max_pages_per_site:
            break
        if not is_fetch_allowed(root_url, path, _CONFIG.user_agent):
            logger.info("Robots disallow %s%s", root_url, path)
            continue
        _throttle(domain)
        full_url = urljoin(root_url, path)
        if _SESSION is not None:
            try:
                resp = _SESSION.get(full_url, timeout=_CONFIG.timeout_s)
            except requests.RequestException as exc:  # type: ignore[union-attr]
                logger.warning("Failed to fetch %s: %s", full_url, exc)
                results[path] = ""
                continue
            if resp.status_code in {429, 500, 502, 503, 504}:
                logger.warning("Server returned %s for %s", resp.status_code, full_url)
                results[path] = ""
                continue
            if not resp.ok:
                logger.info("Skipping %s due to status %s", full_url, resp.status_code)
                results[path] = ""
                continue
            results[path] = resp.text
            continue

        # Fallback using urllib when requests is unavailable
        import urllib.error
        import urllib.request

        req = urllib.request.Request(full_url, headers={"User-Agent": _CONFIG.user_agent})
        try:
            with urllib.request.urlopen(req, timeout=_CONFIG.timeout_s) as resp:  # type: ignore[arg-type]
                charset = resp.headers.get_content_charset() or "utf-8"
                results[path] = resp.read().decode(charset, errors="ignore")
        except urllib.error.HTTPError as exc:  # pragma: no cover - network dependent
            logger.info("Skipping %s due to status %s", full_url, exc.code)
            results[path] = ""
        except urllib.error.URLError as exc:  # pragma: no cover - network dependent
            logger.warning("Failed to fetch %s: %s", full_url, exc)
            results[path] = ""
    return results


__all__ = ["fetch_urls"]
