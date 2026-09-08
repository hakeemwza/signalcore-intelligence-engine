"""Recommendation stage.

Consumes the impact analysis (plus signal/classification/entities/events for
context) and produces decision-support recommendations validating against
recommendation.schema.json, using the Task 17 category taxonomy and
traceable via supporting_impact_ids.
"""

from typing import Any, Dict, List

from app.stages.schema_output import parse_and_validate

STAGE_NAME = "recommendation"
SCHEMA_NAME = "recommendation.schema.json"

SYSTEM_PROMPT = """You are the Signalcore Recommendation Agent. Given an Impact Analysis (and
its supporting Signal/Classification/Entities/Events), produce concrete,
evidence-tied recommendations -- never generic advice such as "monitor the
situation" with no connection to the specific evidence. Every recommendation
must include supporting_impact_ids referencing the impact_id you were given.
Use category values from: strategic, financial, operational, regulatory,
market, infrastructure, competitive, research. Respond with ONLY a single
JSON object validating against recommendation.schema.json -- no prose, no
markdown fences."""


def build_user_prompt(
    signal: Dict[str, Any],
    classification: Dict[str, Any],
    entities: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    impact_analysis: Dict[str, Any],
) -> str:
    entity_summary = "\n".join(f"- {e['entity_id']}: {e['name']}" for e in entities) or "(none extracted)"
    event_summary = "\n".join(f"- {ev['event_id']}: {ev['event_type']}" for ev in events) or "(none extracted)"
    return (
        f"impact_id: {impact_analysis['impact_id']}\n"
        f"Signal title: {signal['content']['title']}\n"
        f"Classification primary_category: {classification.get('primary_category')}\n"
        f"Classification sector: {classification.get('sector')}\n\n"
        f"Entities:\n{entity_summary}\n\nEvents:\n{event_summary}\n\n"
        f"Impact strategic_implication: {impact_analysis.get('strategic_implication')}\n"
        f"Impact risks: {impact_analysis.get('risks')}\n"
        f"Impact opportunities: {impact_analysis.get('opportunities')}\n"
        f"Impact confidence: {impact_analysis.get('confidence')}\n"
    )


def generate_recommendation(
    signal: Dict[str, Any],
    classification: Dict[str, Any],
    entities: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    impact_analysis: Dict[str, Any],
    llm_client,
) -> Dict[str, Any]:
    """Run the recommendation stage. Returns a dict validated against
    recommendation.schema.json, or raises.

    Takes classification/entities/events (in addition to signal and
    impact_analysis) so the LLM is actually given the context the
    SYSTEM_PROMPT tells it is available -- a Task 19/20 finding: the
    prior signature only accepted (signal, impact_analysis, llm_client),
    despite the prompt's own text claiming Classification/Entities/Events
    context was provided. This does not change recommendation.schema.json
    or add any new field -- it only corrects what context is fed to the
    existing LLM call before it produces schema-conformant output."""
    user_prompt = build_user_prompt(signal, classification, entities, events, impact_analysis)
    raw_output = llm_client.complete(SYSTEM_PROMPT, user_prompt, stage_name=STAGE_NAME)
    validated = parse_and_validate(raw_output, SCHEMA_NAME, STAGE_NAME)

    for rec in validated.get("recommendations", []):
        impact_ids = rec.get("supporting_impact_ids", [])
        if impact_analysis["impact_id"] not in impact_ids:
            raise ValueError(
                f"Stage '{STAGE_NAME}' produced a recommendation not linked via "
                f"supporting_impact_ids to impact_id '{impact_analysis['impact_id']}'."
            )
    return validated
