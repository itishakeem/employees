"""JSON schema validator for BDS-001 contracts.

Loads schema files from src/schemas/ and validates data dicts against them.
Raises SchemaValidationError with the failing field path on invalid input.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft7Validator, ValidationError

_SCHEMA_DIR = Path(__file__).parent

_SCHEMA_NAMES = {
    "assignment_input": "assignment-input.schema.json",
    "business_discovery_report": "business-discovery-report.schema.json",
    "escalation_notification": "escalation-notification.schema.json",
    "weekly_summary": "weekly-summary.schema.json",
    "business_profile": "business-profile.schema.json",
    "bottleneck": "bottleneck.schema.json",
}

_cache: dict[str, dict] = {}


class SchemaValidationError(Exception):
    """Raised when data does not match the expected contract schema."""

    def __init__(self, contract: str, message: str, field_path: str = "") -> None:
        self.contract = contract
        self.field_path = field_path
        super().__init__(
            f"Schema validation failed for '{contract}'"
            + (f" at '{field_path}'" if field_path else "")
            + f": {message}"
        )


def _load_schema(contract_name: str) -> dict:
    if contract_name in _cache:
        return _cache[contract_name]

    filename = _SCHEMA_NAMES.get(contract_name)
    if filename is None:
        raise ValueError(
            f"Unknown contract '{contract_name}'. "
            f"Known contracts: {list(_SCHEMA_NAMES)}"
        )

    schema_path = _SCHEMA_DIR / filename
    if not schema_path.exists():
        raise FileNotFoundError(
            f"Schema file not found: {schema_path}. "
            "Run T023 to copy contracts into src/schemas/."
        )

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    _cache[contract_name] = schema
    return schema


def validate_against_contract(data: Any, contract_name: str) -> None:
    """Validate *data* against the named contract schema.

    Raises SchemaValidationError on the first violation found.
    """
    schema = _load_schema(contract_name)
    validator = Draft7Validator(schema)
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
    if errors:
        first = errors[0]
        field_path = " → ".join(str(p) for p in first.absolute_path) or "(root)"
        raise SchemaValidationError(contract_name, first.message, field_path)


def list_contracts() -> list[str]:
    """Return the names of all registered contracts."""
    return list(_SCHEMA_NAMES)
