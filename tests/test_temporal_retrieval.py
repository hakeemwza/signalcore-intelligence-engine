"""Tests for Task 22: temporal querying, content-retrieval primitives, and
find_related_signals(). All fixtures are deterministic and hand-authored;
no LLM involvement anywhere in this file.
"""

import os
import tempfile

import pytest

from app.persistence.fingerprint import compute_fingerprint
from app.persistence.related_signals import find_related_signals
from app.persistence.signal_store import SignalStore

TITLE_A = "Battery storage capacity grows across the United States grid"
TITLE_B = "Battery storage capacity grows across the American grid"
TITLE_UNRELATED = "Completely unrelated pipeline regulation news"


def make_signal(signal_id, url, title, platform="government_release",
                 created_at="2026-08-07T00:00:00Z", sector=None, country=None, tags=None):
    signal = {
        "signal_id": signal_id,
        "source": {"platform": platform, "url": url, "author": "Example Publisher"},
        "content": {"title": title, "body": "Some article body text."},
        "metadata": {"tags": tags or []},
        "timestamps": {"created_at": created_at, "ingested_at": "2026-09-05T00:00:00Z"},
        "status": {"validated": True, "processed": False, "archived": False},
    }
    if sector:
        signal["sector"] = sector
    if country:
        signal["geography"] = {"country": country, "region": "united_states"}
    return signal


@pytest.fixture
def temp_db_path():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.remove(path)


@pytest.fixture
def populated_store(temp_db_path):
    store = SignalStore(temp_db_path)
    signals = {
        "s1": make_signal("s1", "https://a.com/1", TITLE_A, created_at="2026-08-01T00:00:00Z",
                           sector="energy_storage", country="US"),
        "s2": make_signal("s2", "https://b.com/2", TITLE_B, created_at="2026-08-02T00:00:00Z",
                           sector="energy_storage", country="US"),
        "s3": make_signal("s3", "https://c.com/3", TITLE_UNRELATED, created_at="2026-08-03T00:00:00Z",
                           sector="oil_and_gas", country="US"),
        "s4": make_signal("s4", "https://d.com/4", TITLE_A.replace("United States", "domestic"),
                           created_at="2026-09-01T00:00:00Z", sector="energy_storage",
                           country="US", platform="job_posting"),
        "s5": make_signal("s5", "https://e.com/5", "Solar deployment expands in India",
                           created_at="2026-08-04T00:00:00Z", sector="renewables", country="IN",
                           tags=["photovoltaic"]),
    }
    for s in signals.values():
        store.insert_signal(s, compute_fingerprint(s))
    yield store, signals
    store.close()


# --- temporal queries ------------------------------------------------

def test_get_published_after(populated_store):
    store, _ = populated_store
    results = store.get_published_after("2026-08-01T12:00:00Z")
    assert {r["signal_id"] for r in results} == {"s2", "s3", "s4", "s5"}


def test_get_published_before(populated_store):
    store, _ = populated_store
    results = store.get_published_before("2026-08-02T00:00:00Z")
    assert {r["signal_id"] for r in results} == {"s1"}


def test_get_published_between(populated_store):
    store, _ = populated_store
    results = store.get_published_between("2026-08-01T00:00:00Z", "2026-08-03T00:00:00Z")
    assert {r["signal_id"] for r in results} == {"s1", "s2", "s3"}


def test_publication_ordering_ascending_for_after_query(populated_store):
    store, _ = populated_store
    results = store.get_published_after("2026-08-01T12:00:00Z")
    published_dates = [r["published_at"] for r in results]
    assert published_dates == sorted(published_dates)


def test_recent_signals_ordered_by_publication_time_not_storage_time(populated_store):
    """All 5 signals were inserted in the same order they're defined
    (s1..s5), but s4 has the LATEST published_at despite not being
    inserted last -- proving ordering is by publication time."""
    store, _ = populated_store
    recent = store.list_recent_by_published_at(limit=10)
    assert recent[0]["signal_id"] == "s4"


