"""Tests for app.persistence.scoring (Task 21)."""

import os
import tempfile
from datetime import datetime, timedelta, timezone

import pytest

from app.persistence.fingerprint import compute_fingerprint
from app.persistence.scoring import SOURCE_QUALITY_TABLE, score_signal
from app.persistence.signal_store import SignalStore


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


def test_scoring_is_deterministic_for_identical_input():
    """Scoring determinism."""
    signal = _make_signal()
    reference_time = datetime(2026, 8, 10, tzinfo=timezone.utc)

    score_1 = score_signal(signal, reference_time=reference_time)
    score_2 = score_signal(signal, reference_time=reference_time)

    assert score_1.as_dict() == score_2.as_dict()


def test_scoring_is_deterministic_across_repeated_calls_with_store(temp_db_path):
    store = SignalStore(temp_db_path)
    signal = _make_signal()
    reference_time = datetime(2026, 8, 10, tzinfo=timezone.utc)

    score_1 = score_signal(signal, store=store, reference_time=reference_time)
    score_2 = score_signal(signal, store=store, reference_time=reference_time)

    assert score_1.as_dict() == score_2.as_dict()
    store.close()


@pytest.mark.parametrize("field", ["source_quality", "recency", "novelty", "corroboration", "total"])
def test_scoring_components_are_within_zero_to_one_bounds(field):
    """Scoring component bounds."""
    signal = _make_signal()
    score = score_signal(signal, reference_time=datetime(2026, 8, 10, tzinfo=timezone.utc))
    value = getattr(score, field)
    assert 0.0 <= value <= 1.0


def test_source_quality_reflects_the_lookup_table():
    signal = _make_signal(platform="government_release")
    score = score_signal(signal)
    assert score.source_quality == SOURCE_QUALITY_TABLE["government_release"]

    signal_low = _make_signal(platform="job_posting")
    score_low = score_signal(signal_low)
    assert score_low.source_quality == SOURCE_QUALITY_TABLE["job_posting"]
    assert score_low.source_quality < score.source_quality


def test_recency_decays_with_age():
    fresh_signal = _make_signal(created_at="2026-08-09T00:00:00Z")
    old_signal = _make_signal(created_at="2026-01-01T00:00:00Z")
    reference_time = datetime(2026, 8, 10, tzinfo=timezone.utc)

    fresh_score = score_signal(fresh_signal, reference_time=reference_time)
    old_score = score_signal(old_signal, reference_time=reference_time)

    assert fresh_score.recency > old_score.recency
    assert old_score.recency == 0.0  # fully decayed past the 30-day window


def test_recency_defaults_to_neutral_when_no_publish_timestamp():
    signal = _make_signal()
    del signal["timestamps"]["created_at"]
    score = score_signal(signal)
    assert score.recency == 0.5


def test_novelty_without_store_defaults_to_full_novelty():
    signal = _make_signal()
    score = score_signal(signal, store=None)
    assert score.novelty == 1.0


def test_novelty_drops_for_a_previously_seen_url(temp_db_path):
    store = SignalStore(temp_db_path)
    first_signal = _make_signal(signal_id="sig_1", title="Original Title")
    store.insert_signal(first_signal, compute_fingerprint(first_signal))

    updated_signal = _make_signal(signal_id="sig_2", title="Updated Title Same URL")
    score = score_signal(updated_signal, store=store)

    assert score.novelty == 0.5  # same URL, different fingerprint
    store.close()


def test_corroboration_increases_with_similar_titles_from_other_sources(temp_db_path):
    store = SignalStore(temp_db_path)
    signal_a = _make_signal(
        signal_id="sig_a", url="https://outlet-a.com/story",
        title="Battery storage capacity grows across United States grid",
    )
    signal_b = _make_signal(
        signal_id="sig_b", url="https://outlet-b.com/story",
        title="Battery storage capacity grows across United States market",
    )
    store.insert_signal(signal_a, compute_fingerprint(signal_a))

    score = score_signal(signal_b, store=store)
    assert score.corroboration > 0.0
    store.close()


def test_corroboration_is_zero_with_no_similar_signals(temp_db_path):
    store = SignalStore(temp_db_path)
    unrelated_signal = _make_signal(
        signal_id="sig_unrelated", url="https://example.com/unrelated",
        title="Completely unrelated topic about pipelines",
    )
    store.insert_signal(unrelated_signal, compute_fingerprint(unrelated_signal))

    new_signal = _make_signal(url="https://example.com/new-story")
    score = score_signal(new_signal, store=store)
    assert score.corroboration == 0.0
    store.close()
