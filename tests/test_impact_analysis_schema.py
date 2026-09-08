"""Tests for schemas/impact-analysis.schema.json (Task 12).

Uses the registry-backed validator (validator/schema_registry.get_validator_for),
since impact-analysis.schema.json contains external $refs into common-defs.schema.json
and a local $ref into its own $defs.impact_dimension.
"""

import copy

from validator.schema_registry import get_validator_for, get_schema


def _valid_full_impact_analysis():
    return {
        "impact_id": "impact_00000001",
        "strategic_impact": {"magnitude": "high", "direction": "positive", "reasoning": "Expands addressable market."},
        "financial_impact": {"magnitude": "moderate", "direction": "positive"},
        "operational_impact": {"magnitude": "low", "direction": "neutral"},
        "regulatory_impact": {"magnitude": "negligible"},
        "market_impact": {"magnitude": "high", "direction": "mixed"},
        "infrastructure_impact": {"magnitude": "moderate", "direction": "unknown"},
        "competitive_impact": {"magnitude": "critical", "direction": "negative"},
        "time_horizon": "medium_term",
        "risks": ["Increased regulatory scrutiny of large-scale storage projects."],
        "opportunities": ["First-mover advantage in this market."],
        "strategic_implication": "This shifts the competitive balance in favor of vertically integrated developers.",
        "sector": "energy_storage",
        "geography": {"region": "united_states", "country": "US"},
        "entity_ids": ["ent_company_00000001"],
        "supporting_signal_ids": ["sig_00000001"],
        "supporting_event_ids": ["evt_00000001"],
        "supporting_trend_ids": ["trend_00000001"],
        "supporting_evidence": ["Company press release confirms scale and timeline."],
        "confidence": 0.7,
        "reasoning_summary": "Assessment based on capacity scale and market positioning.",
    }


