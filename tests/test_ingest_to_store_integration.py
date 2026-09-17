"""Integration test for app.ingestion.ingest_to_store (Task 21):

    EIA source -> signal builder -> validation -> fingerprint
    -> deduplication -> persistence

Uses the actual EIA adapter's deterministic fixture path (per its
documented, disclosed network limitation -- see
app/ingestion/eia_today_in_energy_adapter.py) and the real central
validator. Does NOT touch app.pipeline.orchestrator or any LLM stage.
"""

import os
import tempfile

import pytest

from app.ingestion.ingest_to_store import ingest_eia_and_store
from app.persistence.signal_store import SignalStore


@pytest.fixture
def temp_db_path():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.remove(path)


def test_first_ingestion_creates_one_signal(temp_db_path):
    store = SignalStore(temp_db_path)
    result = ingest_eia_and_store(
        store, signal_id="sig_eia_00000001", retrieved_at="2026-09-05T00:00:00Z"
    )

    assert result.is_duplicate is False
    assert result.signal["status"]["validated"] is True
    assert store.count() == 1
    store.close()


def test_second_ingestion_of_same_source_is_detected_as_duplicate(temp_db_path):
    store = SignalStore(temp_db_path)

    first = ingest_eia_and_store(
        store, signal_id="sig_eia_00000001", retrieved_at="2026-09-05T00:00:00Z"
    )
    second = ingest_eia_and_store(
        store, signal_id="sig_eia_00000002", retrieved_at="2026-09-05T01:00:00Z"
    )

    assert first.is_duplicate is False
    assert second.is_duplicate is True
    assert second.fingerprint == first.fingerprint
    assert second.stored_record["signal_id"] == "sig_eia_00000001"  # original, not the new attempt
    assert store.count() == 1
    store.close()


def test_stored_signal_retrievable_after_reopening_database(temp_db_path):
    store1 = SignalStore(temp_db_path)
    ingest_eia_and_store(store1, signal_id="sig_eia_00000001", retrieved_at="2026-09-05T00:00:00Z")
    store1.close()

    store2 = SignalStore(temp_db_path)
    record = store2.get_by_signal_id("sig_eia_00000001")
    assert record is not None
    assert "Bellefield Solar and Energy Storage Farm" in record["signal"]["content"]["body"]
    store2.close()
