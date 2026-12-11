"""Loader and validator for the standard response format.

A response file is a CSV, or a JSON list of objects (optionally wrapped as
``{"responses": [...]}``), with one row/object per response. See the README for
the field definitions. Columns that are not part of the standard are kept and
copied to the evaluator outputs.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .io import read_csv
from .reporting import USAGE_FIELDS

REQUIRED_FIELDS = ("rebus_id", "solver", "setting", "first_reading", "second_reading")
TEXT_FIELDS = ("response", "reasoning")
STANDARD_FIELDS = (*REQUIRED_FIELDS, "response_index", *USAGE_FIELDS, *TEXT_FIELDS)
SUFFIXES = (".csv", ".json")


def response_files(paths: Iterable[Path]) -> list[tuple[Path, str]]:
    """Expand files and directories into (file, display name) pairs."""
    files = []
    for path in paths:
        if path.is_dir():
            found = sorted(item for item in path.rglob("*") if item.suffix.lower() in SUFFIXES)
            files.extend((item, item.relative_to(path).as_posix()) for item in found)
        elif path.is_file():
            files.append((path, path.name))
        else:
            raise FileNotFoundError(f"No such response file or directory: {path}")
    if not files:
        raise FileNotFoundError("No .csv or .json response files found in: "
                                + ", ".join(str(path) for path in paths))
    return files


def _read_records(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".csv":
        return read_csv(path, set(REQUIRED_FIELDS))
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    records = payload.get("responses") if isinstance(payload, dict) else payload
    if not isinstance(records, list) or not all(isinstance(record, dict) for record in records):
        raise ValueError(f"{path} must contain a list of response objects or {{\"responses\": [...]}}")
    return records


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _number(value: Any, field: str, where: str) -> float | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{where}: {field} must be a number, got {value!r}") from None


def normalize_record(record: dict[str, Any], where: str) -> dict[str, Any]:
    missing = [field for field in REQUIRED_FIELDS if field not in record]
    if missing:
        raise ValueError(f"{where}: missing field(s) {', '.join(missing)}")
    response = {field: _text(record[field]).strip() for field in ("rebus_id", "solver", "setting")}
    blank = [field for field, value in response.items() if not value]
    if blank:
        raise ValueError(f"{where}: empty {', '.join(blank)}")
    index = record.get("response_index")
    try:
        response["response_index"] = 0 if index in (None, "") else int(float(index))
    except (TypeError, ValueError):
        raise ValueError(f"{where}: response_index must be an integer, got {index!r}") from None
    # Readings are kept verbatim: an empty reading is a missing reading.
    response["first_reading"] = _text(record["first_reading"])
    response["second_reading"] = _text(record["second_reading"])
    for field in USAGE_FIELDS:
        response[field] = _number(record.get(field), field, where)
    for field in TEXT_FIELDS:
        response[field] = _text(record.get(field))
    response["extra"] = {key: value for key, value in record.items() if key not in STANDARD_FIELDS}
    return response


def load_responses(paths: Iterable[Path]) -> list[dict[str, Any]]:
    """Read and validate every response file; reject duplicate responses."""
    responses = []
    seen: dict[tuple[str, str, str, int], str] = {}
    for path, name in response_files(list(paths)):
        for number, record in enumerate(_read_records(path), start=1):
            where = f"{name}, {'row' if path.suffix.lower() == '.csv' else 'item'} {number}"
            response = normalize_record(record, where)
            response["source_file"] = name
            key = (response["setting"], response["solver"], response["rebus_id"], response["response_index"])
            if key in seen:
                raise ValueError(f"{where}: duplicate response (setting, solver, rebus_id, response_index) "
                                 f"{key}, first seen in {seen[key]}. Use response_index for repeated runs.")
            seen[key] = where
            responses.append(response)
    return responses
