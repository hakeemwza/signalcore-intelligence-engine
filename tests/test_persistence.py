"""Tests for app.persistence (Task 21): fingerprinting, SignalStore, dedup."""

import copy
import os
import tempfile

import pytest

from app.persistence.dedup import insert_if_new
from app.persistence.fingerprint import compute_fingerprint
from app.persistence.signal_store import DuplicateFingerprintError, SignalStore


def _make_signal(signal_id="sig_1", url="https://example.com/a", title="Title A",
                  platform="government_release", created_at="2026-08-07T00:00:00Z"):
    return {
        "signal_id": signal_id,
        "source": {"platform": platform, "url": url, "author": "Example Publisher"},
        "content": {"title": title, "body": "Some article body text."},
        "metadata": {},
        "timestamps": {"created_at": created_at, "ingested_at": "2026-09-05T00:00:00Z"},
        "status": {"validated": True, "processed": False, "archived": False},
    }


@pytest.fixture
def temp_db_path():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.remove(path)


# --- fingerprinting ---------------------------------------------------

def test_fingerprint_is_stable_for_the_same_logical_observation():
    """Fingerprint stability."""
    signal_a = _make_signal()
    signal_b = _make_signal()  # identical logical content, freshly constructed
    assert compute_fingerprint(signal_a) == compute_fingerprint(signal_b)


def test_fingerprint_stable_despite_whitespace_and_case_variation():
    signal_a = _make_signal(url="https://Example.com/a", title="Title A")
    signal_b = _make_signal(url="https://example.com/a/", title="  title   a  ")
    assert compute_fingerprint(signal_a) == compute_fingerprint(signal_b)


def test_different_observations_produce_different_fingerprints():
    """Two different observations producing different fingerprints."""
    signal_a = _make_signal(title="Title A")
    signal_b = _make_signal(title="A Completely Different Title")
    signal_c = _make_signal(url="https://example.com/different-article")
    signal_d = _make_signal(created_at="2026-09-01T00:00:00Z")

    fingerprints = {
        compute_fingerprint(signal_a),
        compute_fingerprint(signal_b),
        compute_fingerprint(signal_c),
        compute_fingerprint(signal_d),
    }
    assert len(fingerprints) == 4


def test_fingerprint_is_sha256_hex():
    fp = compute_fingerprint(_make_signal())
    assert len(fp) == 64
    int(fp, 16)  # raises ValueError if not valid hex


# --- SignalStore --------------------------------------------------------

def test_insert_and_lookup_by_signal_id(temp_db_path):
    """Insert; lookup by ID."""
    store = SignalStore(temp_db_path)
    signal = _make_signal()
    fingerprint = compute_fingerprint(signal)

    store.insert_signal(signal, fingerprint)
    record = store.get_by_signal_id("sig_1")

    assert record is not None
    assert record["signal_id"] == "sig_1"
    assert record["fingerprint"] == fingerprint
    assert record["signal"] == signal
    assert record["stored_at"] is not None
    assert record["updated_at"] is not None
    store.close()


def test_lookup_by_fingerprint(temp_db_path):
    store = SignalStore(temp_db_path)
    signal = _make_signal()
    fingerprint = compute_fingerprint(signal)
    store.insert_signal(signal, fingerprint)

    record = store.get_by_fingerprint(fingerprint)
    assert record is not None
    assert record["signal_id"] == "sig_1"
    store.close()


def test_insert_raises_on_duplicate_fingerprint(temp_db_path):
    store = SignalStore(temp_db_path)
    signal = _make_signal()
    fingerprint = compute_fingerprint(signal)
    store.insert_signal(signal, fingerprint)

    with pytest.raises(DuplicateFingerprintError):
        store.insert_signal(_make_signal(signal_id="sig_2"), fingerprint)
    store.close()


def test_list_recent_signals(temp_db_path):
    """Recent-signal listing."""
    store = SignalStore(temp_db_path)
    for i in range(5):
        signal = _make_signal(signal_id=f"sig_{i}", url=f"https://example.com/{i}")
        store.insert_signal(signal, compute_fingerprint(signal))

    recent = store.list_recent(limit=3)
    assert len(recent) == 3
    assert store.count() == 5
    store.close()


def test_persistence_survives_reopening_the_connection(temp_db_path):
    """Persistence survives reopening the SQLite connection."""
    store1 = SignalStore(temp_db_path)
    signal = _make_signal()
    fingerprint = compute_fingerprint(signal)
    store1.insert_signal(signal, fingerprint)
    store1.close()

    store2 = SignalStore(temp_db_path)
    record = store2.get_by_signal_id("sig_1")
    assert record is not None
    assert record["signal"] == signal
    assert store2.count() == 1
    store2.close()


# --- dedup ----------------------------------------------------------------

def test_duplicate_detection_returns_existing_signal_without_mutation(temp_db_path):
    """Duplicate detection."""
    store = SignalStore(temp_db_path)
    original = _make_signal()
    first = insert_if_new(store, original)
    assert first.is_duplicate is False

    mutated_copy = copy.deepcopy(original)
    mutated_copy["signal_id"] = "sig_should_be_ignored"
    mutated_copy["content"]["body"] = "This body text must never overwrite the original."

    second = insert_if_new(store, mutated_copy)
    assert second.is_duplicate is True
    assert second.record["signal_id"] == "sig_1"  # the ORIGINAL record, not the mutated copy
    assert second.record["signal"]["content"]["body"] == original["content"]["body"]
    assert store.count() == 1
    store.close()
