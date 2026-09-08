"""Minimal Signalcore orchestrator (Task 18).

Plain Python, explicit sequencing -- no LangChain/LangGraph/CrewAI/AutoGen
or any other agent framework, per Task 18's explicit instruction. Executes:

    INGEST -> SIGNAL -> VALIDATE -> CLASSIFY -> ENTITY -> EVENT
    -> IMPACT -> RECOMMEND -> ASSEMBLE -> VALIDATE

Each stage is a plain function call; there is no hidden control flow. This
is intentionally "boring" (Rule 10) -- the goal is proving the pipeline
shape works, not building a general execution engine.
"""

from typing import Any, Dict

from app.ingestion.eia_today_in_energy_adapter import get_normalized_source_item_from_fixture
from app.ingestion.signal_builder import create_candidate_signal
from app.stages.classification import classify_signal
from app.stages.entity_extraction import extract_entities
from app.stages.event_extraction import extract_events
from app.stages.impact_analysis import analyze_impact
from app.stages.recommendation import generate_recommendation
from app.stages.schema_output import StageOutputInvalid
from validator.schema_registry import get_validator_for

PIPELINE_VERSION = "0.1.0"
ORCHESTRATOR_VERSION = "0.1.0"


def run_pipeline(
    llm_client,
    *,
    signal_id: str,
    intelligence_id: str,
    retrieved_at: str,
    metadata_created_at: str,
) -> Dict[str, Any]:
    """Execute the full pipeline for the one hard-coded EIA source used in
    this task's vertical slice, using the given llm_client (real or mock)
    for every LLM-backed stage.

    Returns the final, validated intelligence object. Raises
    StageOutputInvalid (or a jsonschema exception, if raised directly by a
    stage) if any stage's output fails validation -- there is no silent
    repair path.
    """
    executed_agents = []
    execution_order = []

    # INGEST
    normalized = get_normalized_source_item_from_fixture(retrieved_at=retrieved_at)
    executed_agents.append("ingestion")
    execution_order.append("ingestion")

    # SIGNAL (deterministic, no LLM call)
    candidate_signal = create_candidate_signal(
        normalized,
        signal_id=signal_id,
        sector="energy_storage",
        geography={"region": "united_states", "country": "US"},
        tags=["battery_storage", "capacity", "solar"],
    )
    executed_agents.append("signal_builder")
    execution_order.append("signal_builder")

    # VALIDATE (reuses the existing registry-backed validator; no new validator)
    signal_validator = get_validator_for("signal.schema.json")
    signal_errors = list(signal_validator.iter_errors(candidate_signal))
    if signal_errors:
        raise StageOutputInvalid("signal_validation", "signal.schema.json", signal_errors)
    candidate_signal["status"]["validated"] = True
    executed_agents.append("signal_validation")
    execution_order.append("signal_validation")

    # CLASSIFY
    classification = classify_signal(candidate_signal, llm_client)
    executed_agents.append("classification")
    execution_order.append("classification")

    # ENTITY
    entities = extract_entities(candidate_signal, llm_client)
    executed_agents.append("entity_extraction")
    execution_order.append("entity_extraction")

    # EVENT
    events = extract_events(candidate_signal, entities, llm_client)
    executed_agents.append("event_extraction")
    execution_order.append("event_extraction")

    # IMPACT
    impact = analyze_impact(candidate_signal, classification, entities, events, llm_client)
    executed_agents.append("impact_analysis")
    execution_order.append("impact_analysis")

    # RECOMMEND
    recommendation = generate_recommendation(candidate_signal, classification, entities, events, impact, llm_client)
    executed_agents.append("recommendation")
    execution_order.append("recommendation")

    # ASSEMBLE
    intelligence_object = {
        "intelligence_id": intelligence_id,
        "version": "0.1.0",
        "signal": candidate_signal,
        "classification": classification,
        "entities": entities,
        "events": events,
        "impact_analysis": impact,
        "recommendations": recommendation,
        "metadata": {
            "status": "completed",
            "overall_confidence": impact.get("confidence", 0.5),
            "domain": "energy",
            "sector": "energy_storage",
            "geography": {"region": "united_states", "country": "US"},
            "created_at": metadata_created_at,
        },
        "audit": {
            "executed_agents": executed_agents,
            "execution_order": execution_order,
            "validation_passed": True,
            "human_review_required": True,
            "human_review_completed": False,
            "pipeline_version": PIPELINE_VERSION,
            "orchestrator_version": ORCHESTRATOR_VERSION,
        },
    }
    executed_agents.append("orchestrator_assembly")
    execution_order.append("orchestrator_assembly")
    intelligence_object["audit"]["executed_agents"] = executed_agents
    intelligence_object["audit"]["execution_order"] = execution_order

    # VALIDATE (final)
    io_validator = get_validator_for("intelligence-object.schema.json")
    io_errors = list(io_validator.iter_errors(intelligence_object))
    if io_errors:
        raise StageOutputInvalid("orchestrator_final_validation", "intelligence-object.schema.json", io_errors)

    return intelligence_object
