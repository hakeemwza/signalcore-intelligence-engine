"""Unit tests for app.stages (Task 18).

Every test here uses MockLLMClient with a pre-registered, deterministic
response -- NONE of these exercise a real LLM call. This is explicitly a
MOCKED execution path (see Task 18 report). The registered mock responses
are grounded in the real EIA article content (fixtures/mock_*_output.json),
not arbitrary placeholder text.
"""

import json
from pathlib import Path

import pytest

from app.stages.classification import classify_signal
from app.stages.entity_extraction import extract_entities
from app.stages.event_extraction import extract_events
from app.stages.impact_analysis import analyze_impact
from app.stages.llm_client import MockLLMClient, LLMCallError
from app.stages.recommendation import generate_recommendation
from app.stages.schema_output import StageOutputInvalid

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def _load_fixture(name: str):
    with open(FIXTURES_DIR / name, "r", encoding="utf-8") as f:
        return f.read()


def _load_json_fixture(name: str):
    return json.loads(_load_fixture(name))


SIGNAL = {
    "signal_id": "sig_eia_battery_storage_00000001",
    "source": {"platform": "government_release", "url": "https://www.eia.gov/todayinenergy/detail.php?id=67925"},
    "content": {
        "title": "Battery storage capacity averaged 70% growth over the last three years",
        "body": "Utility-scale battery storage capacity ... Bellefield Solar and Energy Storage Farm ...",
    },
    "metadata": {}, "timestamps": {}, "status": {},
}


def test_classification_output_validates():
    """5. Classification output validates."""
    client = MockLLMClient({"classification": _load_fixture("mock_classification_output.json")})
    result = classify_signal(SIGNAL, client)
    assert result["primary_category"] == "market"
    assert result["sector"] == "energy_storage"


def test_entity_output_validates():
    """6. Entity output validates."""
    client = MockLLMClient({"entity_extraction": _load_fixture("mock_entities_output.json")})
    entities = extract_entities(SIGNAL, client)
    assert len(entities) == 5
    assert {e["entity_id"] for e in entities} == {
        "ent_eia_00000001", "ent_bellefield_00000001", "ent_manatee_00000001",
        "ent_gemini_00000001", "ent_caiso_00000001",
    }


def test_event_output_validates():
    """7. Event output validates."""
    entities = _load_json_fixture("mock_entities_output.json")
    client = MockLLMClient({"event_extraction": _load_fixture("mock_events_output.json")})
    events = extract_events(SIGNAL, entities, client)
    assert len(events) == 1
    assert events[0]["event_type"] == "facility_expansion"
    assert set(events[0]["entities"]).issubset({e["entity_id"] for e in entities})


def test_event_extraction_rejects_unknown_entity_reference():
    """Additional invariant: an event referencing an entity_id not present
    among this run's extracted entities must be rejected (no dangling
    references, Rule 5)."""
    entities = _load_json_fixture("mock_entities_output.json")
    bad_event = _load_json_fixture("mock_events_output.json")
    bad_event[0]["entities"] = ["ent_does_not_exist"]
    client = MockLLMClient({"event_extraction": json.dumps(bad_event)})
    with pytest.raises(ValueError):
        extract_events(SIGNAL, entities, client)


def test_impact_analysis_validates():
    """8. Impact analysis validates."""
    classification = _load_json_fixture("mock_classification_output.json")
    entities = _load_json_fixture("mock_entities_output.json")
    events = _load_json_fixture("mock_events_output.json")
    client = MockLLMClient({"impact_analysis": _load_fixture("mock_impact_analysis_output.json")})
    impact = analyze_impact(SIGNAL, classification, entities, events, client)
    assert impact["impact_id"] == "impact_bellefield_00000001"
    assert impact["infrastructure_impact"]["magnitude"] == "high"
    assert impact["confidence"] == 0.65  # deliberately NOT equal to the "high" magnitude -- Rule 9


