"""Lead scoring heuristics."""
from __future__ import annotations

from typing import Dict

from .config import load_config
from .ntee_codes import TARGET_NTEE_PRIORITY

_CONFIG = load_config()


def score_lead(ntee_code: str, site_profile: Dict[str, object], state: str) -> int:
    score = 0
    code = (ntee_code or "").upper()
    if code in TARGET_NTEE_PRIORITY:
        score += 3
    elif code.startswith("A"):
        score += 1

    signals = site_profile.get("signals", {}) if isinstance(site_profile, dict) else {}
    if signals.get("donation"):
        score += 2
    if any(
        signals.get(key)
        for key in ("walking_tour", "self_guided", "audio_tour", "has_pdf_guides")
    ):
        score += 3

    emails = site_profile.get("emails_ranked", []) if isinstance(site_profile, dict) else []
    if emails:
        score += 1

    if _CONFIG.region_filter and state.upper() in _CONFIG.region_filter:
        score += 1

    return max(score, 0)


__all__ = ["score_lead"]
