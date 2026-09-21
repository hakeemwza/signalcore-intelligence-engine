"""Deterministic ingestion-to-persistence path (Task 21).

    EIA source -> signal builder -> validation -> fingerprint
    -> deduplication -> persistence

This is intentionally separate from app.pipeline.orchestrator.run_pipeline
(the existing LLM pipeline) -- it does not call, modify, or depend on any
LLM stage, per Task 21's explicit scope. It exists so Signalcore can
accumulate validated, deduplicated signals independently of LLM inference
availability.
"""

from dataclasses import dataclass
from typing import Any, Dict, Optional

from app.ingestion.eia_today_in_energy_adapter import get_normalized_source_item_from_fixture
from app.ingestion.signal_builder import create_candidate_signal
from app.persistence.dedup import InsertResult, insert_if_new
from app.persistence.signal_store import SignalStore
from validator.schema_registry import get_validator_for


class SignalValidationFailed(Exception):
    """Raised when a candidate signal fails validation against
    signal.schema.json via the existing central validator. The pipeline
    never persists an invalid signal."""

    def __init__(self, errors):
        self.errors = errors
        super().__init__(
            "Candidate signal failed validation: " + "; ".join(e.message for e in errors)
        )


@dataclass
class IngestResult:
    signal: Dict[str, Any]
    fingerprint: str
    is_duplicate: bool
    stored_record: Dict[str, Any]


def validate_signal(signal: Dict[str, Any]) -> None:
    """Validate a candidate signal via the existing, real central
    validator (no second/ad-hoc validator). Raises SignalValidationFailed
    on any schema violation."""
    validator = get_validator_for("signal.schema.json")
    errors = list(validator.iter_errors(signal))
    if errors:
        raise SignalValidationFailed(errors)


def ingest_eia_and_store(
    store: SignalStore,
    *,
    signal_id: str,
    retrieved_at: str,
    sector: str = "energy_storage",
    geography: Optional[Dict[str, str]] = None,
) -> IngestResult:
    """Run the full deterministic path for the EIA source: fetch (from the
    fixture path, per app.ingestion's existing documented network
    limitation) -> build candidate signal -> validate -> fingerprint ->
    dedup-or-insert. Returns an IngestResult describing what happened."""
    normalized = get_normalized_source_item_from_fixture(retrieved_at=retrieved_at)

    signal = create_candidate_signal(
        normalized,
        signal_id=signal_id,
        sector=sector,
        geography=geography or {"region": "united_states", "country": "US"},
        tags=["battery_storage", "capacity", "solar"],
    )

    validate_signal(signal)
    signal["status"]["validated"] = True

    result: InsertResult = insert_if_new(store, signal)

    return IngestResult(
        signal=signal,
        fingerprint=result.fingerprint,
        is_duplicate=result.is_duplicate,
        stored_record=result.record,
    )
