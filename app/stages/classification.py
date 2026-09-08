"""Classification stage.

Adapts prompts/signal-classification.md as a starting point, per Task 18's
instruction, but the schema -- not the prompt -- is authoritative: whatever
the model (or, here, the mock) returns must validate against
classification.schema.json or the stage fails explicitly.
"""

import json
from typing import Any, Dict

from app.stages.schema_output import parse_and_validate

STAGE_NAME = "classification"
SCHEMA_NAME = "classification.schema.json"

SYSTEM_PROMPT = """You are the Signalcore Classification Agent for the energy intelligence
platform. Given a canonical Signal, determine its multidimensional
classification: primary/secondary category, sector, subsector, technologies,
geography, event type (if determinable), business impact, and your
confidence. Do not invent facts not supported by the signal's content.
Respond with ONLY a single JSON object that validates against
classification.schema.json -- no prose, no markdown fences."""


def build_user_prompt(signal: Dict[str, Any]) -> str:
    return (
        "Classify the following Signal.\n\n"
        f"Title: {signal['content']['title']}\n"
        f"Body: {signal['content']['body']}\n"
        f"Source platform: {signal['source']['platform']}\n"
        f"Source URL: {signal['source']['url']}\n"
    )


def classify_signal(signal: Dict[str, Any], llm_client) -> Dict[str, Any]:
    """Run the classification stage. Returns a dict validated against
    classification.schema.json, or raises."""
    user_prompt = build_user_prompt(signal)
    raw_output = llm_client.complete(SYSTEM_PROMPT, user_prompt, stage_name=STAGE_NAME)
    return parse_and_validate(raw_output, SCHEMA_NAME, STAGE_NAME)
