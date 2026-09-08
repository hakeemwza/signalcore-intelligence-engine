"""Tests for schemas/energy-entity.schema.json (Task 7).

Uses the registry-backed validator (validator/schema_registry.get_validator_for),
since energy-entity.schema.json contains external $refs into common-defs.schema.json.
"""

import copy

from validator.schema_registry import get_validator_for, get_schema


def _valid_company_entity():
    return {
        "entity_id": "ent_company_00000001",
        "entity_type": "developer",
        "name": "Example Renewables Developer",
        "legal_name": "Example Renewables Developer, Inc.",
        "confidence": 0.9,
        "sector": "renewables",
        "subsector": "solar",
        "country": "US",
        "region": "North America",
        "identifiers": [{"type": "duns", "value": "123456789"}],
        "source_urls": ["https://example.com/about"],
    }


def _valid_project_entity():
    return {
        "entity_id": "ent_project_00000001",
        "entity_type": "project",
        "name": "Example 250MW Solar Project",
        "confidence": 0.75,
        "sector": "renewables",
        "subsector": "solar",
        "country": "IN",
        "parent_entity": "ent_company_00000001",
    }


def _valid_technology_entity():
    return {
        "entity_id": "ent_technology_00000001",
        "entity_type": "technology",
        "name": "Bifacial Photovoltaic Panels",
        "confidence": 0.6,
        "sector": "renewables",
        "subsector": "solar",
    }


def test_valid_company_entity_passes():
    """1. Valid company entity passes."""
    validator = get_validator_for("energy-entity.schema.json")
    errors = list(validator.iter_errors(_valid_company_entity()))
    assert errors == [], [e.message for e in errors]


def test_valid_project_entity_passes():
    """2. Valid project entity passes."""
    validator = get_validator_for("energy-entity.schema.json")
    errors = list(validator.iter_errors(_valid_project_entity()))
    assert errors == [], [e.message for e in errors]


def test_valid_technology_entity_passes():
    """3. Valid technology entity passes (entity_type='technology' is
    present in the schema's enum)."""
    schema = get_schema("energy-entity.schema.json")
    assert "technology" in schema["properties"]["entity_type"]["enum"]
    validator = get_validator_for("energy-entity.schema.json")
    errors = list(validator.iter_errors(_valid_technology_entity()))
    assert errors == [], [e.message for e in errors]


def test_invalid_entity_type_fails():
    """4. Invalid entity_type fails."""
    validator = get_validator_for("energy-entity.schema.json")
    instance = _valid_company_entity()
    instance["entity_type"] = "candidate"  # recruiting-era concept, never valid here
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unrecognized entity_type"


def test_invalid_sector_fails():
    """5. Invalid sector fails. 'solar' is a real value elsewhere in the
    repo (a subsector), proving the sector/subsector distinction is
    genuinely enforced."""
    validator = get_validator_for("energy-entity.schema.json")
    instance = _valid_company_entity()
    instance["sector"] = "solar"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a subsector-level value in 'sector'"


def test_invalid_country_fails_via_common_defs():
    """6. Invalid country fails (country uses common-defs ISO validation)."""
    validator = get_validator_for("energy-entity.schema.json")
    instance = _valid_company_entity()
    instance["country"] = "United States"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a non-ISO country value"


def test_invalid_identifier_type_fails_via_common_defs():
    """7. Invalid identifier type fails (identifiers use common-defs)."""
    validator = get_validator_for("energy-entity.schema.json")
    instance = _valid_company_entity()
    instance["identifiers"] = [{"type": "made_up_id_scheme", "value": "123"}]
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unrecognized identifier type"


def test_missing_required_identity_fields_fails():
    """8. Missing genuinely required identity fields fails."""
    validator = get_validator_for("energy-entity.schema.json")
    instance = {"sector": "renewables", "country": "US"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected validation errors for missing required identity fields"
    missing = {"entity_id", "entity_type", "name", "confidence"}
    reported = set()
    for e in errors:
        if e.validator == "required":
            for field in missing:
                if field in e.message:
                    reported.add(field)
    assert reported == missing, f"expected all four required fields flagged, got: {reported}"


def test_additional_properties_are_rejected():
    """Strictness decision made in this task: energy-entity.schema.json now
    sets additionalProperties: false at the top level, since it is the
    canonical, terminal entity record (unlike Signal, which stays permissive
    to accommodate arbitrary raw sources). A stray/undeclared field must be
    rejected rather than silently passed through."""
    validator = get_validator_for("energy-entity.schema.json")
    instance = _valid_company_entity()
    instance["some_unexpected_field"] = "should not be allowed"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an undeclared property"


def test_confidence_represents_record_confidence_not_business_importance():
    """Confidence must remain a bounded number; this also guards against a
    regression back to an unconstrained/undefined confidence field (the
    defect found and fixed in classification.schema.json in Task 6 did not
    exist here, but is worth guarding against going forward)."""
    schema = get_schema("energy-entity.schema.json")
    confidence_schema = schema["properties"]["confidence"]
    assert confidence_schema["type"] == "number"
    assert confidence_schema["minimum"] == 0
    assert confidence_schema["maximum"] == 1

    validator = get_validator_for("energy-entity.schema.json")
    instance = _valid_company_entity()
    instance["confidence"] = "very important company"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a type error for a non-numeric confidence value"
