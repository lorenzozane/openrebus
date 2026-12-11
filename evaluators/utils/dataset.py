"""Loading of the OpenRebus dataset (gold solutions and rebus annotations)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .io import parse_bool, read_csv
from .metrics import normalize_text, reading_elements

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REFERENCE_CSV = REPO_ROOT / "data" / "rebuses_data.csv"

# Dataset column names. Gold fields are required; annotation flags are optional
# and, when present, produce the additional breakdowns.
ID_COLUMN = "id"
FIRST_READING_COLUMN = "prima_lettura"
SECOND_READING_COLUMN = "seconda_lettura"
DIAGRAM_COLUMN = "seconda_lettura_n"
DIFFICULTY_COLUMN = "difficulty"
UNCOMMON_WORDS_COLUMN = "Parole Specifiche"
ANNOTATION_FLAG_COLUMNS = {
    "requires_text_recognition": "Leggere",
    "has_action_keys": "Azioni",
    "has_characteristic_keys": "Caratteristiche",
}


def load_references(path: Path) -> dict[str, dict[str, Any]]:
    """Gold readings, diagram, difficulty and annotation flags, keyed by rebus ID."""
    rows = read_csv(path, {ID_COLUMN, FIRST_READING_COLUMN, SECOND_READING_COLUMN, DIAGRAM_COLUMN,
                           DIFFICULTY_COLUMN, UNCOMMON_WORDS_COLUMN})
    references = {}
    for row in rows:
        rebus_id = row[ID_COLUMN]
        if not rebus_id or rebus_id in references:
            raise ValueError(f"Empty or duplicate reference ID {rebus_id!r} in {path}")
        references[rebus_id] = {
            "reference_first": row[FIRST_READING_COLUMN],
            "reference_second": row[SECOND_READING_COLUMN],
            "diagram": row[DIAGRAM_COLUMN],
            "difficulty": int(float(row[DIFFICULTY_COLUMN])),
            "has_uncommon_words": parse_bool(row[UNCOMMON_WORDS_COLUMN]),
            **{field: parse_bool(row[column])
               for field, column in ANNOTATION_FLAG_COLUMNS.items() if column in row},
        }
    return references


def load_ids(path: Path) -> set[str]:
    """Rebus IDs of a split file (any CSV with an ``id`` column)."""
    ids = [row[ID_COLUMN] for row in read_csv(path, {ID_COLUMN})]
    if not ids or any(not rebus_id for rebus_id in ids) or len(ids) != len(set(ids)):
        raise ValueError(f"{path} must contain non-empty, unique IDs")
    return set(ids)


def load_expected_ids(paths: list[Path] | None) -> set[str] | None:
    """Union of one or more split files, which must not overlap."""
    if not paths:
        return None
    expected: set[str] = set()
    for path in paths:
        ids = load_ids(path)
        if expected & ids:
            raise ValueError(f"{path} overlaps with the other split files")
        expected |= ids
    return expected


def load_training_keys(path: Path) -> set[str]:
    """Gold keys of a training split, in the comparable form used by the key metrics."""
    return {key for row in read_csv(path, {FIRST_READING_COLUMN})
            for key in reading_elements(normalize_text(row[FIRST_READING_COLUMN]))[0]}
