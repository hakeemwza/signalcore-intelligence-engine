"""Minimal JSON Schema (Draft 2020-12) validator for Signal instances.

This module loads the existing schemas/signal.schema.json exactly as it is
on disk and validates a given Signal instance (a Python dict) against it.
It does not modify the schema, does not add fields to it, and does not
perform any ingestion, LLM calls, or agent logic.
"""

import json
from pathlib import Path
from typing import Any, Dict, List

from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parent.parent
SIGNAL_SCHEMA_PATH = REPO_ROOT / "schemas" / "signal.schema.json"


def load_signal_schema() -> Dict[str, Any]:
    """Load schemas/signal.schema.json from disk, unmodified."""
    with open(SIGNAL_SCHEMA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_validator() -> Draft202012Validator:
    """Build a Draft 2020-12 validator instance for the Signal schema.

    signal.schema.json now contains external $refs (into common-defs.schema.json
    and energy-event.schema.json), so resolution is delegated to the shared
    multi-document registry in validator/schema_registry.py rather than being
    built standalone. The public interface of this module is unchanged.
    """
    from validator.schema_registry import get_validator_for
    return get_validator_for("signal.schema.json")


def validate_signal(instance: Dict[str, Any]) -> List[str]:
    """Validate a Signal instance against schemas/signal.schema.json.

    Returns a list of human-readable error strings, one per violation,
    including the JSON path where the violation occurred. An empty list
    means the instance is valid. This function never raises on a failed
    validation; it reports errors instead.
    """
    validator = get_validator()
    errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.path))
    messages = []
    for error in errors:
        path = "/".join(str(p) for p in error.path) or "<root>"
        messages.append(f"{path}: {error.message}")
    return messages


def is_valid_signal(instance: Dict[str, Any]) -> bool:
    """Return True if the instance validates cleanly against the schema."""
    return len(validate_signal(instance)) == 0


if __name__ == "__main__":
    fixtures_dir = REPO_ROOT / "fixtures"
    for name in ("valid_signal.json", "invalid_signal.json"):
        path = fixtures_dir / name
        with open(path, "r", encoding="utf-8") as f:
            instance = json.load(f)
        errors = validate_signal(instance)
        print(f"--- {name} ---")
        if errors:
            print(f"INVALID ({len(errors)} error(s)):")
            for msg in errors:
                print(f"  - {msg}")
        else:
            print("VALID")
        print()
