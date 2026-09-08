"""Tests for the energy-domain dimensions added to signal.schema.json in
Task 5: sector, geography, and event_type. Uses the same validate_signal()
entry point as tests/test_signal_validation.py (now registry-backed, since
signal.schema.json contains external $refs into common-defs.schema.json and
energy-event.schema.json).

Maps to the task's required proof points:
  1. valid energy Signal passes            -> test_valid_energy_signal_passes
  2. invalid sector fails                  -> test_invalid_sector_fails
  3. invalid geography fails               -> test_invalid_geography_fails
  4. invalid event type fails              -> test_invalid_event_type_fails
  5. missing required core info fails      -> covered by
     tests/test_signal_validation.py::test_invalid_signal_fails, unchanged
     by this task (fixtures/invalid_signal.json still violates required
     top-level 'content', required 'source.url', and the 'signal_id' type).
"""

import json
import copy
from pathlib import Path

from validator.signal_validator import validate_signal

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def _load_valid_signal():
    with open(FIXTURES_DIR / "valid_signal.json", "r", encoding="utf-8") as f:
        return json.load(f)


def test_valid_energy_signal_passes():
    """The canonical valid fixture, which exercises sector, geography,
    event_type, and entities together, must validate cleanly."""
    instance = _load_valid_signal()
    errors = validate_signal(instance)
    assert errors == [], f"Expected no validation errors, got: {errors}"


def test_invalid_sector_fails():
    """A sector value outside energy-taxonomy.json's eight-value vocabulary
    (accessed here via common-defs.schema.json#/$defs/sector) must fail.
    'solar' is deliberately used: it is a real value elsewhere in the repo
    (a subsector/technology), which proves this isn't just rejecting
    garbage input but genuinely enforcing the sector/subsector distinction."""
    instance = copy.deepcopy(_load_valid_signal())
    instance["sector"] = "solar"
    errors = validate_signal(instance)
    assert errors, "expected a validation error for a subsector-level value in 'sector'"


def test_invalid_geography_fails():
    """A region value outside common-defs.schema.json#/$defs/geography's
    region enum must fail."""
    instance = copy.deepcopy(_load_valid_signal())
    instance["geography"] = {"region": "atlantis"}
    errors = validate_signal(instance)
    assert errors, "expected a validation error for an unknown geography.region"


def test_invalid_event_type_fails():
    """An event_type value outside the vocabulary reused from
    energy-event.schema.json#/properties/event_type must fail."""
    instance = copy.deepcopy(_load_valid_signal())
    instance["event_type"] = "made_up_event_type"
    errors = validate_signal(instance)
    assert errors, "expected a validation error for an unrecognized event_type"


def test_reddit_specific_fields_are_not_universal_signal_properties():
    """'subreddit' must no longer exist as a declared source property, and
    top-level 'score'/'comments' must no longer exist as declared metadata
    properties (structural check on the schema itself, not an instance)."""
    schema = json.load(open(Path(__file__).resolve().parent.parent / "schemas" / "signal.schema.json"))
    source_props = schema["properties"]["source"]["properties"]
    metadata_props = schema["properties"]["metadata"]["properties"]
    assert "subreddit" not in source_props
    assert "score" not in metadata_props
    assert "comments" not in metadata_props
