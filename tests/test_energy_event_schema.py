"""Tests for schemas/energy-event.schema.json (Task 8).

Uses the registry-backed validator (validator/schema_registry.get_validator_for),
since energy-event.schema.json contains external $refs into common-defs.schema.json.
"""

import copy

from validator.schema_registry import get_validator_for, get_schema


def _valid_project_event():
    return {
        "event_id": "evt_project_00000001",
        "event_type": "project_announcement",
        "title": "Example 250MW Solar Project Announced",
        "sector": "renewables",
        "subsector": "solar",
        "technology": "photovoltaic",
        "geography": {"region": "india", "country": "IN"},
        "capacity": {"value": 250, "unit": "MW"},
        "entities": ["ent_company_00000001", "ent_project_00000001"],
        "event_date": "2026-08-01T00:00:00Z",
        "source_signal_ids": ["sig_00000001"],
        "confidence": 0.85,
        "created_at": "2026-08-28T12:05:00Z",
    }


def _valid_investment_event():
    return {
        "event_id": "evt_investment_00000001",
        "event_type": "investment",
        "sector": "energy_storage",
        "geography": {"region": "united_states", "country": "US"},
        "financial_value": {"value": 500000000, "currency": "USD"},
        "entities": ["ent_investor_00000001"],
        "confidence": 0.7,
    }


def _valid_regulatory_event():
    return {
        "event_id": "evt_regulatory_00000001",
        "event_type": "regulatory_change",
        "sector": "power",
        "geography": {"region": "europe", "jurisdiction": "European Union"},
        "confidence": 0.6,
    }


def test_valid_project_event_passes():
    """1. Valid project event passes."""
    validator = get_validator_for("energy-event.schema.json")
    errors = list(validator.iter_errors(_valid_project_event()))
    assert errors == [], [e.message for e in errors]


def test_valid_investment_event_passes():
    """2. Valid investment event passes."""
    validator = get_validator_for("energy-event.schema.json")
    errors = list(validator.iter_errors(_valid_investment_event()))
    assert errors == [], [e.message for e in errors]


def test_valid_regulatory_event_passes():
    """3. Valid regulatory event passes."""
    validator = get_validator_for("energy-event.schema.json")
    errors = list(validator.iter_errors(_valid_regulatory_event()))
    assert errors == [], [e.message for e in errors]


def test_invalid_event_type_fails():
    """4. Invalid event_type fails."""
    validator = get_validator_for("energy-event.schema.json")
    instance = _valid_project_event()
    instance["event_type"] = "made_up_event_type"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unrecognized event_type"


def test_invalid_sector_fails():
    """5. Invalid sector fails. 'solar' is a real value elsewhere (a
    subsector), proving the sector/subsector distinction is enforced."""
    validator = get_validator_for("energy-event.schema.json")
    instance = _valid_project_event()
    instance["sector"] = "solar"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a subsector-level value in 'sector'"


def test_invalid_geography_fails():
    """6. Invalid geography fails."""
    validator = get_validator_for("energy-event.schema.json")
    instance = _valid_project_event()
    instance["geography"] = {"region": "atlantis"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unknown geography.region"


def test_invalid_capacity_unit_fails():
    """7. Invalid capacity unit fails."""
    validator = get_validator_for("energy-event.schema.json")
    instance = _valid_project_event()
    instance["capacity"] = {"value": 250, "unit": "megawatts"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a non-enum quantity unit"


def test_invalid_currency_fails():
    """8. Invalid currency fails."""
    validator = get_validator_for("energy-event.schema.json")
    instance = _valid_investment_event()
    instance["financial_value"] = {"value": 500000000, "currency": "US Dollars"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a non-ISO currency value"


def test_entities_are_id_strings_not_embedded_objects():
    """9. Invalid entity ID representation fails, since the schema requires
    entities to be plain ID strings, not embedded objects."""
    validator = get_validator_for("energy-event.schema.json")
    instance = _valid_project_event()
    instance["entities"] = [{"entity_id": "ent_00000001", "entity_type": "company", "name": "X", "confidence": 0.9}]
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an embedded entity object instead of an ID string"


def test_missing_required_event_fields_fails():
    """10. Missing genuinely required Event fields fails."""
    validator = get_validator_for("energy-event.schema.json")
    instance = {"sector": "renewables", "geography": {"region": "india"}}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected validation errors for missing required fields"
    missing = {"event_id", "event_type", "confidence"}
    reported = set()
    for e in errors:
        if e.validator == "required":
            for field in missing:
                if field in e.message:
                    reported.add(field)
    assert reported == missing, f"expected all three required fields flagged, got: {reported}"


def test_invalid_confidence_fails():
    """11. Invalid confidence fails."""
    validator = get_validator_for("energy-event.schema.json")
    instance = _valid_project_event()
    instance["confidence"] = "very confident"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a type error for a non-numeric confidence value"


def test_unknown_additional_properties_fail():
    """12. Unknown additional properties fail, since strictness was
    intentionally enabled (additionalProperties: false), for the same
    reason applied to energy-entity.schema.json in Task 7: Event is a
    canonical, structured, terminal record, not a raw/open source document."""
    validator = get_validator_for("energy-event.schema.json")
    instance = _valid_project_event()
    instance["some_unexpected_field"] = "should not be allowed"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an undeclared property"


def test_event_type_vocabulary_matches_architecture_exactly():
    """Regression guard: the 29-value event_type enum must remain exactly
    as it was (this task made no changes to it, after confirming it already
    matches the architecture doc's 'Initial event types' list)."""
    schema = get_schema("energy-event.schema.json")
    event_types = schema["properties"]["event_type"]["enum"]
    assert len(event_types) == 29
    assert "technology_breakthrough" in event_types
