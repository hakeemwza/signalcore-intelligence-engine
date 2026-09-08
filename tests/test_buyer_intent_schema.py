"""Tests for schemas/buyer-intent.schema.json (Task 11).

Uses the registry-backed validator (validator/schema_registry.get_validator_for).
buyer-intent.schema.json itself has no external $refs (its buyer_entity_id and
observed_vendor_entity_ids are plain ID strings, not $ref'd objects), but the
registry is still used for consistency with the rest of the suite and because
it is $ref'd from intelligence-object.schema.json.
"""

from validator.schema_registry import get_validator_for, get_schema


def _valid_buyer_intent():
    return {
        "buyer_entity_id": "ent_company_00000003",
        "buying_stage": "evaluation",
        "intent_score": 72,
        "confidence": 0.65,
        "decision_drivers": ["Rising grid interconnection costs"],
        "opportunity_level": "near_term",
        "observed_technologies": ["battery_storage"],
        "observed_vendor_entity_ids": ["ent_company_00000004"],
    }


def test_valid_buyer_intent_passes():
    validator = get_validator_for("buyer-intent.schema.json")
    errors = list(validator.iter_errors(_valid_buyer_intent()))
    assert errors == [], [e.message for e in errors]


def test_minimal_valid_instance_passes():
    """Only buying_stage/intent_score/confidence are required; buyer_entity_id
    and every other dimension may be absent."""
    validator = get_validator_for("buyer-intent.schema.json")
    instance = {"buying_stage": "awareness", "intent_score": 10, "confidence": 0.3}
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_missing_required_fields_fails():
    validator = get_validator_for("buyer-intent.schema.json")
    instance = {"decision_drivers": ["x"]}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected validation errors for missing required fields"
    missing = {"buying_stage", "intent_score", "confidence"}
    reported = set()
    for e in errors:
        if e.validator == "required":
            for field in missing:
                if field in e.message:
                    reported.add(field)
    assert reported == missing, f"expected all three required fields flagged, got: {reported}"


def test_invalid_buying_stage_fails():
    validator = get_validator_for("buyer-intent.schema.json")
    instance = _valid_buyer_intent()
    instance["buying_stage"] = "made_up_stage"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unrecognized buying_stage"


def test_removed_saas_fields_no_longer_declared():
    """The SaaS-oriented residue (generic product/vendor-switching tracking)
    has been removed in favor of entity/technology references."""
    schema = get_schema("buyer-intent.schema.json")
    for field in ("switching_indicators", "observed_products", "observed_vendors"):
        assert field not in schema["properties"], f"'{field}' should have been removed"
    for field in ("buyer_entity_id", "observed_technologies", "observed_vendor_entity_ids"):
        assert field in schema["properties"], f"'{field}' should exist"


def test_buyer_intent_is_optional_in_intelligence_object():
    """Structural check: buyer_intent has never been (and remains not)
    required in intelligence-object.schema.json, consistent with it being
    an optional commercial-intelligence module."""
    io_schema = get_schema("intelligence-object.schema.json")
    assert "buyer_intent" not in io_schema.get("required", [])
    assert "buyer_intent" in io_schema["properties"]


def test_additional_properties_are_rejected():
    """Strictness decision, consistent with Entity/Event/Competitor/
    Intelligence Object: this is a controlled, agent-produced structured
    output."""
    validator = get_validator_for("buyer-intent.schema.json")
    instance = _valid_buyer_intent()
    instance["some_unexpected_field"] = "nope"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an undeclared property"
