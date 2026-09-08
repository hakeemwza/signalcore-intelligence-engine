"""Multi-document schema registry for the schemas/ directory.

The repository's schemas cross-reference each other in two ways:

1. Whole-document $refs, e.g. classification.schema.json referencing
   "energy-entity.schema.json" directly (pre-existing, before this task).
2. Fragment $refs into a shared definitions document, e.g.
   "common-defs.schema.json#/$defs/geography" (introduced in this task).

Both forms need the same underlying mechanism: a mapping from each
schema's declared $id to its parsed contents, so a validator can resolve
a $ref by first locating the target document, then (for fragment refs)
descending into it via the JSON Pointer after the '#'.

This module builds that mapping once, using the `referencing` library
(the resolution engine jsonschema>=4.18 uses internally), and exposes a
`get_validator_for(schema_filename)` helper that returns a
Draft202012Validator wired to a Registry containing every schema in
schemas/. No schema content is modified by this module.
"""

import json
from pathlib import Path
from typing import Any, Dict

from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = REPO_ROOT / "schemas"


def load_all_schemas() -> Dict[str, Dict[str, Any]]:
    """Load every *.json file in schemas/ as {filename: parsed_dict}."""
    schemas = {}
    for path in sorted(SCHEMAS_DIR.glob("*.json")):
        with open(path, "r", encoding="utf-8") as f:
            schemas[path.name] = json.load(f)
    return schemas


def build_registry() -> Registry:
    """Build a referencing.Registry keyed by each schema's declared $id.

    Every schema in this repository declares "$id" as its own bare
    filename (e.g. "common-defs.schema.json"), which is exactly the
    string used on the other side of a $ref (e.g.
    "common-defs.schema.json#/$defs/geography"), so registering each
    schema under its own $id is sufficient for both whole-document and
    fragment references to resolve.
    """
    schemas = load_all_schemas()
    resources = []
    for filename, schema in schemas.items():
        schema_id = schema.get("$id", filename)
        resource = Resource.from_contents(schema, default_specification=DRAFT202012)
        resources.append((schema_id, resource))
    return Registry().with_resources(resources)


def get_schema(filename: str) -> Dict[str, Any]:
    """Load a single named schema file from schemas/."""
    with open(SCHEMAS_DIR / filename, "r", encoding="utf-8") as f:
        return json.load(f)


def get_validator_for(filename: str) -> Draft202012Validator:
    """Return a Draft202012Validator for the given schema filename, wired
    to a registry containing every schema in schemas/ so that both
    whole-document and fragment $refs resolve correctly.

    Passes Draft202012Validator.FORMAT_CHECKER so declared "format"
    constraints (e.g. "date-time", "uri") are actually enforced. Without
    this, jsonschema treats "format" as annotation-only and a malformed
    date or URL would silently pass validation despite the schema
    declaring a format for that field."""
    schema = get_schema(filename)
    registry = build_registry()
    return Draft202012Validator(
        schema,
        registry=registry,
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
