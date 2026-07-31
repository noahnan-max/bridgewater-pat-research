#!/usr/bin/env python3
"""Validate the five public fixtures against Draft 2020-12 JSON Schemas."""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource


ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "assets" / "schemas"
FIXTURES = ROOT / "examples" / "validated-oil-investigation"
PAIRS = (
    ("research-request.v1.schema.json", "request.json"),
    ("analysis-plan.v1.schema.json", "plan.json"),
    ("task-result.v1.schema.json", "result.json"),
    ("research-package.v1.schema.json", "package.json"),
    ("teach-case.v1.schema.json", "teach_case.json"),
)


def main() -> int:
    schema_documents = {
        path.name: json.loads(path.read_text(encoding="utf-8"))
        for path in SCHEMAS.glob("*.schema.json")
    }
    registry = Registry().with_resources(
        [
            (name, Resource.from_contents(document))
            for name, document in schema_documents.items()
        ]
    )
    validated: list[str] = []
    for schema_name, fixture_name in PAIRS:
        schema = schema_documents[schema_name]
        fixture = json.loads((FIXTURES / fixture_name).read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        errors = sorted(
            Draft202012Validator(schema, registry=registry).iter_errors(fixture),
            key=lambda item: list(item.absolute_path),
        )
        if errors:
            message = "; ".join(
                f"{'.'.join(map(str, error.absolute_path))}: {error.message}"
                for error in errors
            )
            raise ValueError(f"{fixture_name}: {message}")
        validated.append(fixture_name)
    print(
        json.dumps(
            {
                "status": "JSON_SCHEMA_PASS",
                "validated": validated,
                "draft": "2020-12",
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
