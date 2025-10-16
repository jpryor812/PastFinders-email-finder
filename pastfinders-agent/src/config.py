"""Configuration management for PastFinders agent."""
from __future__ import annotations

from dataclasses import dataclass, field
import logging
import os
from pathlib import Path
from typing import List, Optional, Set

try:  # pragma: no cover - optional dependency
    from dotenv import load_dotenv
except Exception:  # pragma: no cover - library missing
    load_dotenv = None  # type: ignore
    _DOTENV_WARNING_EMITTED = False

    def load_dotenv(*args, **kwargs):  # type: ignore
        """Fallback when python-dotenv is unavailable.

        The offline execution environment used for automated checks does not
        provide external dependencies. We degrade gracefully by turning the
        loader into a no-op while emitting a single warning so that users know
        they can install the optional package for .env support.
        """

        global _DOTENV_WARNING_EMITTED
        if not _DOTENV_WARNING_EMITTED:
            logging.getLogger(__name__).warning(
                "python-dotenv not installed; skipping automatic .env loading."
            )
            _DOTENV_WARNING_EMITTED = True


logger = logging.getLogger(__name__)


@dataclass
class Config:
    """Runtime configuration loaded from environment variables."""

    propublica_api_key: Optional[str] = None
    search_api_key: Optional[str] = None
    user_agent: str = "PastFindersBot/0.1 (+https://pastfinders.example.com/contact)"
    requests_per_domain_per_min: int = 30
    max_pages_per_site: int = 5
    timeout_s: float = 10.0
    region_filter: Set[str] = field(default_factory=set)
    keyword_hints: List[str] = field(default_factory=lambda: [
        "walking tour",
        "self-guided",
        "audio tour",
        "donation",
    ])


def _parse_states(raw: str | None) -> Set[str]:
    if not raw:
        return set()
    return {token.strip().upper() for token in raw.split(",") if token.strip()}


def _parse_keywords(raw: str | None, default: list[str]) -> list[str]:
    if not raw:
        return default
    items = [token.strip() for token in raw.split(",") if token.strip()]
    return items or default


def load_config(env_path: str | Path | None = None) -> Config:
    """Load configuration from environment variables.

    Parameters
    ----------
    env_path:
        Optional explicit path to a .env file. When provided, the file is loaded
        before reading environment variables.
    """

    if env_path:
        load_dotenv(dotenv_path=env_path)
    else:
        load_dotenv()

    config = Config(
        propublica_api_key=os.getenv("PROPUBLICA_API_KEY"),
        search_api_key=os.getenv("SEARCH_API_KEY"),
        user_agent=os.getenv(
            "USER_AGENT",
            "PastFindersBot/0.1 (+https://pastfinders.example.com/contact)",
        ),
        requests_per_domain_per_min=int(
            os.getenv("REQUESTS_PER_DOMAIN_PER_MIN", "30")
        ),
        max_pages_per_site=int(os.getenv("MAX_PAGES_PER_SITE", "5")),
        timeout_s=float(os.getenv("TIMEOUT_S", "10")),
        region_filter=_parse_states(os.getenv("REGION_FILTER")),
        keyword_hints=_parse_keywords(
            os.getenv("KEYWORD_HINTS"),
            ["walking tour", "self-guided", "audio tour", "donation"],
        ),
    )

    logger.debug("Configuration loaded: %s", config)
    return config


__all__ = ["Config", "load_config"]
