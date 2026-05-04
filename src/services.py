"""External-data adapters.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "mock" / "employees.json"


class EmployeeNotFound(Exception):
    pass


class FieldNotAvailable(Exception):
    pass


def _load() -> dict[str, dict[str, Any]]:
    with _DATA_PATH.open() as f:
        return json.load(f)


def get_employee_info(employee_id: str, field: str | None = None) -> dict[str, Any]:
    employees = _load()
    record = employees.get(employee_id)
    if record is None:
        raise EmployeeNotFound(f"No employee with id {employee_id!r}")

    if field is None:
        return record

    if field not in record:
        raise FieldNotAvailable(
            f"Field {field!r} not on employee record. "
            f"Available: {sorted(record.keys())}"
        )
    return {"employee_id": employee_id, field: record[field]}


def list_employee_ids() -> list[str]:
    return sorted(_load().keys())
