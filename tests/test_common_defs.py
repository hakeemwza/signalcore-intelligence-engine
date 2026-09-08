import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = REPO_ROOT / "schemas"


def _load(name: str):
    with open(SCHEMAS_DIR / name, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def common_defs():
    return _load("common-defs.schema.json")


def test_common_defs_is_valid_draft_2020_12_schema(common_defs):
    """The schema itself must be a structurally valid Draft 2020-12 schema."""
    # Raises jsonschema.exceptions.SchemaError if invalid; no exception == valid.
    Draft202012Validator.check_schema(common_defs)


def test_sector_matches_energy_taxonomy_exactly(common_defs):
    """common-defs sector enum must equal energy-taxonomy.json's sectors list,
    in the same values, with no additions and no omissions."""
    taxonomy = _load("energy-taxonomy.json")
    taxonomy_sectors = taxonomy["properties"]["sectors"]["items"]["enum"]
    common_defs_sectors = common_defs["$defs"]["sector"]["enum"]
    assert set(common_defs_sectors) == set(taxonomy_sectors)
    assert len(common_defs_sectors) == len(taxonomy_sectors)


@pytest.mark.parametrize(
    "geography_instance",
    [
        {"region": "united_states", "country": "US"},
        {"region": "europe"},
        {"region": "united_kingdom", "country": "GB"},
        {"region": "china", "country": "CN"},
        {"region": "india", "country": "IN"},
        {"region": "middle_east"},
        {"region": "africa"},
    ],
    ids=[
        "united_states",
        "europe",
        "united_kingdom",
        "china",
        "india",
        "middle_east",
        "africa",
    ],
)
def test_geography_accepts_each_mvp_market(common_defs, geography_instance):
    """Each of the seven MVP markets named in the architecture (Section 18)
    must validate cleanly against the geography definition."""
    geography_schema = common_defs["$defs"]["geography"]
    # geography.country uses a local $ref (#/$defs/iso_country) into the same
    # document, so the full document must be supplied as the base schema.
    validator = Draft202012Validator(
        {**geography_schema, "$defs": common_defs["$defs"]}
    )
    errors = list(validator.iter_errors(geography_instance))
    assert errors == [], f"{geography_instance} failed: {[e.message for e in errors]}"


def test_geography_rejects_unknown_region(common_defs):
    """A region value outside the enum must fail validation."""
    geography_schema = common_defs["$defs"]["geography"]
    validator = Draft202012Validator(
        {**geography_schema, "$defs": common_defs["$defs"]}
    )
    errors = list(validator.iter_errors({"region": "atlantis"}))
    assert errors
