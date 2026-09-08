"""Tests for schemas/recommendation.schema.json (Task 17).

Uses the registry-backed validator (validator/schema_registry.get_validator_for),
following the same real jsonschema/referencing test architecture as every
other schema test file in this repository. recommendation.schema.json itself
has no external $refs (it carries plain ID-string references, e.g.
supporting_impact_ids, rather than $ref'd objects), so "external $ref
resolves correctly" (proof point 7) is verified via the whole-document $ref
that intelligence-object.schema.json makes to this schema.
"""

import copy

from validator.schema_registry import get_validator_for, get_schema


def _valid_minimal_recommendation():
    return {
        "recommendations": [
            {"title": "Monitor competitor capacity expansion", "priority": "medium", "objective": "Track market share risk."}
        ],
        "overall_confidence": 0.5,
    }


def _valid_energy_sector_recommendation():
    return {
        "recommendations": [
            {
                "recommendation_id": "rec_00000001",
                "title": "Accelerate battery storage procurement",
                "objective": "Capture first-mover advantage identified in impact analysis.",
                "description": "Given the projected capacity shortfall, initiate procurement discussions within the quarter.",
                "category": "operational",
                "priority": "high",
                "urgency": "soon",
                "expected_business_impact": "high",
                "estimated_effort": "medium",
                "estimated_timeframe": "Q2 2027",
                "success_metrics": ["Signed procurement agreement within 90 days"],
                "dependencies": ["Board approval"],
                "risks": ["Supplier lead times may extend beyond target window"],
                "supporting_impact_ids": ["impact_00000001"],
                "supporting_signal_ids": ["sig_00000001"],
                "supporting_evidence": ["Impact analysis identified high financial upside with moderate confidence."],
                "reasoning_summary": "Recommendation follows directly from the financial_impact assessment.",
                "confidence": 0.7,
            }
        ],
        "overall_priority": "high",
        "overall_confidence": 0.68,
        "analysis_timestamp": "2026-08-28T12:00:00Z",
        "agent_version": "1.0",
    }


def test_valid_minimal_recommendation_passes():
    """1. Valid minimal recommendation."""
    validator = get_validator_for("recommendation.schema.json")
    errors = list(validator.iter_errors(_valid_minimal_recommendation()))
    assert errors == [], [e.message for e in errors]


def test_valid_energy_sector_recommendation_passes():
    """2. Valid energy-sector recommendation."""
    validator = get_validator_for("recommendation.schema.json")
    errors = list(validator.iter_errors(_valid_energy_sector_recommendation()))
    assert errors == [], [e.message for e in errors]


def test_invalid_missing_required_field_fails():
    """3. Invalid missing required field."""
    validator = get_validator_for("recommendation.schema.json")
    instance = {"recommendations": [{"title": "x", "priority": "low", "objective": "y"}]}
    errors = list(validator.iter_errors(instance))
    assert any(e.validator == "required" and "overall_confidence" in e.message for e in errors)

    instance2 = {"recommendations": [{"priority": "low"}], "overall_confidence": 0.5}
    errors2 = list(validator.iter_errors(instance2))
    missing = {"title", "objective"}
    reported = set()
    for e in errors2:
        if e.validator == "required":
            for field in missing:
                if field in e.message:
                    reported.add(field)
    assert reported == missing, f"expected title/objective flagged, got: {reported}"


def test_invalid_confidence_below_zero_fails():
    """4. Invalid confidence below 0."""
    validator = get_validator_for("recommendation.schema.json")
    instance = _valid_minimal_recommendation()
    instance["overall_confidence"] = -0.1
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for overall_confidence below 0"

    instance2 = _valid_energy_sector_recommendation()
    instance2["recommendations"][0]["confidence"] = -0.5
    errors2 = list(validator.iter_errors(instance2))
    assert errors2, "expected a validation error for item-level confidence below 0"


def test_invalid_confidence_above_one_fails():
    """5. Invalid confidence above 1."""
    validator = get_validator_for("recommendation.schema.json")
    instance = _valid_minimal_recommendation()
    instance["overall_confidence"] = 1.5
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for overall_confidence above 1"


def test_invalid_enum_value_fails():
    """6. Invalid enum value. Also proves the confirmed recruiting-era
    'recruiting' category value is no longer accepted."""
    validator = get_validator_for("recommendation.schema.json")

    instance = _valid_energy_sector_recommendation()
    instance["recommendations"][0]["category"] = "recruiting"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected 'recruiting' to be rejected as an unrecognized category"

    instance2 = _valid_energy_sector_recommendation()
    instance2["recommendations"][0]["priority"] = "urgent"
    errors2 = list(validator.iter_errors(instance2))
    assert errors2, "expected an invalid priority value to be rejected"


