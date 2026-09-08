"""Impact analysis stage.

Consumes the validated signal, classification, entities, and events, and
produces an impact assessment validating against impact-analysis.schema.json.
Confidence and impact magnitude are explicitly kept independent (Rule 9) --
this stage does not derive one from the other.
"""

from typing import Any, Dict, List

from app.stages.schema_output import parse_and_validate

STAGE_NAME = "impact_analysis"
SCHEMA_NAME = "impact-analysis.schema.json"

SYSTEM_PROMPT = """You are the Signalcore Impact Analysis Agent. Given a validated Signal, its
Classification, extracted Entities, and extracted Events, assess impact
across the dimensions that are genuinely supported by the evidence
(strategic, financial, operational, regulatory, market, infrastructure,
competitive) -- do not force every dimension if the evidence does not
support it. For each populated dimension, give a magnitude, direction, and
reasoning. Confidence measures your certainty in this assessment, NOT the
size of the impact -- a high-magnitude finding can carry only moderate
confidence, and you must reflect that honestly rather than making
confidence track magnitude. Reference entities and events by ID only.
Respond with ONLY a single JSON object validating against
impact-analysis.schema.json -- no prose, no markdown fences."""


def build_user_prompt(
    signal: Dict[str, Any],
    classification: Dict[str, Any],
    entities: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
) -> str:
    entity_summary = "\n".join(f"- {e['entity_id']}: {e['name']}" for e in entities)
    event_summary = "\n".join(f"- {ev['event_id']}: {ev['event_type']}" for ev in events)
    return (
        f"signal_id: {signal['signal_id']}\n"
        f"Title: {signal['content']['title']}\n"
        f"Body: {signal['content']['body']}\n\n"
        f"Classification primary_category: {classification.get('primary_category')}\n"
        f"Classification business_impact: {classification.get('business_impact')}\n\n"
        f"Entities:\n{entity_summary}\n\nEvents:\n{event_summary}\n"
    )


def analyze_impact(
    signal: Dict[str, Any],
    classification: Dict[str, Any],
    entities: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    llm_client,
) -> Dict[str, Any]:
    """Run the impact analysis stage. Returns a dict validated against
    impact-analysis.schema.json, or raises."""
    user_prompt = build_user_prompt(signal, classification, entities, events)
    raw_output = llm_client.complete(SYSTEM_PROMPT, user_prompt, stage_name=STAGE_NAME)
    return parse_and_validate(raw_output, SCHEMA_NAME, STAGE_NAME)
