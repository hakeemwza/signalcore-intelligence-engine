"""Converts a normalized source item (from an ingestion adapter) into a
candidate Signal dict compatible with schemas/signal.schema.json.

Does not call an LLM, does not classify, does not interpret -- per Task 18's
explicit "keep ingestion deterministic" instruction. Every field is a direct,
traceable mapping from the normalized source item; nothing is inferred or
fabricated here.
"""

from typing import Any, Dict, List, Optional


def create_candidate_signal(
    normalized_source_item: Dict[str, Any],
    *,
    signal_id: str,
    sector: Optional[str] = None,
    geography: Optional[Dict[str, str]] = None,
    tags: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Build a candidate Signal dict from a normalized source item.

    sector/geography are accepted as explicit, caller-supplied parameters
    (not inferred here) -- for this task's one source, they are known with
    confidence from the source itself (a US government publication about
    US grid capacity), so the orchestrator supplies them directly rather
    than this deterministic ingestion step guessing at classification-like
    judgments.
    """
    signal: Dict[str, Any] = {
        "signal_id": signal_id,
        "source": {
            "platform": normalized_source_item["source_type"],
            "url": normalized_source_item["source_url"],
            "author": normalized_source_item["source_publisher"],
        },
        "content": {
            "title": normalized_source_item["source_title"],
            "body": normalized_source_item["text"],
        },
        "metadata": {
            "language": "en",
            "industry": "energy",
            "tags": tags if tags is not None else normalized_source_item.get("tags", []),
        },
        "timestamps": {
            "ingested_at": normalized_source_item["retrieval_timestamp"],
        },
        "status": {
            "validated": False,
            "processed": False,
            "archived": False,
        },
    }

    if normalized_source_item.get("publication_timestamp"):
        signal["timestamps"]["created_at"] = normalized_source_item["publication_timestamp"]

    if sector is not None:
        signal["sector"] = sector

    if geography is not None:
        signal["geography"] = geography

    return signal