def test_recruiting_and_saas_residue_no_longer_declared():
    """Structural check: the confirmed recruiting-era 'recruiting' value,
    and the adjacent SaaS-only category values it was found alongside, are
    no longer declared in the enum at all."""
    schema = get_schema("recommendation.schema.json")
    category_enum = schema["properties"]["recommendations"]["items"]["properties"]["category"]["enum"]
    for removed in ("recruiting", "sales", "marketing", "product", "customer_success"):
        assert removed not in category_enum, f"'{removed}' should have been removed"
    for kept in ("strategic", "financial", "operational", "regulatory", "market", "infrastructure", "competitive", "research"):
        assert kept in category_enum, f"'{kept}' should be present"


def test_external_reference_resolves_correctly():
    """7. Any external $ref used by the schema resolves correctly.

    recommendation.schema.json itself declares no external $refs (its
    cross-references, e.g. supporting_impact_ids, are plain ID strings,
    consistent with the ID-reference convention used across this
    repository since Task 5). What IS externally referenced is this
    schema itself, from intelligence-object.schema.json -- confirmed here
    by checking that reference resolves and that a recommendation set
    embeds validly within a minimal intelligence object."""
    schema = get_schema("recommendation.schema.json")
    assert "$ref" not in str(schema.get("properties", {})).replace("supporting_impact_ids", ""), (
        "recommendation.schema.json is not expected to declare its own external $refs"
    )

    io_schema = get_schema("intelligence-object.schema.json")
    assert io_schema["properties"]["recommendations"]["$ref"] == "recommendation.schema.json"

    io_validator = get_validator_for("intelligence-object.schema.json")
    minimal_io = {
        "intelligence_id": "intel_00000001",
        "version": "1.0",
        "signal": {
            "signal_id": "sig_1",
            "source": {"platform": "company_announcement", "url": "https://example.com/a"},
            "content": {"title": "t", "body": "b"},
            "metadata": {}, "timestamps": {}, "status": {},
        },
        "classification": {"primary_category": "project", "confidence": 0.8, "business_impact": "high"},
        "audit": {"executed_agents": ["ingestion"], "execution_order": ["ingestion"], "validation_passed": True},
        "recommendations": _valid_minimal_recommendation(),
    }
    errors = list(io_validator.iter_errors(minimal_io))
    assert errors == [], [e.message for e in errors]


def test_evidence_and_supporting_signal_linkage():
    """8. Evidence/supporting-signal linkage behaves according to the
    schema: supporting_impact_ids, supporting_signal_ids, and
    supporting_evidence are all plain string arrays, and an embedded
    object instead of an ID string is rejected."""
    validator = get_validator_for("recommendation.schema.json")

    valid = _valid_energy_sector_recommendation()
    errors = list(validator.iter_errors(valid))
    assert errors == [], [e.message for e in errors]

    bad = copy.deepcopy(valid)
    bad["recommendations"][0]["supporting_impact_ids"] = [{"impact_id": "impact_1", "confidence": 0.9}]
    errors2 = list(validator.iter_errors(bad))
    assert errors2, "expected an embedded object instead of an ID string to be rejected"


def test_regression_final_recommendation_structure():
    """9. Regression test for the final recommendation structure: the
    previously-missing top-level 'confidence' bug (required but never
    defined as a property) is fixed by requiring 'overall_confidence'
    instead, which does exist as a defined, bounded-number property."""
    schema = get_schema("recommendation.schema.json")
    assert schema["required"] == ["recommendations", "overall_confidence"]
    assert "overall_confidence" in schema["properties"]
    assert schema["properties"]["overall_confidence"]["type"] == "number"
    assert schema["properties"]["overall_confidence"]["minimum"] == 0
    assert schema["properties"]["overall_confidence"]["maximum"] == 1

    # A bare top-level "confidence" (the old, undefined required field name)
    # is no longer required and, since additionalProperties is now false,
    # would not even be accepted as a stray field.
    validator = get_validator_for("recommendation.schema.json")
    instance = _valid_minimal_recommendation()
    instance["confidence"] = 0.9
    errors = list(validator.iter_errors(instance))
    assert errors, "a stray top-level 'confidence' field should now be rejected (additionalProperties: false)"


def test_unknown_additional_properties_rejected():
    """Strictness, consistent with Entity/Event/Competitor/Intelligence
    Object/Buyer Intent/Impact Analysis: this is a controlled,
    agent-produced structured output."""
    validator = get_validator_for("recommendation.schema.json")

    top_level = _valid_energy_sector_recommendation()
    top_level["some_unexpected_field"] = "nope"
    assert list(validator.iter_errors(top_level)), "expected rejection of stray top-level field"

    item_level = _valid_energy_sector_recommendation()
    item_level["recommendations"][0]["some_unexpected_field"] = "nope"
    assert list(validator.iter_errors(item_level)), "expected rejection of stray recommendation-item field"
