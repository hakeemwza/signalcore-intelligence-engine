# signalcore-intelligence-engine

Signal Intelligence is the discipline of transforming distributed, unstructured, and continuously evolving information into structured, explainable, and actionable business intelligence.

It combines signal acquisition, knowledge representation, machine reasoning, statistical analysis, and human-centered decision support to reveal patterns, predict outcomes, and enable faster, more informed strategic decisions.

The platform’s purpose is not to collect data, but to convert information into operational advantage.

## Signal Schema Validation

A minimal validation harness exists for `schemas/signal.schema.json` (JSON Schema Draft 2020-12), using the `jsonschema` library. It does not perform ingestion, does not call any LLM, and does not modify the schema.

**Install dependencies:**

```bash
pip install -r requirements.txt
```

**Run the tests:**

```bash
pytest -q
```

**Run the validator directly (prints validation results for both fixtures):**

```bash
python -m validator.signal_validator
```

Fixtures used by the tests live in `fixtures/`:
- `fixtures/valid_signal.json` — a Signal instance that satisfies `schemas/signal.schema.json`.
- `fixtures/invalid_signal.json` — a Signal instance that violates it (missing required fields, wrong field types).

