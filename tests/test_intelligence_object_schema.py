"""Tests for schemas/intelligence-object.schema.json (Task 10).

Uses the registry-backed validator (validator/schema_registry.get_validator_for),
since intelligence-object.schema.json $refs into signal, classification, entity,
event, and common-defs schemas.
"""

import copy

from validator.schema_registry import get_validator_for, get_schema


def _minimal_signal():
    return {
        "signal_id": "sig_00000001",
        "source": {"platform": "company_announcement", "url": "https://example.com/a"},
        "content": {"title": "t", "body": "b"},
        "metadata": {},
        "timestamps": {},
        "status": {},
    }


def _minimal_classification():
    return {
        "primary_category": "project",
        "confidence": 0.8,
        "business_impact": "high",
    }


def _minimal_audit():
    return {
        "executed_agents": ["ingestion", "validation", "classification"],
        "execution_order": ["ingestion", "validation", "classification"],
        "validation_passed": True,
    }


def _minimal_intelligence_object():
    return {
        "intelligence_id": "intel_00000001",
        "version": "1.0",
        "signal": _minimal_signal(),
        "classification": _minimal_classification(),
        "audit": _minimal_audit(),
    }


def test_minimal_intelligence_object_passes():
    """Only Signal, Classification, and Audit (plus intelligence_id/version)
    are required -- no trend/competitor/recommendations/metadata needed."""
    validator = get_validator_for("intelligence-object.schema.json")
    errors = list(validator.iter_errors(_minimal_intelligence_object()))
    assert errors == [], [e.message for e in errors]


def test_missing_audit_fails():
    """Audit is now required (it previously was not, despite the
    architecture naming it a required core component)."""
    validator = get_validator_for("intelligence-object.schema.json")
    instance = _minimal_intelligence_object()
    del instance["audit"]
    errors = list(validator.iter_errors(instance))
    assert any(e.validator == "required" and "audit" in e.message for e in errors)


def test_missing_trend_competitor_recommendations_no_longer_fails():
    """Regression guard for the fixed defect: trend/competitor/recommendations
    must no longer be required (previously they incorrectly were)."""
    validator = get_validator_for("intelligence-object.schema.json")
    instance = _minimal_intelligence_object()
    assert "trend" not in instance and "competitor" not in instance and "recommendations" not in instance
    errors = list(validator.iter_errors(instance))
    assert errors == [], f"trend/competitor/recommendations should be optional, got: {[e.message for e in errors]}"


def test_full_intelligence_object_with_optional_components_passes():
    """A fully populated object, including the new entities/events
    ('Entity Analysis' / 'Event Analysis') components, still passes."""
    validator = get_validator_for("intelligence-object.schema.json")
    instance = _minimal_intelligence_object()
    instance["entities"] = [{
        "entity_id": "ent_00000001", "entity_type": "developer", "name": "Example Developer",
        "confidence": 0.9, "sector": "renewables", "country": "US",
    }]
    instance["events"] = [{
        "event_id": "evt_00000001", "event_type": "project_announcement", "confidence": 0.85,
    }]
    instance["metadata"] = {
        "status": "completed", "overall_confidence": 0.8, "created_at": "2026-08-28T12:00:00Z",
        "sector": "renewables", "geography": {"region": "india", "country": "IN"},
    }
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_invalid_metadata_sector_fails_via_common_defs():
    """metadata.sector is now $ref'd to common-defs sector (was previously
    an unconstrained string)."""
    validator = get_validator_for("intelligence-object.schema.json")
    instance = _minimal_intelligence_object()
    instance["metadata"] = {
        "status": "completed", "overall_confidence": 0.8, "created_at": "2026-08-28T12:00:00Z",
        "sector": "solar",
    }
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a subsector-level value in metadata.sector"


def test_invalid_metadata_geography_fails_via_common_defs():
    """metadata.geography is now $ref'd to common-defs geography (was
    previously an unconstrained string)."""
    validator = get_validator_for("intelligence-object.schema.json")
    instance = _minimal_intelligence_object()
    instance["metadata"] = {
        "status": "completed", "overall_confidence": 0.8, "created_at": "2026-08-28T12:00:00Z",
        "geography": {"region": "atlantis"},
    }
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unknown metadata.geography.region"


def test_audit_missing_required_subfields_fails():
    validator = get_validator_for("intelligence-object.schema.json")
    instance = _minimal_intelligence_object()
    instance["audit"] = {"executed_agents": ["ingestion"]}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected validation errors for audit missing execution_order/validation_passed"


