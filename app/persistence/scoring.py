"""Deterministic, explainable first-pass signal scoring (Task 21).

THIS IS NOT THE FINAL INTELLIGENCE SCORE. The architecture (Section 12,
"Signal Scoring") defines the eventual formula as:

    Signal Priority = Impact x Novelty x Evidence Quality x Confidence x Strategic Relevance

and explicitly states initial weights must not be hard-coded without
empirical validation. Impact, Evidence Quality, Confidence, and Strategic
Relevance all require Classification/Entity/Event/Impact Analysis (LLM
stages) that this deterministic module has no access to and does not
attempt to approximate.

What THIS module computes instead is four narrower, fully deterministic,
LLM-free components that are meaningful even before any LLM stage runs,
intended purely as an early, explainable signal-quality indicator for the
accumulation phase:

- source_quality: a fixed, hand-authored lookup table keyed by
  source.platform (signal.schema.json's controlled enum). Reflects a
  simple, static judgment of source reliability (e.g. a government
  release is scored higher than a community/social post), not a learned
  or validated weighting.
- recency: linear decay from the signal's published timestamp
  (timestamps.created_at), reaching 0 at 30 days old. If no publish
  timestamp is available, recency defaults to 0.5 ("unknown, neutral")
  rather than guessing.
- novelty: whether this exact source URL has been seen before in the
  store, independent of fingerprint (a different fingerprint from the
  same URL means the same outlet republished/updated the same URL --
  partially novel; no prior record from that URL at all is fully novel).
- corroboration: how many OTHER stored signals, from a DIFFERENT source
  URL, have a title with meaningful word overlap (Jaccard similarity of
  lowercased title words >= 0.4) with this signal's title. This is a
  simple lexical heuristic, not semantic understanding, and is expected
  to under-count real corroboration until multiple source adapters exist.

The four components and a total (a simple, explicitly arbitrary weighted
average -- see WEIGHTS below) are returned separately. Nothing here should
be interpreted as "how important this signal is" -- it is closer to "how
reliable, current, and lexically distinctive/corroborated this signal
looks, using only deterministic signals available before any LLM stage."
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.persistence.signal_store import SignalStore

SOURCE_QUALITY_TABLE = {
    "government_release": 0.9,
    "regulatory_publication": 0.9,
    "financial_disclosure": 0.85,
    "research_report": 0.75,
    "company_announcement": 0.7,
    "project_announcement": 0.7,
    "industry_publication": 0.6,
    "market_data": 0.6,
    "procurement_notice": 0.6,
    "community_social": 0.3,
    "job_posting": 0.3,
    "other": 0.4,
}

RECENCY_FULL_DECAY_DAYS = 30.0
CORROBORATION_JACCARD_THRESHOLD = 0.4
CORROBORATION_SATURATION_COUNT = 3.0

# Explicitly arbitrary, illustrative defaults -- NOT empirically validated.
# Matches the architecture's own caution (Section 12) against hard-coding
# unvalidated weights; these exist only to produce one readable total for
# this early accumulation phase, not as a claim about true relative importance.
WEIGHTS = {
    "source_quality": 0.35,
    "recency": 0.25,
    "novelty": 0.20,
    "corroboration": 0.20,
}


@dataclass
class SignalScore:
    source_quality: float
    recency: float
    novelty: float
    corroboration: float
    total: float

    def as_dict(self) -> Dict[str, float]:
        return {
            "source_quality": self.source_quality,
            "recency": self.recency,
            "novelty": self.novelty,
            "corroboration": self.corroboration,
            "total": self.total,
        }


def _score_source_quality(signal: Dict[str, Any]) -> float:
    platform = signal["source"]["platform"]
    return SOURCE_QUALITY_TABLE.get(platform, SOURCE_QUALITY_TABLE["other"])


def _score_recency(signal: Dict[str, Any], reference_time: datetime) -> float:
    published_str = signal.get("timestamps", {}).get("created_at")
    if not published_str:
        return 0.5
    try:
        published = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
    except ValueError:
        return 0.5
    age_days = (reference_time - published).total_seconds() / 86400.0
    return max(0.0, min(1.0, 1.0 - (age_days / RECENCY_FULL_DECAY_DAYS)))


def title_words(title: str) -> set:
    return {w for w in title.lower().split() if w}


def jaccard_similarity(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    intersection = len(a & b)
    union = len(a | b)
    return intersection / union if union else 0.0


def _score_novelty(signal: Dict[str, Any], store: Optional[SignalStore]) -> float:
    if store is None:
        return 1.0  # no history available to compare against
    url = signal["source"]["url"]
    from app.persistence.fingerprint import compute_fingerprint, normalize_url

    normalized_url = normalize_url(url)
    matches = [
        r for r in store.list_recent(limit=10_000)
        if r["source_url"].strip().lower().rstrip("/") == normalized_url
    ]
    if not matches:
        return 1.0
    this_fingerprint = compute_fingerprint(signal)
    if any(m["fingerprint"] == this_fingerprint for m in matches):
        return 0.0  # exact prior record for this fingerprint
    return 0.5  # same URL, different fingerprint (e.g. republished/updated)


def _score_corroboration(signal: Dict[str, Any], store: Optional[SignalStore]) -> float:
    if store is None:
        return 0.0
    this_url = signal["source"]["url"].strip().lower().rstrip("/")
    this_words = title_words(signal["content"]["title"])

    count = 0
    for record in store.list_recent(limit=10_000):
        other_url = record["source_url"].strip().lower().rstrip("/")
        if other_url == this_url:
            continue
        other_words = title_words(record["title"])
        if jaccard_similarity(this_words, other_words) >= CORROBORATION_JACCARD_THRESHOLD:
            count += 1

    return max(0.0, min(1.0, count / CORROBORATION_SATURATION_COUNT))


def score_signal(
    signal: Dict[str, Any],
    *,
    store: Optional[SignalStore] = None,
    reference_time: Optional[datetime] = None,
) -> SignalScore:
    """Compute the four deterministic components plus a total for one
    signal. `store`, if given, is used (read-only) to compute novelty and
    corroboration against already-persisted signals; without it, novelty
    defaults to 1.0 and corroboration to 0.0 (no history to compare)."""
    reference_time = reference_time or datetime.now(timezone.utc)

    source_quality = _score_source_quality(signal)
    recency = _score_recency(signal, reference_time)
    novelty = _score_novelty(signal, store)
    corroboration = _score_corroboration(signal, store)

    total = (
        WEIGHTS["source_quality"] * source_quality
        + WEIGHTS["recency"] * recency
        + WEIGHTS["novelty"] * novelty
        + WEIGHTS["corroboration"] * corroboration
    )

    return SignalScore(
        source_quality=source_quality,
        recency=recency,
        novelty=novelty,
        corroboration=corroboration,
        total=total,
    )
