"""Content extraction helpers."""
from __future__ import annotations

import json
import logging
import re
from collections import Counter
from types import SimpleNamespace
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import urljoin

try:  # pragma: no cover - optional dependency
    from bs4 import BeautifulSoup  # type: ignore
except Exception:  # pragma: no cover - bs4 missing
    BeautifulSoup = None  # type: ignore

try:  # pragma: no cover - optional dependency
    from email_validator import EmailNotValidError, validate_email  # type: ignore
except Exception:  # pragma: no cover - email-validator missing
    class EmailNotValidError(Exception):
        pass

    def validate_email(email: str, allow_smtputf8: bool = False):  # type: ignore
        if EMAIL_REGEX.fullmatch(email):
            return SimpleNamespace(email=email.lower())
        raise EmailNotValidError(email)

from .config import load_config

logger = logging.getLogger(__name__)

_CONFIG = load_config()

EMAIL_REGEX = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
ROLE_PRIORITY = [
    "education@",
    "development@",
    "donation@",
    "donations@",
    "info@",
    "contact@",
    "support@",
]


def _extract_jsonld_name(html_docs: Iterable[str]) -> Optional[str]:
    if not BeautifulSoup:
        return None
    for html in html_docs:
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
            try:
                data = json.loads(tag.string or "{}")
            except json.JSONDecodeError:
                continue
            if isinstance(data, list):
                items = data
            else:
                items = [data]
            for item in items:
                if isinstance(item, dict) and item.get("@type") in {"Organization", "Museum"}:
                    name = item.get("name")
                    if name:
                        return str(name)
    return None


def _normalize_email(email: str) -> Optional[str]:
    try:
        validated = validate_email(email, allow_smtputf8=False)
    except EmailNotValidError:
        return None
    return validated.email.lower()


def _rank_emails(emails: Iterable[str]) -> List[str]:
    normalized = []
    for email in emails:
        norm = _normalize_email(email)
        if norm:
            normalized.append(norm)
    if not normalized:
        return []
    counts = Counter(normalized)
    ranked = sorted(
        counts.items(),
        key=lambda item: (
            _role_weight(item[0]),
            -item[1],
            item[0],
        ),
    )
    return [email for email, _ in ranked]


def _role_weight(email: str) -> int:
    for idx, prefix in enumerate(ROLE_PRIORITY):
        if prefix in email:
            return idx
    return len(ROLE_PRIORITY)


def _extract_contact_form_url(soup: Any, base_url: str) -> Optional[str]:
    for link in soup.find_all("a", href=True):
        href = link["href"].lower()
        text = (link.get_text() or "").lower()
        if "contact" in href or "contact" in text:
            if "form" in href or "form" in text:
                return urljoin(base_url, link["href"])
    return None


def _extract_signals(text: str, keyword_hints: List[str]) -> Dict[str, bool]:
    text_lower = text.lower()
    signals = {
        "walking_tour": False,
        "self_guided": False,
        "audio_tour": False,
        "donation": False,
        "has_pdf_guides": False,
    }

    for hint in keyword_hints:
        hint_lower = hint.lower()
        if hint_lower in text_lower:
            if "walking" in hint_lower and "tour" in hint_lower:
                signals["walking_tour"] = True
            if "self" in hint_lower and "guided" in hint_lower:
                signals["self_guided"] = True
            if "audio" in hint_lower and "tour" in hint_lower:
                signals["audio_tour"] = True
            if any(term in hint_lower for term in ("donation", "donate", "support")):
                signals["donation"] = True

    if "donation" in text_lower or "support" in text_lower or "give" in text_lower:
        signals["donation"] = True
    if "self-guided" in text_lower or "self guided" in text_lower:
        signals["self_guided"] = True
    if "audio tour" in text_lower:
        signals["audio_tour"] = True
    if "walking" in text_lower and "tour" in text_lower:
        signals["walking_tour"] = True

    return signals


def _detect_pdf_guides(soup: Any) -> bool:
    for link in soup.find_all("a", href=True):
        href = link["href"].lower()
        text = (link.get_text() or "").lower()
        if href.endswith(".pdf") and any(keyword in text for keyword in ["tour", "guide", "map"]):
            return True
    return False


def extract_site_profile(html_by_path: Dict[str, str], base_url: str | None = None) -> Dict[str, object]:
    all_html = [html for html in html_by_path.values() if html]
    name_detected = _extract_jsonld_name(all_html)

    combined_text_parts: List[str] = []
    soups: List[Any] = []
    if BeautifulSoup:
        for html in all_html:
            soup = BeautifulSoup(html, "html.parser")
            soups.append(soup)
            combined_text_parts.append(soup.get_text(" "))
    else:
        combined_text_parts = [html for html in all_html]

    combined_text = " ".join(combined_text_parts)
    signals = _extract_signals(combined_text, _CONFIG.keyword_hints)
    emails_found = set()
    contact_form_url = None

    if BeautifulSoup:
        for soup in soups:
            text = soup.get_text(" ")
            for match in EMAIL_REGEX.findall(text):
                emails_found.add(match)
            if not contact_form_url and base_url:
                contact_form_url = _extract_contact_form_url(soup, base_url)
            if not signals["has_pdf_guides"]:
                signals["has_pdf_guides"] = _detect_pdf_guides(soup)
    else:
        for html in all_html:
            for match in EMAIL_REGEX.findall(html):
                emails_found.add(match)

    ranked_emails = _rank_emails(emails_found)

    profile = {
        "name_detected": name_detected,
        "signals": signals,
        "emails_ranked": ranked_emails,
        "contact_form_url": contact_form_url,
    }
    return profile


__all__ = ["extract_site_profile"]