def test_recommendation_validates():
    """9. Recommendation validates."""
    classification = _load_json_fixture("mock_classification_output.json")
    entities = _load_json_fixture("mock_entities_output.json")
    events = _load_json_fixture("mock_events_output.json")
    impact = _load_json_fixture("mock_impact_analysis_output.json")
    client = MockLLMClient({"recommendation": _load_fixture("mock_recommendation_output.json")})
    recommendation = generate_recommendation(SIGNAL, classification, entities, events, impact, client)
    assert recommendation["recommendations"][0]["category"] == "infrastructure"
    assert impact["impact_id"] in recommendation["recommendations"][0]["supporting_impact_ids"]


def test_recommendation_stage_receives_classification_entities_and_events():
    """Task 20 section 12 finding: generate_recommendation() previously
    only received (signal, impact_analysis), despite its own SYSTEM_PROMPT
    claiming Classification/Entities/Events context was provided. This
    proves the corrected signature actually threads that context into the
    constructed prompt, not just accepts it silently."""
    from app.stages.recommendation import build_user_prompt

    classification = _load_json_fixture("mock_classification_output.json")
    entities = _load_json_fixture("mock_entities_output.json")
    events = _load_json_fixture("mock_events_output.json")
    impact = _load_json_fixture("mock_impact_analysis_output.json")

    prompt = build_user_prompt(SIGNAL, classification, entities, events, impact)

    assert classification["primary_category"] in prompt
    for entity in entities:
        assert entity["entity_id"] in prompt
    for event in events:
        assert event["event_id"] in prompt
        assert event["event_type"] in prompt


def test_invalid_llm_output_is_rejected_rather_than_silently_accepted():
    """12. Invalid LLM output is rejected rather than silently accepted."""
    bad_classification = _load_json_fixture("mock_classification_output.json")
    bad_classification["sector"] = "solar"  # invalid: subsector-level value, not a sector
    client = MockLLMClient({"classification": json.dumps(bad_classification)})
    with pytest.raises(StageOutputInvalid):
        classify_signal(SIGNAL, client)


def test_mock_client_raises_for_unregistered_stage():
    """A MockLLMClient with no registered response for a stage must raise,
    not return an empty/placeholder success."""
    client = MockLLMClient({})
    with pytest.raises(LLMCallError):
        classify_signal(SIGNAL, client)


def test_anthropic_client_missing_credentials_behavior():
    """Task 19 section 10: verify AnthropicLLMClient's real, code-level
    behavior without fabricating a real LLM execution.

    No LLM_API_KEY is set in this environment (confirmed: os.environ does
    not contain it here), so this exercises the REAL client-initialization
    and missing-key code path -- it does not call the network. This is
    'LLM PATH CODE-VERIFIED BUT NOT EXECUTED', not 'REAL LLM EXECUTED'."""
    import os

    from app.stages.llm_client import AnthropicLLMClient

    assert "LLM_API_KEY" not in os.environ, (
        "this test asserts the missing-credentials path; if LLM_API_KEY is "
        "actually set, see test_anthropic_client_real_execution_if_credentials_available"
    )

    client = AnthropicLLMClient()
    with pytest.raises(LLMCallError, match="No credentials found"):
        client.complete("system prompt", "user prompt", stage_name="classification")


def test_anthropic_client_real_execution_if_credentials_available():
    """If LLM_API_KEY IS set in the environment, this attempts ONE real
    call. Otherwise it explicitly skips with the reason, rather than
    fabricating either outcome. This test intentionally does not run in
    this authoring session (no credentials configured here)."""
    import os

    import pytest as _pytest

    from app.stages.llm_client import AnthropicLLMClient

    if "LLM_API_KEY" not in os.environ:
        _pytest.skip("LLM_API_KEY not set in this environment -- real LLM execution not attempted")
        return

    client = AnthropicLLMClient()
    result = client.complete(
        "Respond with only the JSON object: {\"ok\": true}",
        "Confirm you can respond with structured JSON.",
        stage_name="smoke_test",
    )
    assert result
