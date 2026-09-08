"""Tests for the format-enforcement fix in validator/schema_registry.py (Task 15).

Task 14's audit found that get_validator_for() built a Draft202012Validator
without a FormatChecker, meaning declared "format" constraints (date-time,
uri) were accepted as annotations only and never actually enforced. This
file proves the fix: it exercises the "format" constraints declared on
REAL existing schema fields (signal.schema.json's timestamps.created_at
and source.url), rather than constructing an artificial schema solely for
this test, per the task's explicit instruction to prefer real fields where
practical.

IMPORTANT CAVEAT (documented here and in the final report, not glossed
over): jsonschema's default FormatChecker registers some format checks
(e.g. "uri") only when an optional dependency (rfc3987) is importable; if
that optional dependency is absent, the specific "uri" format check may
not be registered at all, and a malformed URI could still pass even with
format_checker attached. This repository's requirements.txt does not
currently declare rfc3987. The "date-time" check does not have this
caveat -- jsonschema has a built-in date-time checker with no optional
dependency required. This file's URI tests should be read with that
caveat in mind; they have not been confirmed against a real installed
jsonschema in this sandbox (see the accompanying report for why).
"""

import copy
import json
from pathlib import Path

from validator.schema_registry import get_validator_for

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def _load_valid_signal():
    with open(FIXTURES_DIR / "valid_signal.json", "r", encoding="utf-8") as f:
        return json.load(f)


def test_existing_valid_signal_fixture_still_passes_with_format_checking():
    """Regression guard required by the task: the existing valid fixture's
    real date-time values ('2026-08-28T12:00:00Z' etc.) and real URI value
    must remain valid once format enforcement is turned on -- this is not
    a hypothetical concern, since a naive fix could break well-formed data
    if the checker were misconfigured."""
    validator = get_validator_for("signal.schema.json")
    instance = _load_valid_signal()
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_valid_date_time_is_accepted():
    """A well-formed RFC 3339 date-time in an existing schema field
    (signal.schema.json's timestamps.created_at) is accepted."""
    validator = get_validator_for("signal.schema.json")
    instance = _load_valid_signal()
    instance["timestamps"]["created_at"] = "2026-01-15T09:30:00Z"
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_invalid_date_time_is_rejected():
    """A malformed date-time value in the same real field must now be
    rejected. Before this task's fix, this value would have silently
    passed, since 'format' was annotation-only."""
    validator = get_validator_for("signal.schema.json")
    instance = _load_valid_signal()
    instance["timestamps"]["created_at"] = "not-a-date"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a format validation error for a malformed date-time value"


def test_valid_uri_is_accepted():
    """A well-formed URI in an existing schema field (signal.schema.json's
    source.url) is accepted."""
    validator = get_validator_for("signal.schema.json")
    instance = _load_valid_signal()
    instance["source"]["url"] = "https://example.com/another-valid-path"
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_invalid_uri_is_rejected():
    """A malformed URI value in the same real field must now be rejected.

    CAVEAT: this test's ability to actually fail as expected depends on
    jsonschema's optional rfc3987 dependency being available for "uri"
    format checking -- see this file's module docstring and the Task 15
    report. This has not been empirically confirmed in this sandbox."""
    validator = get_validator_for("signal.schema.json")
    instance = _load_valid_signal()
    instance["source"]["url"] = "this is not a valid uri at all"
    errors = list(validator.iter_errors(instance))
    assert errors, (
        "expected a format validation error for a malformed uri value "
        "(if this fails, jsonschema's optional rfc3987 dependency for "
        "uri-format checking may not be installed -- see module docstring)"
    )


def test_source_urls_format_also_enforced_on_a_second_schema():
    """Supplementary check (not one of the four explicitly required
    cases): confirms the fix applies at the shared get_validator_for()
    level, not just for signal.schema.json, by exercising
    energy-entity.schema.json's source_urls (also format: uri)."""
    validator = get_validator_for("energy-entity.schema.json")
    instance = {
        "entity_id": "ent_1",
        "entity_type": "developer",
        "name": "Example Developer",
        "confidence": 0.9,
        "source_urls": ["not a valid uri"],
    }
    errors = list(validator.iter_errors(instance))
    assert errors, (
        "expected a format validation error for a malformed uri in "
        "energy-entity.schema.json's source_urls (same rfc3987 caveat "
        "as above applies)"
    )
