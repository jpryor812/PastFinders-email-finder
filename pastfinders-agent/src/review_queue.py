"""Utilities for writing review queue entries."""
from __future__ import annotations

import csv
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable

logger = logging.getLogger(__name__)

HEADERS = [
    "ein",
    "name",
    "city",
    "state",
    "ntee",
    "website",
    "fit_score",
    "role_email",
    "all_emails",
    "contact_form_url",
    "signals_walking",
    "signals_self_guided",
    "signals_audio",
    "signals_donation",
    "signals_pdf_guides",
    "email_subject",
    "email_body",
    "source_notes",
    "fetched_at",
]


def append_to_queue(row: Dict[str, object], path: str | Path = "review_queue.csv") -> None:
    path = Path(path)
    exists = path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=HEADERS)
        if not exists:
            writer.writeheader()
        row = {**row}
        row.setdefault("fetched_at", datetime.now(timezone.utc).isoformat())
        for key in HEADERS:
            if key not in row:
                row[key] = ""
        writer.writerow(row)
    logger.info("Appended lead for %s to %s", row.get("ein"), path)


def ensure_queue(path: str | Path = "review_queue.csv") -> Path:
    path = Path(path)
    if not path.exists():
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=HEADERS)
            writer.writeheader()
    return path


__all__ = ["append_to_queue", "ensure_queue", "HEADERS"]
