"""Client for interacting with ProPublica Nonprofit Explorer API."""
from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any, Dict, Optional

try:  # pragma: no cover - optional dependency
    import requests  # type: ignore
except Exception:  # pragma: no cover - requests missing
    requests = None  # type: ignore

REQUEST_EXCEPTION = getattr(requests, "RequestException", Exception)

try:  # pragma: no cover - optional dependency
    from tenacity import (  # type: ignore
        retry,
        retry_if_exception_type,
        stop_after_attempt,
        wait_exponential,
    )
except Exception:  # pragma: no cover - tenacity missing
    def retry(*args, **kwargs):  # type: ignore
        def decorator(func):
            return func

        return decorator

    def retry_if_exception_type(*args, **kwargs):  # type: ignore
        return lambda exc: False

    def stop_after_attempt(*args, **kwargs):  # type: ignore
        return None

    def wait_exponential(*args, **kwargs):  # type: ignore
        return None

from .config import Config, load_config

logger = logging.getLogger(__name__)

_CONFIG: Config | None = None
_SESSION = requests.Session() if requests else None


def configure(config: Config) -> None:
    global _CONFIG
    _CONFIG = config
    if _SESSION is not None:
        _SESSION.headers.update({"User-Agent": config.user_agent})


def _get_config() -> Config:
    global _CONFIG
    if _CONFIG is None:
        configure(load_config())
    return _CONFIG


class ProPublicaAPIError(Exception):
    """Raised when the ProPublica API returns an unexpected status."""


@retry(
    reraise=True,
    retry=retry_if_exception_type((REQUEST_EXCEPTION, ProPublicaAPIError)),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    stop=stop_after_attempt(3),
)
def _request(url: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    config = _get_config()
    headers = {}
    if config.propublica_api_key:
        headers["X-API-Key"] = config.propublica_api_key

    if _SESSION is None:
        logger.warning("requests not installed; skipping ProPublica call to %s", url)
        return None

    try:
        response = _SESSION.get(url, params=params, headers=headers, timeout=config.timeout_s)
    except requests.RequestException as exc:  # type: ignore[union-attr]
        logger.warning("ProPublica request failed: %s", exc)
        raise

    if response.status_code == 404:
        return None
    if response.status_code >= 500 or response.status_code == 429:
        logger.warning(
            "ProPublica API rate limit/server error (%s): %s",
            response.status_code,
            response.text[:200],
        )
        raise ProPublicaAPIError(response.text)
    if not response.ok:
        logger.error("ProPublica API error (%s): %s", response.status_code, response.text[:200])
        return None

    return response.json()


def fetch_org_by_ein(ein: str) -> Optional[Dict[str, Any]]:
    """Fetch organization details by EIN."""
    url = f"https://projects.propublica.org/nonprofits/api/v2/organizations/{ein}.json"
    try:
        payload = _request(url)
    except Exception:
        return None
    if not payload:
        return None
    return payload.get("organization")


def search_org_by_name_city(name: str, city: str | None) -> Optional[Dict[str, Any]]:
    """Search for an organization by name and optional city."""
    query = name
    if city:
        query = f"{name} {city}"
    params = {"q": query}
    try:
        payload = _request("https://projects.propublica.org/nonprofits/api/v2/search.json", params)
    except Exception:
        return None
    if not payload:
        return None
    organizations = payload.get("organizations", [])
    return organizations[0] if organizations else None


@lru_cache(maxsize=512)
def extract_website_from_record(rec: Dict[str, Any] | None) -> Optional[str]:
    if not rec:
        return None
    website = rec.get("website") or rec.get("url")
    if website:
        return website.strip()
    return None


__all__ = [
    "configure",
    "fetch_org_by_ein",
    "search_org_by_name_city",
    "extract_website_from_record",
]
