"""Tests for schemas/competitor.schema.json (Task 9).

Uses the registry-backed validator (validator/schema_registry.get_validator_for),
since competitor.schema.json now contains external $refs into common-defs.schema.json.
"""

import copy

from validator.schema_registry import get_validator_for, get_schema


def _valid_competitive_intelligence():
    return {
        "competitors": [
            {
                "entity_id": "ent_company_00000002",
                "name": "Example Rival Developer",
                "sector": "renewables",
                "geography": {"region": "united_states", "country": "US"},
                "capacity": {"value": 1200, "unit": "MW"},
                "capital_expenditure": {"value": 300000000, "currency": "USD"},
                "technology_exposure": ["photovoltaic", "battery_storage"],
                "project_pipeline": ["ent_project_00000002"],
                "recent_event_ids": ["evt_investment_00000002"],
            }
        ],
        "market_position": "challenger",
        "competitive_strengths": ["Large project pipeline"],
        "supporting_signal_ids": ["sig_00000002"],
        "confidence": 0.72,
    }


def test_valid_competitive_intelligence_passes():
    """A valid, fully-formed competitive intelligence instance passes."""
    validator = get_validator_for("competitor.schema.json")
    errors = list(validator.iter_errors(_valid_competitive_intelligence()))
    assert errors == [], [e.message for e in errors]


def test_minimal_valid_instance_passes():
    """Only the genuinely required top-level fields are needed."""
    validator = get_validator_for("competitor.schema.json")
    instance = {
        "competitors": [{"name": "Example Rival"}],
        "market_position": "unknown",
        "confidence": 0.3,
    }
    errors = list(validator.iter_errors(instance))
    assert errors == [], [e.message for e in errors]


def test_invalid_sector_fails():
    """'solar' is a real value elsewhere (a subsector), proving the
    sector/subsector distinction is genuinely enforced here too."""
    validator = get_validator_for("competitor.schema.json")
    instance = _valid_competitive_intelligence()
    instance["competitors"][0]["sector"] = "solar"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a subsector-level value in 'sector'"


def test_invalid_geography_fails():
    validator = get_validator_for("competitor.schema.json")
    instance = _valid_competitive_intelligence()
    instance["competitors"][0]["geography"] = {"region": "atlantis"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an unknown geography.region"


def test_invalid_capacity_unit_fails():
    validator = get_validator_for("competitor.schema.json")
    instance = _valid_competitive_intelligence()
    instance["competitors"][0]["capacity"] = {"value": 1200, "unit": "megawatts"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a non-enum quantity unit"


def test_invalid_capital_expenditure_currency_fails():
    validator = get_validator_for("competitor.schema.json")
    instance = _valid_competitive_intelligence()
    instance["competitors"][0]["capital_expenditure"] = {"value": 300000000, "currency": "US Dollars"}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for a non-ISO currency value"


def test_missing_required_fields_fails():
    validator = get_validator_for("competitor.schema.json")
    instance = {"competitors": [{"name": "Example Rival"}]}
    errors = list(validator.iter_errors(instance))
    assert errors, "expected validation errors for missing required fields"
    missing = {"market_position", "confidence"}
    reported = set()
    for e in errors:
        if e.validator == "required":
            for field in missing:
                if field in e.message:
                    reported.add(field)
    assert reported == missing, f"expected both required fields flagged, got: {reported}"


def test_removed_saas_fields_no_longer_declared():
    """The SaaS/software-competitive-intel residue (feature comparison,
    vendor switching, pricing mentions, customer sentiment) has been
    removed from the schema's declared properties."""
    schema = get_schema("competitor.schema.json")
    for field in ("feature_comparisons", "switching_indicators", "switching_reasons",
                  "pricing_mentions", "customer_sentiment"):
        assert field not in schema["properties"], f"'{field}' should have been removed"
    competitor_item_props = schema["properties"]["competitors"]["items"]["properties"]
    for field in ("product", "industry"):
        assert field not in competitor_item_props, f"'{field}' should have been removed"


def test_additional_properties_are_rejected():
    """Strictness decision, consistent with Entity (Task 7) and Event
    (Task 8): this is a controlled, agent-produced structured output, not
    raw/open data, so undeclared fields should be rejected -- both at the
    top level and within each competitor item."""
    validator = get_validator_for("competitor.schema.json")

    instance = _valid_competitive_intelligence()
    instance["some_unexpected_field"] = "nope"
    errors = list(validator.iter_errors(instance))
    assert errors, "expected a validation error for an undeclared top-level property"

    instance2 = _valid_competitive_intelligence()
    instance2["competitors"][0]["some_unexpected_field"] = "nope"
    errors2 = list(validator.iter_errors(instance2))
    assert errors2, "expected a validation error for an undeclared competitor-item property"
