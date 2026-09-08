import json
from pathlib import Path

from validator.signal_validator import validate_signal

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def _load_fixture(name: str):
    with open(FIXTURES_DIR / name, "r", encoding="utf-8") as f:
        return json.load(f)


def test_valid_signal_passes():
    instance = _load_fixture("valid_signal.json")
    errors = validate_signal(instance)
    assert errors == [], f"Expected no validation errors, got: {errors}"


def test_invalid_signal_fails():
    instance = _load_fixture("invalid_signal.json")
    errors = validate_signal(instance)
    assert errors, "Expected validation errors, got none"
