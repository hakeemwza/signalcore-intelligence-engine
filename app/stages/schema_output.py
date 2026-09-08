"""Shared LLM-output -> schema-validation pipeline used by every stage.

Enforces Rule 7 (LLM output must be schema-validated) and Rule 6/the
"FAIL EXPLICITLY" instruction in one place, so no individual stage can
accidentally skip validation or silently repair malformed output.
"""

import json
from typing import Any, Dict

from validator.schema_registry import get_validator_for


class StageOutputInvalid(Exception):
    """Raised when an LLM stage's output fails schema validation. Callers
    must not catch this and substitute a repaired/guessed value -- an
    invalid output means the stage failed, full stop."""

    def __init__(self, stage_name: str, schema_name: str, errors):
        self.stage_name = stage_name
        self.schema_name = schema_name
        self.errors = errors
        message = (
            f"Stage '{stage_name}' produced output that failed validation "
            f"against '{schema_name}': " + "; ".join(e.message for e in errors)
        )
        super().__init__(message)


def parse_and_validate(raw_json_text: str, schema_name: str, stage_name: str) -> Dict[str, Any]:
    """Parse raw_json_text as JSON and validate it against schema_name.

    Raises StageOutputInvalid (schema violation) or json.JSONDecodeError
    (not even valid JSON) rather than ever returning a partially-repaired
    or best-effort value."""
    instance = json.loads(raw_json_text)  # raises JSONDecodeError on malformed JSON, uncaught by design

    validator = get_validator_for(schema_name)
    errors = list(validator.iter_errors(instance))
    if errors:
        raise StageOutputInvalid(stage_name, schema_name, errors)

    return instance