def test_valid_minimal_impact_analysis_passes():
    """1. Valid minimal impact analysis passes."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = {"impact_id": "impact_00000002", "confidence": 0.4}
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_valid_full_impact_analysis_passes():
    """2. Valid full impact analysis passes."""
    validator = get_validator_for("impact-analysis.schema.json")
    errors = list(validator.iter_errors(_valid_full_impact_analysis()))
    assert errors == [], [e.message for e in errors]


def test_all_seven_impact_dimensions_accepted():
    """3. All seven impact dimensions are accepted."""
    schema = get_schema("impact-analysis.schema.json")
    dimensions = [
        "strategic_impact", "financial_impact", "operational_impact",
        "regulatory_impact", "market_impact", "infrastructure_impact", "competitive_impact",
    ]
    for dim in dimensions:
        assert dim in schema["properties"], f"'{dim}' should be a declared property"

    validator = get_validator_for("impact-analysis.schema.json")
    for dim in dimensions:
        instance = {"impact_id": "impact_x", "confidence": 0.5, dim: {"magnitude": "moderate"}}
        errors = list(validator.iter_errors(instance))
        assert errors == [], f"{dim}: {[e.message for e in errors]}"


def test_invalid_impact_magnitude_fails():
    """4. Invalid impact magnitude is rejected."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = _valid_full_impact_analysis()
    instance["financial_impact"] = {"magnitude": "extreme"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unrecognized magnitude value"


def test_invalid_impact_direction_fails():
    """5. Invalid impact direction is rejected."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = _valid_full_impact_analysis()
    instance["financial_impact"] = {"magnitude": "high", "direction": "sideways"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unrecognized direction value"


def test_invalid_time_horizon_fails():
    """6. Invalid time horizon is rejected."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = _valid_full_impact_analysis()
    instance["time_horizon"] = "eventually"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unrecognized time_horizon value"


def test_missing_impact_id_fails():
    """7. Missing required impact_id fails."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = {"confidence": 0.5}
    errors = list(validator.iter_errors(instance))
    assert any(e.validator == "required" and "impact_id" in e.message for e in errors)


def test_missing_confidence_fails():
    """8. Missing required confidence fails."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = {"impact_id": "impact_x"}
    errors = list(validator.iter_errors(instance))
    assert any(e.validator == "required" and "confidence" in e.message for e in errors)


def test_confidence_below_zero_fails():
    """9. Confidence below 0 fails."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = {"impact_id": "impact_x", "confidence": -0.1}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for confidence below 0"


def test_confidence_above_one_fails():
    """10. Confidence above 1 fails."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = {"impact_id": "impact_x", "confidence": 1.5}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for confidence above 1"


def test_embedded_full_entity_object_rejected_for_entity_ids():
    """11. Embedded full entity object is rejected where ID references
    are expected."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = _valid_full_impact_analysis()
    instance["entity_ids"] = [{
        "entity_id": "ent_1", "entity_type": "company", "name": "X", "confidence": 0.9,
    }]
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an embedded object instead of an ID string"


def test_valid_entity_ids_pass():
    """12. Valid entity IDs pass."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = {"impact_id": "impact_x", "confidence": 0.5, "entity_ids": ["ent_1", "ent_2"]}
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_geography_uses_common_defs_ref():
    """13. Geography uses the common-defs $ref."""
    schema = get_schema("impact-analysis.schema.json")
    assert schema["properties"]["geography"]["$ref"] == "common-defs.schema.json#/$defs/geography"


def test_invalid_geography_region_fails():
    """14. Invalid geography region is rejected."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = _valid_full_impact_analysis()
    instance["geography"] = {"region": "atlantis"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unknown geography.region"


def test_sector_uses_common_defs_ref():
    """15. Sector uses the common-defs $ref."""
    schema = get_schema("impact-analysis.schema.json")
    assert schema["properties"]["sector"]["$ref"] == "common-defs.schema.json#/$defs/sector"


def test_invalid_sector_fails():
    """16. Invalid sector is rejected. 'solar' is a real value elsewhere
    (a subsector), proving the sector/subsector distinction is enforced."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = _valid_full_impact_analysis()
    instance["sector"] = "solar"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a subsector-level value in 'sector'"


def test_supporting_signal_event_trend_ids_accepted():
    """17. Supporting signal/event/trend IDs are accepted."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = {
        "impact_id": "impact_x", "confidence": 0.5,
        "supporting_signal_ids": ["sig_1"], "supporting_event_ids": ["evt_1"],
        "supporting_trend_ids": ["trend_1"], "supporting_evidence": ["some evidence"],
    }
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_risks_opportunities_strategic_implication_accepted():
    """18. Risks/opportunities/strategic implication are accepted."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = {
        "impact_id": "impact_x", "confidence": 0.5,
        "risks": ["risk one"], "opportunities": ["opportunity one"],
        "strategic_implication": "This matters because...",
    }
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_recommendations_not_embedded_in_impact_analysis():
    """19. Recommendations are NOT embedded in Impact Analysis."""
    schema = get_schema("impact-analysis.schema.json")
    assert "recommendations" not in schema["properties"]
    assert "recommendation" not in schema["properties"]

    validator = get_validator_for("impact-analysis.schema.json")
    instance = _valid_full_impact_analysis()
    instance["recommendations"] = [{"title": "Do something", "priority": "high", "objective": "x"}]
    errors = list(validator.iter_errors(instance))
    assert errors, "a 'recommendations' field should be rejected as an undeclared property"


def test_unknown_additional_properties_rejected():
    """20. Unknown additional properties are rejected."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = _valid_full_impact_analysis()
    instance["some_unexpected_field"] = "nope"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an undeclared top-level property"


def test_impact_dimension_requires_magnitude_when_present():
    """Additional invariant: if a dimension object is present at all, it
    must at least state a magnitude (direction/reasoning may be omitted)."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = {"impact_id": "impact_x", "confidence": 0.5, "financial_impact": {"direction": "positive"}}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a dimension object missing 'magnitude'"


def test_impact_dimension_rejects_unknown_subfields():
    """Additional invariant: the impact_dimension shape is closed, matching
    the strictness pattern used elsewhere for nested structured objects
    (e.g. competitor.schema.json's per-competitor items)."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = {
        "impact_id": "impact_x", "confidence": 0.5,
        "financial_impact": {"magnitude": "high", "numeric_score": 87},
    }
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an undeclared impact_dimension field"


def test_confidence_and_magnitude_are_independent_axes():
    """Architectural invariant: a high-magnitude impact can carry only
    moderate confidence, and vice versa -- the schema must not couple them."""
    validator = get_validator_for("impact-analysis.schema.json")
    instance = {
        "impact_id": "impact_x",
        "confidence": 0.4,
        "financial_impact": {"magnitude": "critical"},
    }
    errors = list(validator.iter_errors(instance))
    assert errors == [], "a low-confidence, high-magnitude combination must be structurally valid"
