"""Unit tests for app.ingestion (Task 18).

Uses the deterministic real-content fixture instead of a live network call,
since this sandbox's network access is blocked for all external hosts (see
Task 14/15/17 audits). The fixture's text content is genuine, real-world
content (see fixtures/real_source_eia_battery_storage.json's provenance
note), even though the fetch itself is not re-executed here.
"""

from app.ingestion.eia_today_in_energy_adapter import get_normalized_source_item_from_fixture
from app.ingestion.signal_builder import create_candidate_signal
from validator.schema_registry import get_validator_for

RETRIEVED_AT = "2026-09-03T19:32:00Z"


def test_source_adapter_returns_normalized_source_object():
    """1. Source adapter returns normalized source object."""
    normalized = get_normalized_source_item_from_fixture(retrieved_at=RETRIEVED_AT)

    assert normalized["source_url"] == "https://www.eia.gov/todayinenergy/detail.php?id=67925"
    assert normalized["source_title"] == "Battery storage capacity averaged 70% growth over the last three years"
    assert normalized["source_publisher"] == "U.S. Energy Information Administration (EIA)"
    assert normalized["source_type"] == "government_release"
    assert normalized["publication_timestamp"] == "2026-08-07T00:00:00Z"
    assert normalized["retrieval_timestamp"] == RETRIEVED_AT
    assert "Bellefield Solar and Energy Storage Farm" in normalized["text"]
    assert "8.3 GW" in normalized["text"]


def test_candidate_signal_is_constructed_correctly():
    """2. Candidate signal is constructed correctly."""
    normalized = get_normalized_source_item_from_fixture(retrieved_at=RETRIEVED_AT)
    signal = create_candidate_signal(
        normalized,
        signal_id="sig_eia_battery_storage_00000001",
        sector="energy_storage",
        geography={"region": "united_states", "country": "US"},
        tags=["battery_storage", "capacity", "solar"],
    )

    assert signal["signal_id"] == "sig_eia_battery_storage_00000001"
    assert signal["source"]["platform"] == "government_release"
    assert signal["source"]["url"] == normalized["source_url"]
    assert signal["source"]["author"] == "U.S. Energy Information Administration (EIA)"
    assert signal["content"]["title"] == normalized["source_title"]
    assert "Bellefield" in signal["content"]["body"]
    assert signal["sector"] == "energy_storage"
    assert signal["geography"] == {"region": "united_states", "country": "US"}
    assert signal["timestamps"]["created_at"] == "2026-08-07T00:00:00Z"
    assert signal["timestamps"]["ingested_at"] == RETRIEVED_AT
    assert signal["status"]["validated"] is False


def test_valid_signal_passes_existing_validator():
    """3. Valid signal passes existing validator (reused, not duplicated)."""
    normalized = get_normalized_source_item_from_fixture(retrieved_at=RETRIEVED_AT)
    signal = create_candidate_signal(
        normalized,
        signal_id="sig_eia_battery_storage_00000001",
        sector="energy_storage",
        geography={"region": "united_states", "country": "US"},
    )
    validator = get_validator_for("signal.schema.json")
    errors = list(validator.iter_errors(signal))
    assert errors == [], [e.message for e in errors]


def test_invalid_signal_fails_existing_validator():
    """4. Invalid signal fails existing validator."""
    normalized = get_normalized_source_item_from_fixture(retrieved_at=RETRIEVED_AT)
    signal = create_candidate_signal(
        normalized,
        signal_id="sig_eia_battery_storage_00000001",
        sector="not_a_real_sector",  # invalid: not one of the 8 energy-taxonomy sectors
    )
    validator = get_validator_for("signal.schema.json")
    errors = list(validator.iter_errors(signal))
    assert errors, "expected an invalid sector value to be rejected"


def test_live_eia_source_smoke_test():
    """Network/integration-dependent live smoke test (Task 19 section 9).

    Attempts a REAL HTTP GET against the live EIA source and, if it
    succeeds, verifies title/date/URL/body extraction and candidate
    signal construction from the live response. This sandbox's network
    access is blocked for all external hosts at the egress-proxy level
    (confirmed repeatedly: Tasks 14/15/17/18 and this task all observe a
    403 'host_not_allowed' for every tested domain, including this one),
    so this test is expected to skip here -- it is not disabled or
    deleted, and will actually exercise the live path in an environment
    with real network access."""
    import pytest
    import requests

    from app.ingestion.eia_today_in_energy_adapter import (
        SOURCE_URL,
        fetch_source,
        normalize_source_item,
    )

    try:
        raw_html = fetch_source(SOURCE_URL, timeout_seconds=8)
    except requests.exceptions.RequestException as exc:
        pytest.skip(f"Live network access unavailable in this environment: {exc}")
        return

    normalized = normalize_source_item(
        raw_html, source_url=SOURCE_URL, retrieved_at="2026-09-04T00:00:00Z", fixture_mode=False
    )
    assert normalized["source_url"] == SOURCE_URL
    assert normalized["source_title"], "expected a non-empty title extracted from the live response"
    assert normalized["text"], "expected non-empty body text extracted from the live response"

    signal = create_candidate_signal(normalized, signal_id="sig_live_smoke_test_00000001")
    validator = get_validator_for("signal.schema.json")
    errors = list(validator.iter_errors(signal))
    assert errors == [], [e.message for e in errors]

