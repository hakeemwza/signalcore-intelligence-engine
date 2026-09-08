"""Integration test for app.pipeline.orchestrator (Task 18).

Runs the ACTUAL orchestration code (app.pipeline.orchestrator.run_pipeline),
not individual functions in isolation, per the task's explicit instruction.
Uses MockLLMClient throughout -- this is a MOCKED execution of the full
pipeline shape, not a real end-to-end LLM run (see Task 18 report for the
explicit distinction).
"""

import json
from pathlib import Path

from app.pipeline.orchestrator import run_pipeline
from app.stages.llm_client import MockLLMClient
from validator.schema_registry import get_validator_for

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def _load_fixture(name: str) -> str:
    with open(FIXTURES_DIR / name, "r", encoding="utf-8") as f:
        return f.read()


def _build_mock_client() -> MockLLMClient:
    return MockLLMClient({
        "classification": _load_fixture("mock_classification_output.json"),
        "entity_extraction": _load_fixture("mock_entities_output.json"),
        "event_extraction": _load_fixture("mock_events_output.json"),
        "impact_analysis": _load_fixture("mock_impact_analysis_output.json"),
        "recommendation": _load_fixture("mock_recommendation_output.json"),
    })


def test_full_pipeline_produces_a_validated_intelligence_object():
    """10. Final intelligence object validates.

    This executes the real orchestrator function end-to-end: INGEST -> SIGNAL
    -> VALIDATE -> CLASSIFY -> ENTITY -> EVENT -> IMPACT -> RECOMMEND ->
    ASSEMBLE -> VALIDATE, using MockLLMClient for every LLM-backed stage."""
    client = _build_mock_client()

    io = run_pipeline(
        client,
        signal_id="sig_eia_battery_storage_00000001",
        intelligence_id="intel_eia_battery_storage_00000001",
        retrieved_at="2026-09-03T19:32:00Z",
        metadata_created_at="2026-09-03T19:33:00Z",
    )

    validator = get_validator_for("intelligence-object.schema.json")
    errors = list(validator.iter_errors(io))
    assert errors == [], [e.message for e in errors]

    assert io["intelligence_id"] == "intel_eia_battery_storage_00000001"
    assert io["signal"]["signal_id"] == "sig_eia_battery_storage_00000001"
    assert len(io["entities"]) == 5
    assert len(io["events"]) == 1
    assert io["impact_analysis"]["impact_id"] == "impact_bellefield_00000001"
    assert io["recommendations"]["recommendations"][0]["recommendation_id"] == "rec_bellefield_00000001"
    assert io["audit"]["validation_passed"] is True
    assert io["audit"]["human_review_required"] is True, (
        "mocked LLM output must be flagged for human review, not presented as final"
    )


def test_internal_id_references_are_consistent():
    """11. Internal IDs/reference links are consistent -- no dangling IDs."""
    client = _build_mock_client()
    io = run_pipeline(
        client,
        signal_id="sig_eia_battery_storage_00000001",
        intelligence_id="intel_eia_battery_storage_00000001",
        retrieved_at="2026-09-03T19:32:00Z",
        metadata_created_at="2026-09-03T19:33:00Z",
    )

    signal_id = io["signal"]["signal_id"]
    entity_ids = {e["entity_id"] for e in io["entities"]}
    event_ids = {ev["event_id"] for ev in io["events"]}
    impact_id = io["impact_analysis"]["impact_id"]

    # event -> signal
    for event in io["events"]:
        assert signal_id in event.get("source_signal_ids", [])
        # event -> entities
        for referenced_entity in event.get("entities", []):
            assert referenced_entity in entity_ids, f"dangling entity reference: {referenced_entity}"

    # impact -> signal, event, entities
    assert signal_id in io["impact_analysis"].get("supporting_signal_ids", [])
    for referenced_event in io["impact_analysis"].get("supporting_event_ids", []):
        assert referenced_event in event_ids, f"dangling event reference: {referenced_event}"
    for referenced_entity in io["impact_analysis"].get("entity_ids", []):
        assert referenced_entity in entity_ids, f"dangling entity reference: {referenced_entity}"

    # recommendation -> impact
    for rec in io["recommendations"]["recommendations"]:
        assert impact_id in rec.get("supporting_impact_ids", []), "recommendation not linked to impact_id"


