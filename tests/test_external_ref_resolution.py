"""Proves that external fragment $refs (e.g.
"common-defs.schema.json#/$defs/geography") resolve correctly under the
Draft 2020-12 validation setup, using a real Registry — not just that the
JSON text looks right.

Covers all three migrated consumer schemas (classification, energy-entity,
energy-event) so that every common-defs $def actually wired in this task
(sector, geography, quantity, money, identifier, iso_country) is exercised
through at least one consumer.
"""

from validator.schema_registry import get_validator_for, get_schema


def test_common_defs_loads_successfully():
    """common-defs.schema.json parses and contains the expected $defs."""
    schema = get_schema("common-defs.schema.json")
    for name in ("iso_country", "iso_currency", "geography", "money", "quantity", "sector", "identifier"):
        assert name in schema["$defs"]


def test_classification_schema_declares_external_refs():
    """Sanity check that the $refs actually point at common-defs, so a
    passing/failing test below can't be explained by some other cause."""
    schema = get_schema("classification.schema.json")
    assert schema["properties"]["sector"]["$ref"] == "common-defs.schema.json#/$defs/sector"
    assert schema["properties"]["geography"]["$ref"] == "common-defs.schema.json#/$defs/geography"


# ---------------------------------------------------------------------------
# classification.schema.json: sector + geography (both refs land in one schema)
# ---------------------------------------------------------------------------

def _valid_classification_instance():
    return {
        "primary_category": "market",
        "confidence": 0.8,
        "business_impact": "high",
        "sector": "renewables",
        "geography": {"region": "united_kingdom", "country": "GB"},
    }


def test_classification_valid_instance_passes():
    validator = get_validator_for("classification.schema.json")
    errors = list(validator.iter_errors(_valid_classification_instance()))
    assert errors == [], [e.message for e in errors]


def test_classification_invalid_sector_fails_via_common_defs():
    """'solar' was a perfectly valid string before this task's migration
    (sector was an unconstrained string). It is NOT one of the eight
    energy-taxonomy sector values now enforced via common-defs, so this
    proves the external $ref is actually being resolved and enforced,
    not silently ignored."""
    validator = get_validator_for("classification.schema.json")
    instance = _valid_classification_instance()
    instance["sector"] = "solar"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a subsector-level value in 'sector'"


def test_classification_invalid_geography_region_fails_via_common_defs():
    """An unknown region value was previously accepted (region was an
    unconstrained string). It must now fail via the common-defs geography
    definition."""
    validator = get_validator_for("classification.schema.json")
    instance = _valid_classification_instance()
    instance["geography"] = {"region": "atlantis"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unknown geography.region"


# ---------------------------------------------------------------------------
# energy-entity.schema.json: sector + country + identifiers[]
# ---------------------------------------------------------------------------

def _valid_entity_instance():
    return {
        "entity_id": "ent_00000001",
        "entity_type": "developer",
        "name": "Example Renewables Developer",
        "confidence": 0.9,
        "sector": "renewables",
        "country": "US",
        "identifiers": [{"type": "duns", "value": "123456789"}],
    }


def test_entity_valid_instance_passes():
    validator = get_validator_for("energy-entity.schema.json")
    errors = list(validator.iter_errors(_valid_entity_instance()))
    assert errors == [], [e.message for e in errors]


def test_entity_invalid_country_fails_via_common_defs():
    """A full country name was previously accepted (country was an
    unconstrained string). It must now fail the iso_country pattern."""
    validator = get_validator_for("energy-entity.schema.json")
    instance = _valid_entity_instance()
    instance["country"] = "United States"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a non-ISO country value"


def test_entity_invalid_identifier_type_fails_via_common_defs():
    """An identifier 'type' outside the common-defs enum was previously
    accepted (identifiers[].type was an unconstrained string)."""
    validator = get_validator_for("energy-entity.schema.json")
    instance = _valid_entity_instance()
    instance["identifiers"] = [{"type": "made_up_id_scheme", "value": "123"}]
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unrecognized identifier type"


# ---------------------------------------------------------------------------
# energy-event.schema.json: sector + geography + capacity (quantity) + financial_value (money)
# ---------------------------------------------------------------------------

def _valid_event_instance():
    return {
        "event_id": "evt_00000001",
        "event_type": "capacity_addition",
        "confidence": 0.85,
        "sector": "power",
        "geography": {"region": "india", "country": "IN"},
        "capacity": {"value": 250, "unit": "MW"},
        "financial_value": {"value": 100000000, "currency": "USD"},
    }


def test_event_valid_instance_passes():
    validator = get_validator_for("energy-event.schema.json")
    errors = list(validator.iter_errors(_valid_event_instance()))
    assert errors == [], [e.message for e in errors]


def test_event_invalid_capacity_unit_fails_via_common_defs():
    """A free-text unit was previously accepted (capacity.unit was an
    unconstrained string). It must now fail the quantity unit enum."""
    validator = get_validator_for("energy-event.schema.json")
    instance = _valid_event_instance()
    instance["capacity"] = {"value": 250, "unit": "megawatts"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a non-enum quantity unit"


def test_event_invalid_financial_value_missing_currency_fails_via_common_defs():
    """financial_value.currency was previously optional (an unconstrained,
    non-required string). money requires both value and currency."""
    validator = get_validator_for("energy-event.schema.json")
    instance = _valid_event_instance()
    instance["financial_value"] = {"value": 100000000}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for money missing required 'currency'"
