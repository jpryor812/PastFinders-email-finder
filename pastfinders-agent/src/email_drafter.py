"""Draft tailored outreach emails."""
from __future__ import annotations

import textwrap
from typing import Dict

from .config import load_config

_CONFIG = load_config()


_SIGNAL_HOOKS = {
    "walking_tour": "I noticed your walking tour resources and how visitors can explore on their own schedule.",
    "self_guided": "Your self-guided materials caught my attention as a great way to empower independent visitors.",
    "audio_tour": "I loved seeing audio tour options that make the stories come alive for guests.",
    "has_pdf_guides": "I found your downloadable guides—such a thoughtful way to prep guests before they arrive.",
    "donation": "The emphasis on supporting your mission really stood out to me.",
}


def _select_hook(signals: Dict[str, bool]) -> str:
    for key, sentence in _SIGNAL_HOOKS.items():
        if signals.get(key):
            return sentence
    return "I was impressed by how you keep visitors engaged before and after they arrive."


def _clean_subject(name: str) -> str:
    words = name.split()
    capitalized = " ".join(word.capitalize() for word in words)
    return f"Idea for {capitalized}"


def draft_email(org_name: str, site_profile: Dict[str, object], website_url: str | None) -> Dict[str, str]:
    name = site_profile.get("name_detected") or org_name
    signals = site_profile.get("signals", {}) if isinstance(site_profile, dict) else {}
    hook_sentence = _select_hook(signals if isinstance(signals, dict) else {})

    subject = _clean_subject(name)

    body = textwrap.dedent(
        f"""
        Hi there,

        {hook_sentence}
        PastFinders helps museums and heritage sites convert static materials into an app-based companion that guides visitors, captures stories, and ends with a friendly donation prompt. We take your existing content and quickly spin up mobile tours that work offline and track engagement.

        I'd love to share a quick example and hear how you're approaching digital interpretation. Are you open to a 15-minute call next week?

        In the meantime, I bookmarked {{website}} so our team can review it before we chat.

        If you'd rather not hear from me again, reply "unsubscribe" and I'll remove you.
        """
    ).strip()

    # Ensure body within 130 words and at least 90
    words = body.split()
    if len(words) > 130:
        body_words = words[:130]
        body = " ".join(body_words)
    elif len(words) < 90:
        body += "\n\nP.S. Happy to send a sample tour if helpful."

    return {"subject": subject, "body": body}


__all__ = ["draft_email"]
