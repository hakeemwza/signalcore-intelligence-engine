"""Event extraction stage.

Identifies the concrete event(s) represented by a Signal, referencing
already-extracted entity IDs rather than embedding duplicate entity objects.
Each event must validate against energy-event.schema.json and must carry
source_signal_ids linking back to the originating Signal.
"""

import json
from typing import Any, Dict, List

from app.stages.schema_output import parse_and_validate

STAGE_NAME = "event_extraction"
SCHEMA_NAME = "energy-event.schema.json"

SYSTEM_PROMPT = """You are the Signalcore Event Extraction Agent. Given a Signal and a list of
already-resolved entity_ids, identify the concrete event(s) it represents
(e.g. project_announcement, capacity_addition, facility_expansion,
acquisition, investment, contract_award, regulatory_change,
technology_breakthrough, etc.). Reference entities by their given entity_id
strings only -- never embed a full entity object. Every event must include
source_signal_ids containing the given signal_id. Do not invent event types
not supported by the source text. Respond with ONLY a JSON array of
objects, each validating individually against energy-event.schema.json --
no prose, no markdown fences."""


def build_user_prompt(signal: Dict[str, Any], entities: List[Dict[str, Any]]) -> str:
    entity_summary = "\n".join(f"- {e['entity_id']}: {e['name']} ({e['entity_type']})" for e in entities)
    return (
        "Extract event(s) from the following Signal, referencing entities by ID only.\n\n"
        f"signal_id: {signal['signal_id']}\n"
        f"Title: {signal['content']['title']}\n"
        f"Body: {signal['content']['body']}\n\n"
        f"Available entity_ids:\n{entity_summary}\n"
    )


def extract_events(
    signal: Dict[str, Any], entities: List[Dict[str, Any]], llm_client
) -> List[Dict[str, Any]]:
    """Run the event extraction stage. Returns a list of dicts, each
    individually validated against energy-event.schema.json, or raises."""
    user_prompt = build_user_prompt(signal, entities)
    raw_output = llm_client.complete(SYSTEM_PROMPT, user_prompt, stage_name=STAGE_NAME)

    raw_list = json.loads(raw_output)
    if not isinstance(raw_list, list):
        raise ValueError(f"Stage '{STAGE_NAME}' expected a JSON array, got {type(raw_list).__name__}")

    validated_events = []
    known_entity_ids = {e["entity_id"] for e in entities}
    for item in raw_list:
        validated = parse_and_validate(json.dumps(item), SCHEMA_NAME, STAGE_NAME)
        for referenced_id in validated.get("entities", []):
            if referenced_id not in known_entity_ids:
                raise ValueError(
                    f"Stage '{STAGE_NAME}' referenced unknown entity_id "
                    f"'{referenced_id}' not among the entities extracted this run."
                )
        validated_events.append(validated)
    return validated_events
