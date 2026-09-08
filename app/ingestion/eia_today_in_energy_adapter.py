"""Source adapter for EIA's "Today in Energy" publication.

This is a narrow, source-specific adapter (per Task 18's explicit "do not
build a generic crawler" instruction) for exactly one source class: a
government energy-statistics publication with a simple, stable page
structure. It is not a general-purpose HTML scraper and is not intended to
handle arbitrary source types -- a different adapter would be written for a
different source class, matching the same three-function interface.

KNOWN, DISCLOSED LIMITATION (see Task 18 report): fetch_source() performs a
real HTTP GET using `requests` and has not been exercised end-to-end in this
environment, because this sandbox's network access is blocked for all
external hosts (confirmed in the Task 14/15/17 audits: every tested domain,
including this one, returns HTTP 403 "host_not_allowed" from the egress
proxy). normalize_source_item()'s raw-HTML extraction path is implemented
but has NOT been validated against a live raw HTML response for this reason
-- it has only been exercised against fixtures/real_source_eia_battery_storage.json,
whose text content is genuine (retrieved via a separate web-fetch tool call
during authoring, not via this module), but is pre-extracted text, not raw
HTML. Treat the raw-HTML code path as implemented-but-unverified until a
networked environment is available to confirm it end-to-end.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict

import requests

SOURCE_URL = "https://www.eia.gov/todayinenergy/detail.php?id=67925"
SOURCE_PUBLISHER = "U.S. Energy Information Administration (EIA)"

FIXTURES_DIR = Path(__file__).resolve().parent.parent.parent / "fixtures"


def fetch_source(url: str = SOURCE_URL, timeout_seconds: int = 15) -> str:
    """Perform a real HTTP GET against the source URL and return the raw
    response text. This is genuine networking code, not a mock -- it has
    not been exercised end-to-end in this sandbox (see module docstring)."""
    response = requests.get(
        url,
        timeout=timeout_seconds,
        headers={"User-Agent": "Signalcore/0.1 (+https://example.com/signalcore)"},
    )
    response.raise_for_status()
    return response.text


def _extract_from_raw_html(raw_html: str) -> Dict[str, Any]:
    """Narrow, source-specific extraction from raw HTML. Implemented but
    NOT validated against a live response -- see module docstring."""
    title_match = re.search(r"<title[^>]*>(.*?)</title>", raw_html, re.IGNORECASE | re.DOTALL)
    title = title_match.group(1).strip() if title_match else None
    if title and " - U.S. Energy Information" in title:
        title = title.split(" - U.S. Energy Information")[0].strip()

    date_match = re.search(r"\b([A-Z][a-z]+ \d{1,2}, \d{4})\b", raw_html)
    publication_date = date_match.group(1) if date_match else None

    text_only = re.sub(r"<[^>]+>", " ", raw_html)
    text_only = re.sub(r"\s+", " ", text_only).strip()

    return {
        "source_title": title,
        "publication_date": publication_date,
        "raw_html_text": text_only,
    }


def _load_from_fixture(fixture_path: Path) -> Dict[str, Any]:
    """Load the deterministic fixture representing a real, previously
    fetched source item (used in place of a live fetch in this sandbox)."""
    with open(fixture_path, "r", encoding="utf-8") as f:
        return json.load(f)


def normalize_source_item(
    raw: Any,
    *,
    source_url: str,
    retrieved_at: str,
    fixture_mode: bool = False,
) -> Dict[str, Any]:
    """Produce the deterministic normalized intermediate representation.

    If fixture_mode is True, `raw` is expected to already be a dict shaped
    like fixtures/real_source_eia_battery_storage.json (source_title,
    publication_date, raw_html_text, etc.) -- the path actually exercised
    by this task's tests. If False, `raw` is expected to be the raw HTML
    string returned by fetch_source() -- the path implemented but not
    verified end-to-end (see module docstring).

    Returns a dict with, at minimum: source_url, source_title,
    publication_timestamp, source_publisher, source_type, text,
    retrieval_timestamp.
    """
    extracted = raw if fixture_mode else _extract_from_raw_html(raw)

    publication_date_raw = extracted.get("publication_date")
    publication_timestamp = _normalize_date_to_iso(publication_date_raw) if publication_date_raw else None

    return {
        "source_url": source_url,
        "source_title": extracted.get("source_title"),
        "publication_timestamp": publication_timestamp,
        "source_publisher": extracted.get("source_publisher", SOURCE_PUBLISHER),
        "source_type": "government_release",
        "text": extracted.get("raw_html_text"),
        "retrieval_timestamp": retrieved_at,
        "tags": extracted.get("tags", []),
    }


def _normalize_date_to_iso(date_str: str) -> str:
    """Convert a date like 'August 7, 2026' to an ISO 8601 date-time.

    Only a publication DATE is available from the source (no time-of-day),
    so midnight UTC is used -- documented here rather than silently
    fabricating a time component."""
    import datetime

    parsed = datetime.datetime.strptime(date_str, "%B %d, %Y")
    return parsed.strftime("%Y-%m-%dT00:00:00Z")


def get_normalized_source_item_from_fixture(retrieved_at: str) -> Dict[str, Any]:
    """Convenience entry point used by tests and the orchestrator: loads
    the real, deterministic fixture and normalizes it, without requiring
    network access."""
    fixture = _load_from_fixture(FIXTURES_DIR / "real_source_eia_battery_storage.json")
    return normalize_source_item(
        fixture,
        source_url=fixture["source_url"],
        retrieved_at=retrieved_at,
        fixture_mode=True,
    )
