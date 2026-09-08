"""No separate Python model classes are introduced in this task.

The JSON Schemas in schemas/ already serve as the canonical data contracts
(per Rule 1: "Schemas are contracts"); every stage in app/stages/ and
app/ingestion/ works directly with plain dicts validated against those
schemas via validator/schema_registry.py. Adding a parallel set of Python
model classes here would be an unnecessary abstraction layer for this
minimal vertical slice.
"""
