"""Utilities for working with NTEE codes."""
from __future__ import annotations

TARGET_NTEE_PRIORITY = {
    "A50",
    "A51",
    "A52",
    "A54",
    "A56",
    "A57",
    "A80",
    "A84",
}


def is_target_ntee(code: str | None) -> bool:
    """Return True if the provided NTEE code is within our target segment."""
    if not code:
        return False
    code = code.strip().upper()
    return code.startswith("A")


def priority(code: str | None) -> int:
    """Score priority based on the specificity of the NTEE code."""
    if not code:
        return 0
    code = code.strip().upper()
    if code in TARGET_NTEE_PRIORITY:
        return 2
    if code.startswith("A"):
        return 1
    return 0


__all__ = ["TARGET_NTEE_PRIORITY", "is_target_ntee", "priority"]
