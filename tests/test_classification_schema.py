"""Tests for schemas/classification.schema.json (Task 6).

Uses the same registry-backed validator as tests/test_external_ref_resolution.py
(validator/schema_registry.get_validator_for), since classification.schema.json
contains external $refs into common-defs.schema.json and energy-event.schema.json.
"""

import copy

from validator.schema_registry import get_validator_for, get_schema


def _valid_classification_instance():
    return {
        "primary_category": "project",
        "confidence": 0.82,
        "business_impact": "high",
        "sector": "renewables",
        "subsector": "solar",
        "technologies": ["photovoltaic"],
        "geography": {"region": "india", "country": "IN"},
        "event_type": "project_announcement",
        "entities": ["ent_00000001"],
        "evidence": ["Company press release dated 2026-08-01 confirms project scope."],
    }


def test_valid_energy_classification_passes():
    """1. A valid energy classification passes."""
    validator = get_validator_for("classification.schema.json")
    instance = _valid_classification_instance()
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_invalid_sector_fails():
    """2. An invalid sector fails. 'solar' is a real value elsewhere in the
    repo (a subsector/technology), proving the sector/subsector distinction
    is genuinely enforced, not just rejecting garbage input."""
    validator = get_validator_for("classification.schema.json")
    instance = _valid_classification_instance()
    instance["sector"] = "solar"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a subsector-level value in 'sector'"


def test_invalid_geography_fails():
    """3. An invalid geography fails."""
    validator = get_validator_for("classification.schema.json")
    instance = _valid_classification_instance()
    instance["geography"] = {"region": "atlantis"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unknown geography.region"


def test_invalid_event_type_fails():
    """4. An invalid event_type fails."""
    validator = get_validator_for("classification.schema.json")
    instance = _valid_classification_instance()
    instance["event_type"] = "made_up_event_type"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unrecognized event_type"


def test_pain_categories_no_longer_declared_in_schema():
    """5. Recruiting-era pain_categories is no longer accepted, because it
    has been removed from the schema's declared properties. (The schema has
    no additionalProperties:false, so a stray 'pain_categories' key would
    not itself cause a validation error -- the meaningful, checkable claim
    is that the schema no longer declares or constrains it, i.e. it is no
    longer part of the Classification contract.)"""
    schema = get_schema("classification.schema.json")
    assert "pain_categories" not in schema["properties"]
    assert "vendors" not in schema["properties"]
    assert "products" not in schema["properties"]
    assert "events" not in schema["properties"]


def test_missing_required_classification_information_fails():
    """6. Missing genuinely required classification information fails."""
    validator = get_validator_for("classification.schema.json")
    instance = {
        "sector": "renewables",
        "geography": {"region": "india"},
        # primary_category, confidence, and business_impact all omitted
    }
    errors = list(validator.iter_errors(instance))
    assert errors, "expected validation errors for missing required fields"
    missing = {"primary_category", "confidence", "business_impact"}
    reported = set()
    for e in errors:
        if e.validator == "required":
            for field in missing:
                if field in e.message:
                    reported.add(field)
    assert reported == missing, f"expected all three required fields flagged, got: {reported}"


def test_confidence_property_is_now_defined():
    """Regression guard for the discovered defect: 'confidence' was listed
    in 'required' but had no property definition (so any value/type would
    have been silently accepted). It must now be a bounded number."""
    schema = get_schema("classification.schema.json")
    confidence_schema = schema["properties"]["confidence"]
    assert confidence_schema["type"] == "number"
    assert confidence_schema["minimum"] == 0
    assert confidence_schema["maximum"] == 1

    validator = get_validator_for("classification.schema.json")
    instance = _valid_classification_instance()
    instance["confidence"] = "very confident"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a type error for a non-numeric confidence value"


def test_optional_dimensions_may_be_absent():
    """A classification may legitimately have unknown technology/subsector/
    event_type/geography -- only primary_category, confidence, and
    business_impact are required."""
    validator = get_validator_for("classification.schema.json")
    instance = {
        "primary_category": "market",
        "confidence": 0.4,
        "business_impact": "low",
    }
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]
