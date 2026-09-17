"""Deterministic related-signal candidate search (Task 22).

find_related_signals() returns CANDIDATE related observations for later
event/entity resolution. It does NOT identify "the same event" -- it only
narrows a large signal history down to a short list worth a human's or a
future LLM stage's attention, using:

1. deterministic structured filters (time window, sector, geography,
   platform exclusion), and
2. simple lexical title similarity (Jaccard word overlap) as a
   candidate-generation heuristic, not semantic understanding.

See docs/persistence-and-scoring.md for the full explanation of why this
is a candidate-generation mechanism rather than event resolution, and how
it is expected to feed later, still-unbuilt event/entity linkage work.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.persistence.scoring import CORROBORATION_JACCARD_THRESHOLD, jaccard_similarity, title_words
from app.persistence.signal_store import SignalStore


@dataclass
class TemporalSignalContext:
    """A single retrieval result: enough to identify and re-fetch a
    signal, plus (optionally) why it was returned by a search."""

    signal_id: str
    published_at: Optional[str]
    source_url: str
    source_platform: str
    title: str
    fingerprint: str
    match_reason: Optional[str] = None

    @classmethod
    def from_record(cls, record: Dict[str, Any], match_reason: Optional[str] = None) -> "TemporalSignalContext":
        return cls(
            signal_id=record["signal_id"],
            published_at=record["published_at"],
            source_url=record["source_url"],
            source_platform=record["source_platform"],
            title=record["title"],
            fingerprint=record["fingerprint"],
            match_reason=match_reason,
        )


def _parse_timestamp(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def find_related_signals(
    store: SignalStore,
    signal: Dict[str, Any],
    *,
    time_window_days: Optional[float] = None,
    sector: Optional[str] = None,
    geography_country: Optional[str] = None,
    exclude_platforms: Optional[List[str]] = None,
    limit: int = 10,
) -> List[TemporalSignalContext]:
    """Find candidate related signals for `signal`, already assumed to be
    persisted (or at least fingerprint-computable) in `store`.

    This NEVER claims the results describe the same real-world event --
    callers must treat every result as an unconfirmed candidate for
    downstream event/entity resolution (an LLM stage or future dedicated
    linkage logic), not a resolved relationship.

    Parameters are all optional filters, applied in this order:
    1. exclude the current signal itself (by fingerprint, so an
       unpersisted candidate signal still excludes its own future record),
    2. exclude_platforms, if given,
    3. sector, if given (exact match against signal.sector),
    4. geography_country, if given (exact match against signal.geography.country),
    5. time_window_days, if given (published_at within +/- window of this
       signal's own published_at; signals with no comparable timestamp on
       either side are excluded once a window is requested),
    6. lexical title similarity -- only candidates at or above
       CORROBORATION_JACCARD_THRESHOLD (the same threshold used for the
       scoring module's corroboration component, reused here for
       consistency) are returned at all.

    Returns at most `limit` results, ordered by descending title
    similarity (ties broken by most-recent published_at).
    """
    exclude_platforms = set(exclude_platforms or [])

    from app.persistence.fingerprint import compute_fingerprint
    own_fingerprint = compute_fingerprint(signal)

    own_words = title_words(signal["content"]["title"])
    own_published = _parse_timestamp(signal.get("timestamps", {}).get("created_at"))

    candidates = store._all_records()  # deliberate use of the store's full scan; see module docstring

    scored: List[Dict[str, Any]] = []
    for record in candidates:
        if record["fingerprint"] == own_fingerprint:
            continue
        if record["source_platform"] in exclude_platforms:
            continue
        if sector is not None and record["signal"].get("sector") != sector:
            continue
        if geography_country is not None and record["signal"].get("geography", {}).get("country") != geography_country:
            continue

        if time_window_days is not None:
            candidate_published = _parse_timestamp(record["published_at"])
            if own_published is None or candidate_published is None:
                continue
            delta_days = abs((own_published - candidate_published).total_seconds()) / 86400.0
            if delta_days > time_window_days:
                continue

        similarity = jaccard_similarity(own_words, title_words(record["title"]))
        if similarity < CORROBORATION_JACCARD_THRESHOLD:
            continue

        scored.append({"record": record, "similarity": similarity})

    scored.sort(key=lambda item: item["record"]["published_at"] or "", reverse=True)
    scored.sort(key=lambda item: item["similarity"], reverse=True)

    results = []
    for item in scored[:limit]:
        reason = f"lexical title similarity {item['similarity']:.2f} (candidate only, not a confirmed event match)"
        results.append(TemporalSignalContext.from_record(item["record"], match_reason=reason))
    return results
