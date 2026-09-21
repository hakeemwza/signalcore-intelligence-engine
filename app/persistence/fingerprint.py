"""Deterministic signal fingerprinting (Task 21).

The fingerprint identifies a logical source observation -- the same
underlying article/announcement, however it is re-ingested -- so it stays
stable across repeated ingestion runs of the same source, without any LLM
involvement.

Definition: SHA-256 of a normalized, pipe-separated concatenation of:
    normalized source URL | source platform | normalized title | published timestamp

Normalization is intentionally simple and fully deterministic:
- URL: lowercased, surrounding whitespace stripped, trailing '/' removed.
- Title: lowercased, surrounding whitespace stripped, internal whitespace
  runs collapsed to a single space.
- Platform: used as-is (already a controlled enum value in signal.schema.json).
- Published timestamp: the signal's timestamps.created_at if present,
  otherwise an empty string -- a signal with no known publication time is
  fingerprinted on URL/platform/title alone, which is intentional (most
  source types in this repo either always carry a publish date, like the
  EIA adapter, or never will, like a live social post).

This is NOT a content-similarity or near-duplicate hash -- it is an exact
identity check for "have we already stored this specific source item",
matching Task 21's explicit "before insert, check whether fingerprint
already exists" requirement.
"""

import hashlib
import re
from typing import Any, Dict


def normalize_url(url: str) -> str:
    return url.strip().lower().rstrip("/")


def _normalize_title(title: str) -> str:
    return re.sub(r"\s+", " ", title.strip().lower())


def compute_fingerprint(signal: Dict[str, Any]) -> str:
    """Compute the deterministic fingerprint for a candidate/canonical
    Signal dict (as produced by app.ingestion.signal_builder.create_candidate_signal
    or any signal.schema.json-conformant instance)."""
    url = signal["source"]["url"]
    platform = signal["source"]["platform"]
    title = signal["content"]["title"]
    published_timestamp = signal.get("timestamps", {}).get("created_at", "")

    canonical = "|".join([
        normalize_url(url),
        platform,
        _normalize_title(title),
        published_timestamp,
    ])
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