def test_get_by_source_platform(populated_store):
    store, _ = populated_store
    results = store.get_by_source_platform("job_posting")
    assert {r["signal_id"] for r in results} == {"s4"}


def test_get_by_source_url(populated_store):
    store, _ = populated_store
    results = store.get_by_source_url("https://a.com/1")
    assert len(results) == 1
    assert results[0]["signal_id"] == "s1"


# --- content/entity retrieval primitives ------------------------------

def test_sector_filtering(populated_store):
    store, _ = populated_store
    results = store.get_by_sector("energy_storage")
    assert {r["signal_id"] for r in results} == {"s1", "s2", "s4"}


def test_geography_filtering(populated_store):
    store, _ = populated_store
    results = store.get_by_country("IN")
    assert {r["signal_id"] for r in results} == {"s5"}


def test_technology_tag_filtering(populated_store):
    store, _ = populated_store
    results = store.get_by_technology("photovoltaic")
    assert {r["signal_id"] for r in results} == {"s5"}


# --- related-signal search ---------------------------------------------

def test_related_signal_retrieval(populated_store):
    """Related-signal retrieval."""
    store, signals = populated_store
    related = find_related_signals(store, signals["s1"], time_window_days=60)
    assert "s2" in {r.signal_id for r in related}


def test_unrelated_signals_excluded(populated_store):
    """Unrelated signals excluded."""
    store, signals = populated_store
    related = find_related_signals(store, signals["s1"], time_window_days=60)
    ids = {r.signal_id for r in related}
    assert "s3" not in ids  # different topic entirely
    assert "s5" not in ids  # different topic entirely


def test_time_window_restriction(populated_store):
    """Time-window restriction."""
    store, signals = populated_store
    tight = find_related_signals(store, signals["s1"], time_window_days=0.5)
    wide = find_related_signals(store, signals["s1"], time_window_days=60)
    assert "s2" not in {r.signal_id for r in tight}
    assert "s2" in {r.signal_id for r in wide}


def test_source_platform_exclusion(populated_store):
    """Source-platform exclusion."""
    store, signals = populated_store
    without_exclusion = find_related_signals(store, signals["s1"], time_window_days=60, sector="energy_storage")
    with_exclusion = find_related_signals(
        store, signals["s1"], time_window_days=60, sector="energy_storage", exclude_platforms=["job_posting"]
    )
    # s4 has high title similarity and matching sector, so it would appear
    # without exclusion but not with it.
    assert "s4" in {r.signal_id for r in without_exclusion}
    assert "s4" not in {r.signal_id for r in with_exclusion}


def test_sector_filter_on_related_signals(populated_store):
    store, signals = populated_store
    related = find_related_signals(store, signals["s1"], sector="oil_and_gas", time_window_days=60)
    assert related == []  # s2 is a title match but wrong sector when filtered


def test_related_signal_search_is_deterministic(populated_store):
    """Deterministic repeated results."""
    store, signals = populated_store
    first = find_related_signals(store, signals["s1"], time_window_days=60)
    second = find_related_signals(store, signals["s1"], time_window_days=60)
    assert [r.signal_id for r in first] == [r.signal_id for r in second]


def test_related_signal_result_limit(populated_store):
    """Result limits."""
    store, signals = populated_store
    limited = find_related_signals(store, signals["s1"], time_window_days=60, limit=1)
    assert len(limited) <= 1


def test_related_signal_context_shape_and_match_reason(populated_store):
    store, signals = populated_store
    related = find_related_signals(store, signals["s1"], time_window_days=60)
    assert len(related) > 0
    result = related[0]
    assert result.signal_id
    assert result.source_url
    assert result.source_platform
    assert result.title
    assert result.fingerprint
    assert result.match_reason is not None
    assert "candidate" in result.match_reason  # documents this is not a confirmed event match


def test_related_signals_never_mutates_canonical_signal(populated_store):
    store, signals = populated_store
    import copy
    original = copy.deepcopy(signals["s1"])
    find_related_signals(store, signals["s1"], time_window_days=60)
    assert signals["s1"] == original