def test_pipeline_fails_explicitly_on_invalid_stage_output():
    """7A. Invalid stage output: pipeline fails + explicit validation error
    + no silently repaired output."""
    import pytest
    from app.stages.schema_output import StageOutputInvalid

    client = _build_mock_client()
    bad_classification = json.loads(_load_fixture("mock_classification_output.json"))
    bad_classification["business_impact"] = "extremely high"  # invalid enum value
    client.register("classification", json.dumps(bad_classification))

    with pytest.raises(StageOutputInvalid):
        run_pipeline(
            client,
            signal_id="sig_eia_battery_storage_00000001",
            intelligence_id="intel_eia_battery_storage_00000001",
            retrieved_at="2026-09-03T19:32:00Z",
            metadata_created_at="2026-09-03T19:33:00Z",
        )


def test_pipeline_fails_on_missing_required_stage_output():
    """7B. Missing required stage output: simulate a stage returning
    incomplete output (an entity missing its required 'confidence' field)
    -> pipeline must fail, not proceed with a partially-formed entity."""
    import pytest
    from app.stages.schema_output import StageOutputInvalid

    client = _build_mock_client()
    incomplete_entities = json.loads(_load_fixture("mock_entities_output.json"))
    del incomplete_entities[0]["confidence"]  # required field removed
    client.register("entity_extraction", json.dumps(incomplete_entities))

    with pytest.raises(StageOutputInvalid):
        run_pipeline(
            client,
            signal_id="sig_eia_battery_storage_00000001",
            intelligence_id="intel_eia_battery_storage_00000001",
            retrieved_at="2026-09-03T19:32:00Z",
            metadata_created_at="2026-09-03T19:33:00Z",
        )


def test_final_object_validation_failure_is_not_silently_accepted():
    """7C. Final object validation failure: force the assembled
    intelligence object to become invalid by having a stage return a
    schema-valid-in-isolation impact analysis whose sector value is not
    one of the eight canonical sectors, at the point where it is embedded
    into the final object -- validation_passed must never be reported as
    true if the object is actually invalid; the pipeline must raise
    instead of returning a broken object with a false 'success' flag."""
    import pytest
    from app.stages.schema_output import StageOutputInvalid

    client = _build_mock_client()
    bad_impact = json.loads(_load_fixture("mock_impact_analysis_output.json"))
    bad_impact["sector"] = "solar"  # invalid: subsector-level value, not a sector
    client.register("impact_analysis", json.dumps(bad_impact))

    with pytest.raises(StageOutputInvalid):
        run_pipeline(
            client,
            signal_id="sig_eia_battery_storage_00000001",
            intelligence_id="intel_eia_battery_storage_00000001",
            retrieved_at="2026-09-03T19:32:00Z",
            metadata_created_at="2026-09-03T19:33:00Z",
        )


def test_final_assembled_object_validation_call_rejects_invalid_object_directly():
    """7C (precise form): directly exercises the exact validation call
    run_pipeline() makes at its final ASSEMBLE->VALIDATE step
    (get_validator_for("intelligence-object.schema.json").iter_errors(...))
    against a deliberately-broken intelligence object -- one whose
    individual pieces would each be valid alone, but whose 'audit' object
    is missing required sub-fields only visible once assembled. Proves
    validation_passed is never something the system could report as true
    for an object that is actually invalid."""
    broken_object = {
        "intelligence_id": "intel_x",
        "version": "0.1.0",
        "signal": {
            "signal_id": "sig_1",
            "source": {"platform": "government_release", "url": "https://example.com/a"},
            "content": {"title": "t", "body": "b"},
            "metadata": {}, "timestamps": {}, "status": {},
        },
        "classification": {"primary_category": "market", "confidence": 0.8, "business_impact": "high"},
        "audit": {
            "executed_agents": ["ingestion"],
            # execution_order and validation_passed deliberately omitted.
        },
    }

    validator = get_validator_for("intelligence-object.schema.json")
    errors = list(validator.iter_errors(broken_object))
    assert errors, "a broken final object must be rejected, never silently accepted"
    assert any("execution_order" in e.message or "validation_passed" in e.message for e in errors)

