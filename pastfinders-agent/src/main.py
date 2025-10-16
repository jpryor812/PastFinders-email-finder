"""CLI entry point for the PastFinders lead generation agent."""
from __future__ import annotations

import argparse
import logging
import sys
from statistics import mean
from typing import Dict, List, Mapping, Optional
from urllib.parse import urlparse

try:  # pragma: no cover - optional dependency
    from tqdm import tqdm  # type: ignore
except Exception:  # pragma: no cover - tqdm missing
    def tqdm(iterable, **kwargs):  # type: ignore
        """Fallback iterator when tqdm is not installed."""

        return iterable

from .config import load_config
from .email_drafter import draft_email
from .extractor import extract_site_profile
from .fetcher import fetch_urls
from .ingest_bmf import filter_by_ntee, load_bmf
from .propublica_client import (
    configure as configure_propublica,
    extract_website_from_record,
    fetch_org_by_ein,
    search_org_by_name_city,
)
from .review_queue import append_to_queue, ensure_queue
from .scorer import score_lead
from .search_client import search_websites

logger = logging.getLogger(__name__)


FETCH_PATHS = ["/", "/about", "/visit", "/support", "/donate", "/give"]


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def _normalize_website(url: str | None) -> Optional[str]:
    if not url:
        return None
    url = url.strip()
    if not url:
        return None
    parsed = urlparse(url, "http")
    scheme = parsed.scheme or "https"
    netloc = parsed.netloc or parsed.path
    if not netloc:
        return None
    return f"{scheme}://{netloc}"


def _choose_best_search_result(results: List[str], org_name: str) -> Optional[str]:
    if not results:
        return None
    # Simple heuristic: pick first result that contains part of the org name
    lowered_name_parts = [part for part in org_name.lower().split() if len(part) > 2]
    for url in results:
        url_lower = url.lower()
        if any(part in url_lower for part in lowered_name_parts):
            return url
    return results[0]


def _process_org(row: Mapping[str, str], queue_path: str) -> Optional[int]:
    ein = row["EIN"]
    org_name = row["NAME"]
    city = row["CITY"]
    state = row["STATE"]
    ntee = row["NTEECD"]

    website = None

    record = fetch_org_by_ein(ein)
    website = _normalize_website(extract_website_from_record(record))

    if not website:
        search_record = search_org_by_name_city(org_name, city)
        website = _normalize_website(extract_website_from_record(search_record))
        if not website and search_record and search_record.get("ein"):
            website = _normalize_website(
                extract_website_from_record(fetch_org_by_ein(search_record["ein"]))
            )

    if not website:
        query = f"{org_name} {city} museum"
        candidates = search_websites(query)
        website = _normalize_website(_choose_best_search_result(candidates, org_name))

    if not website:
        logger.info("Skipping %s (%s) - no website", org_name, ein)
        return None

    html_by_path = fetch_urls(website, FETCH_PATHS)
    profile = extract_site_profile(html_by_path, website)
    score = score_lead(ntee, profile, state)

    emails = profile.get("emails_ranked", []) if isinstance(profile, dict) else []
    role_email = emails[0] if emails else ""
    email_content = draft_email(org_name, profile, website)

    row_dict: Dict[str, object] = {
        "ein": ein,
        "name": org_name,
        "city": city,
        "state": state,
        "ntee": ntee,
        "website": website,
        "fit_score": score,
        "role_email": role_email,
        "all_emails": ";".join(emails),
        "contact_form_url": profile.get("contact_form_url"),
        "signals_walking": profile.get("signals", {}).get("walking_tour"),
        "signals_self_guided": profile.get("signals", {}).get("self_guided"),
        "signals_audio": profile.get("signals", {}).get("audio_tour"),
        "signals_donation": profile.get("signals", {}).get("donation"),
        "signals_pdf_guides": profile.get("signals", {}).get("has_pdf_guides"),
        "email_subject": email_content["subject"],
        "email_body": email_content["body"],
        "source_notes": "Website + ProPublica",
    }

    append_to_queue(row_dict, queue_path)
    return score


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="PastFinders lead generation agent")
    parser.add_argument("--bmf", required=True, help="Path to IRS EO BMF CSV")
    parser.add_argument("--limit", type=int, default=50, help="Max organizations to process")
    parser.add_argument(
        "--states",
        type=str,
        default="",
        help="Comma separated list of state abbreviations to include",
    )
    parser.add_argument(
        "--max-sites",
        type=int,
        default=50,
        help="Upper bound of organizations to evaluate (after filtering)",
    )
    parser.add_argument("--queue", default="review_queue.csv", help="Review queue output path")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")

    args = parser.parse_args(argv)

    config = load_config()
    configure_propublica(config)
    _setup_logging(args.verbose)

    states = [state.strip() for state in args.states.split(",") if state.strip()]

    ensure_queue(args.queue)

    df = load_bmf(args.bmf)
    filtered = filter_by_ntee(df, states)
    if args.max_sites:
        filtered = filtered.head(args.max_sites)

    processed = 0
    website_found = 0
    scores: List[int] = []

    iterator = filtered.head(args.limit).iterrows()
    for _, row in tqdm(iterator, total=min(len(filtered), args.limit), desc="Organizations"):
        score = _process_org(row, args.queue)
        processed += 1
        if score is not None:
            website_found += 1
            scores.append(score)

    avg_score = mean(scores) if scores else 0

    print("Processed organizations:", processed)
    print("With website:", website_found)
    print("Average fit score:", f"{avg_score:.2f}")
    print("Review queue:", args.queue)

    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
