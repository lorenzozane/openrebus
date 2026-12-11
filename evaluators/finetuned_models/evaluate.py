"""Evaluate fine-tuned (or locally run) model responses in the standard format.

Same metrics and outputs as the off-the-shelf evaluator. With ``--train-csv``,
responses are also split by whether the rebus shares at least one gold key
with the training split (``seen_in_training``), and key recall is reported
separately for keys seen in training and for new keys (``key_recall``).
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from typing import Any

from ..utils.cli import add_ids_argument, build_parser, make_evaluator
from ..utils.dataset import load_expected_ids, load_references, load_training_keys
from ..utils.pipeline import evaluate_model_responses
from ..utils.responses import load_responses


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = build_parser(__doc__, "finetuned_models")
    add_ids_argument(parser)
    parser.add_argument("--train-csv", type=Path,
                        help="Training split CSV, for the seen_in_training breakdown and key recall split.")
    return parser.parse_args(argv)


def _keys(value: Any) -> list[str]:
    return [key for key in str(value or "").split("; ") if key]


def key_recall_counts(row: dict[str, Any], training_keys: set[str]) -> tuple[int, int, int, int]:
    """Gold keys found/total, as (seen found, seen total, new found, new total).

    Uses the same predicted-gold matching as the key metrics, as multisets. Only
    recall splits cleanly: every gold key is either seen in training or new,
    while a wrong predicted key belongs to neither group.
    """
    predicted = Counter(_keys(row["predicted_keys"]))
    reference = Counter(_keys(row["reference_keys"]))
    matched = predicted & reference
    seen = {key for key in reference if key in training_keys}
    count = lambda counter, keep: sum(n for key, n in counter.items() if (key in seen) is keep)
    return count(matched, True), count(reference, True), count(matched, False), count(reference, False)


def _in_group(row: dict[str, Any], group_type: str, value: str) -> bool:
    if group_type == "overall":
        return True
    if group_type == "difficulty":
        return str(row["difficulty"]) == value
    if group_type == "uncommon_words":
        return row["has_uncommon_words"] is (value == "true")
    if group_type == "difficulty_x_uncommon_words":
        difficulty, uncommon = value.split("|")
        return str(row["difficulty"]) == difficulty and row["has_uncommon_words"] is (uncommon == "true")
    return row.get(group_type) is (value == "true")


def key_recall_split(rows: list[dict[str, Any]], groups: list[dict[str, Any]],
                     training_keys: set[str]) -> dict[str, dict[str, int]]:
    """Pooled found/total gold keys per summary group, for seen and new keys."""
    counts = [(row, key_recall_counts(row, training_keys)) for row in rows]
    split = {}
    for group in groups:
        values = [c for row, c in counts if _in_group(row, group["group_type"], group["group_value"])]
        if not values:
            continue
        totals = [sum(c[i] for c in values) for i in range(4)]
        split[f"{group['group_type']}|{group['group_value']}"] = {
            **dict(zip(("seen_found", "seen_total", "new_found", "new_total"), totals)), "n": len(values)}
    return split


def run(args: argparse.Namespace) -> list[dict[str, Any]]:
    training_keys = load_training_keys(args.train_csv) if args.train_csv else None
    seen_in_training = None
    summary = None
    if training_keys is not None:
        def seen_in_training(row: dict[str, Any]) -> dict[str, Any]:
            return {"seen_in_training": any(key in training_keys for key in _keys(row["reference_keys"]))}

        def summary(rows: list[dict[str, Any]], groups: list[dict[str, Any]]) -> dict[str, Any]:
            return {"key_recall": key_recall_split(rows, groups, training_keys)}

    return evaluate_model_responses(
        load_responses(args.inputs),
        references=load_references(args.reference_csv),
        evaluator=make_evaluator(args),
        output_dir=args.output_dir,
        source="finetuned_models",
        expected_ids=load_expected_ids(args.ids_csv),
        extra_row_fields=seen_in_training,
        extra_flags=("seen_in_training",) if training_keys is not None else (),
        extra_summary=summary,
    )


def main(argv: list[str] | None = None) -> None:
    run(parse_args(argv))


if __name__ == "__main__":
    main()