def test_additional_properties_are_rejected_at_all_levels():
    """Strictness decision, consistent with Entity/Event/Competitor: this is
    the terminal, Orchestrator-produced canonical artifact."""
    validator = get_validator_for("intelligence-object.schema.json")

    top_level = _minimal_intelligence_object()
    top_level["some_unexpected_field"] = "nope"
    assert list(validator.iter_errors(top_level)), "expected rejection of stray top-level field"

    bad_audit = _minimal_intelligence_object()
    bad_audit["audit"]["some_unexpected_field"] = "nope"
    assert list(validator.iter_errors(bad_audit)), "expected rejection of stray audit field"

    bad_metadata = _minimal_intelligence_object()
    bad_metadata["metadata"] = {
        "status": "completed", "overall_confidence": 0.8, "created_at": "2026-08-28T12:00:00Z",
        "some_unexpected_field": "nope",
    }
    assert list(validator.iter_errors(bad_metadata)), "expected rejection of stray metadata field"


def test_impact_analysis_is_optional():
    """impact_analysis (Task 12/13 wiring) is not required -- a minimal
    intelligence object with no impact_analysis at all remains valid."""
    io_schema = get_schema("intelligence-object.schema.json")
    assert "impact_analysis" not in io_schema.get("required", [])
    assert "impact_analysis" in io_schema["properties"]

    validator = get_validator_for("intelligence-object.schema.json")
    instance = _minimal_intelligence_object()
    assert "impact_analysis" not in instance
    errors = list(validator.iter_errors(instance))
    assert errors == [], f"impact_analysis should be optional, got: {[e.message for e in errors]}"


def test_valid_impact_analysis_resolves_external_reference():
    """A valid impact_analysis instance is checked against the real
    impact-analysis.schema.json contract via the external $ref (e.g. its
    own required 'impact_id'/'confidence', and its sector/geography
    common-defs $refs), not merely accepted as an arbitrary object."""
    validator = get_validator_for("intelligence-object.schema.json")
    instance = _minimal_intelligence_object()
    instance["impact_analysis"] = {
        "impact_id": "impact_00000001",
        "confidence": 0.7,
        "financial_impact": {"magnitude": "high", "direction": "positive"},
        "sector": "renewables",
        "geography": {"region": "united_states", "country": "US"},
        "entity_ids": ["ent_00000001"],
    }
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_malformed_impact_analysis_fails_missing_required_field():
    """A malformed impact_analysis (missing its own required 'impact_id')
    must fail -- proving the $ref is actually enforced, not just present
    syntactically."""
    validator = get_validator_for("intelligence-object.schema.json")
    instance = _minimal_intelligence_object()
    instance["impact_analysis"] = {"confidence": 0.7}
    errors = list(validator.iter_errors(instance))
    assert any(e.validator == "required" and "impact_id" in e.message for e in errors)


def test_malformed_impact_analysis_fails_invalid_sector():
    """A malformed impact_analysis using a subsector-level value in
    'sector' must fail via the common-defs $ref, proving the external
    reference resolves all the way through, not just at the top level."""
    validator = get_validator_for("intelligence-object.schema.json")
    instance = _minimal_intelligence_object()
    instance["impact_analysis"] = {
        "impact_id": "impact_00000002",
        "confidence": 0.5,
        "sector": "solar",
    }
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a subsector-level value in impact_analysis.sector"


def test_malformed_impact_analysis_fails_confidence_out_of_range():
    """A malformed impact_analysis with confidence outside [0, 1] must
    fail via its own bounded-number constraint."""
    validator = get_validator_for("intelligence-object.schema.json")
    instance = _minimal_intelligence_object()
    instance["impact_analysis"] = {"impact_id": "impact_00000003", "confidence": 1.4}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for confidence above 1"


def test_pipeline_and_orchestrator_version_moved_into_audit():
    """Structural check: pipeline_version/orchestrator_version now live in
    'audit' (per the architecture's Auditability section), not 'metadata'."""
    schema = get_schema("intelligence-object.schema.json")
    audit_props = schema["properties"]["audit"]["properties"]
    metadata_props = schema["properties"]["metadata"]["properties"]
    assert "pipeline_version" in audit_props
    assert "orchestrator_version" in audit_props
    assert "pipeline_version" not in metadata_props
    assert "orchestrator_version" not in metadata_props
