"""Deduplication (Task 21).

Composes app.persistence.fingerprint and app.persistence.signal_store:
before inserting a signal, compute its fingerprint and check whether a
record with that fingerprint already exists. If it does, the existing
stored record is returned unchanged -- the incoming signal is never used
to mutate it. Otherwise the new signal is inserted.
"""

from dataclasses import dataclass
from typing import Any, Dict

from app.persistence.fingerprint import compute_fingerprint
from app.persistence.signal_store import SignalStore


@dataclass
class InsertResult:
    record: Dict[str, Any]
    is_duplicate: bool
    fingerprint: str


def insert_if_new(store: SignalStore, signal: Dict[str, Any]) -> InsertResult:
    """Insert `signal` into `store` unless its fingerprint already exists.

    Returns an InsertResult with is_duplicate=True and the EXISTING stored
    record when a duplicate is found -- the incoming signal is discarded,
    never used to overwrite or merge into the existing record."""
    fingerprint = compute_fingerprint(signal)

    existing = store.get_by_fingerprint(fingerprint)
    if existing is not None:
        return InsertResult(record=existing, is_duplicate=True, fingerprint=fingerprint)

    inserted = store.insert_signal(signal, fingerprint)
    return InsertResult(record=inserted, is_duplicate=False, fingerprint=fingerprint)
