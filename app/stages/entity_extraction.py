"""Entity extraction stage.

Identifies real-world entities (companies, projects, facilities, grid
operators, government bodies, etc.) mentioned in a Signal. Each entity must
validate against energy-entity.schema.json. Entities are not persisted to a
database in this task -- they exist only within the resulting intelligence
object, per Task 18's explicit scope.
"""

from typing import Any, Dict, List

from app.stages.schema_output import parse_and_validate

STAGE_NAME = "entity_extraction"
SCHEMA_NAME = "energy-entity.schema.json"

SYSTEM_PROMPT = """You are the Signalcore Entity Resolution Agent. Given a Signal, identify the
real-world energy entities it explicitly names (companies, utilities,
developers, operators, governments, regulators, investors, suppliers,
manufacturers, EPCs, projects, assets, facilities, technologies, markets,
grids, or research institutions). Assign each a stable entity_id unique
within this response. Do not invent entities not named in the source text.
Respond with ONLY a JSON array of objects, each validating individually
against energy-entity.schema.json -- no prose, no markdown fences."""


def build_user_prompt(signal: Dict[str, Any]) -> str:
    return (
        "Extract entities from the following Signal.\n\n"
        f"Title: {signal['content']['title']}\n"
        f"Body: {signal['content']['body']}\n"
    )


def extract_entities(signal: Dict[str, Any], llm_client) -> List[Dict[str, Any]]:
    """Run the entity extraction stage. Returns a list of dicts, each
    individually validated against energy-entity.schema.json, or raises."""
    user_prompt = build_user_prompt(signal)
    raw_output = llm_client.complete(SYSTEM_PROMPT, user_prompt, stage_name=STAGE_NAME)

    import json

    raw_list = json.loads(raw_output)
    if not isinstance(raw_list, list):
        raise ValueError(f"Stage '{STAGE_NAME}' expected a JSON array, got {type(raw_list).__name__}")

    validated_entities = []
    for item in raw_list:
        import json as _json

        validated_entities.append(parse_and_validate(_json.dumps(item), SCHEMA_NAME, STAGE_NAME))
    return validated_entities
