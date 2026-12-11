"""Evaluate human answers given in the standard response format.

``solver`` identifies the annotator and ``time_seconds`` the solving time.
Every assigned (rebus, annotator) pair should be one row: an unanswered
assignment is a row with empty readings and counts as an abstention, so that
every rebus and annotator keeps its intended denominator.

Answers with several values or comment-like punctuation are flagged for manual
review. Reviewers record their decision in the optional input columns
``first_manual_decision`` and ``second_manual_decision`` (``accepted``,
``denied`` or blank). An accepted reading is scored as the gold reading; a
denied reading keeps its partial metrics but is forced incorrect for exact
accuracy. The submitted text is always kept in the outputs.
"""

from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from statistics import mean, stdev
from typing import Any

from ..utils.cli import build_parser, make_evaluator
from ..utils.dataset import ANNOTATION_FLAG_COLUMNS, load_references
from ..utils.io import safe_name, write_csv, write_json
from ..utils.metrics import RebusEvaluator
from ..utils.pipeline import SCHEMA_VERSION, base_row, check_known_ids, finish_row
from ..utils.reporting import build_additional_rows, build_summary_rows, time_quartiles
from ..utils.responses import load_responses

MANUAL_DECISIONS = {"accepted", "denied"}
DECISION_ALIASES = {
    "accept": "accepted", "approved": "accepted", "approve": "accepted",
    "yes": "accepted", "y": "accepted", "1": "accepted", "true": "accepted",
    "deny": "denied", "discarded": "denied", "discard": "denied",
    "no": "denied", "n": "denied", "0": "denied", "false": "denied",
}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = build_parser(__doc__, "human_bench")
    design = parser.add_argument_group("study design checks (optional)")
    design.add_argument("--responses-per-rebus", type=int,
                        help="Require exactly this many rows (assignments) per rebus.")
    design.add_argument("--rebuses-per-solver", type=int,
                        help="Require exactly this many rows per annotator.")
    design.add_argument("--rebuses-per-solver-and-difficulty", type=int,
                        help="Require exactly this many rows per annotator and difficulty level.")
    return parser.parse_args(argv)


def needs_manual_review(text: str) -> bool:
    """Flag multi-value answers and comment-like punctuation for human review."""
    if not text:
        return False
    return "|" in text or re.search(r"[^0-9A-Za-zÀ-ÖØ-öø-ÿ\s\-']", text) is not None


def manual_decision(value: Any, where: str) -> str:
    decision = str(value or "").strip().lower()
    decision = DECISION_ALIASES.get(decision, decision)
    if decision and decision not in MANUAL_DECISIONS:
        raise ValueError(f"{where}: invalid manual decision {value!r}; use accepted, denied, or leave it blank")
    return decision


def score_human_response(response: dict[str, Any], reference: dict[str, Any],
                         evaluator: RebusEvaluator) -> dict[str, Any]:
    where = f"{response['source_file']} ({response['solver']}, {response['rebus_id']})"
    first_decision = manual_decision(response["extra"].get("first_manual_decision"), where)
    second_decision = manual_decision(response["extra"].get("second_manual_decision"), where)
    submitted_first, submitted_second = response["first_reading"], response["second_reading"]
    row = base_row(response, reference)
    first_needs_review = needs_manual_review(submitted_first)
    second_needs_review = needs_manual_review(submitted_second)
    row.update({
        "first_needs_manual_review": first_needs_review,
        "second_needs_manual_review": second_needs_review,
        "needs_manual_review": first_needs_review or second_needs_review,
        "first_manual_decision": first_decision,
        "second_manual_decision": second_decision,
    })
    gold = {"reference_first": reference["reference_first"], "reference_second": reference["reference_second"],
            "diagram": reference["diagram"], "solver_kind": "human"}
    automatic = evaluator.evaluate(predicted_first=submitted_first, predicted_second=submitted_second, **gold)
    # An accepted reading is gold-equivalent: scoring the gold reading keeps
    # NED, component scores, spelling and resegmentation consistent with it.
    metric_first = reference["reference_first"] if first_decision == "accepted" else submitted_first
    metric_second = reference["reference_second"] if second_decision == "accepted" else submitted_second
    metrics = evaluator.evaluate(predicted_first=metric_first, predicted_second=metric_second, **gold)
    if first_decision == "denied":
        metrics["first_reading_accuracy"] = 0
    if second_decision == "denied":
        metrics["second_reading_accuracy"] = 0
    row.update({
        "automatic_first_reading_accuracy": automatic["first_reading_accuracy"],
        "automatic_second_reading_accuracy": automatic["second_reading_accuracy"],
        "metric_first": metric_first,
        "metric_second": metric_second,
        **metrics,
        # Failure/abstention always describes what was submitted, not the decision.
        **{key: automatic[key] for key in ("solver_kind", "is_failure", "is_abstention", "response_status")},
    })
    return finish_row(row, response)


def validate_design(rows: list[dict[str, Any]], args: argparse.Namespace) -> None:
    """Fail loudly if the study design requested on the command line is not met."""
    errors = []
    if args.responses_per_rebus is not None:
        for rebus_id, count in sorted(Counter(row["rebus_id"] for row in rows).items()):
            if count != args.responses_per_rebus:
                errors.append(f"rebus {rebus_id}: {count} rows, expected {args.responses_per_rebus}")
    if args.rebuses_per_solver is not None:
        for solver, count in sorted(Counter(row["solver"] for row in rows).items()):
            if count != args.rebuses_per_solver:
                errors.append(f"annotator {solver}: {count} rows, expected {args.rebuses_per_solver}")
    if args.rebuses_per_solver_and_difficulty is not None:
        counts = Counter((row["solver"], row["difficulty"]) for row in rows)
        for solver in sorted({row["solver"] for row in rows}):
            for difficulty in sorted({row["difficulty"] for row in rows}):
                count = counts[(solver, difficulty)]
                if count != args.rebuses_per_solver_and_difficulty:
                    errors.append(f"annotator {solver}, difficulty {difficulty}: {count} rows, "
                                  f"expected {args.rebuses_per_solver_and_difficulty}")
    if errors:
        raise ValueError("Study design check failed:\n- " + "\n- ".join(errors))


def timing_summary(rows: list[dict[str, Any]]) -> dict[str, float | None]:
    values = [float(row["time_seconds"]) for row in rows if row.get("time_seconds") is not None]
    return {
        "total": sum(values) if values else None,
        "mean": mean(values) if values else None,
        **time_quartiles(values),
        "std": stdev(values) if len(values) > 1 else None,
        "min": min(values) if values else None,
        "max": max(values) if values else None,
    }


def aggregate_by(rows: list[dict[str, Any]], field: str) -> list[dict[str, Any]]:
    """Overall metrics and timing for each rebus or each annotator."""
    grouped: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row[field]].append(row)
    output = []
    for identifier, group in sorted(grouped.items(), key=lambda item: str(item[0])):
        overall = build_summary_rows(group)[0]
        del overall["group_type"], overall["group_value"]
        output.append({
            field: identifier,
            **overall,
            **{f"time_seconds_{key}": value for key, value in timing_summary(group).items()},
        })
    return output


def evaluate_setting(setting: str, responses: list[dict[str, Any]], *, references: dict[str, dict[str, Any]],
                     evaluator: RebusEvaluator, args: argparse.Namespace) -> dict[str, Any]:
    rows = [score_human_response(response, references[response["rebus_id"]], evaluator)
            for response in sorted(responses, key=lambda r: (r["rebus_id"], r["solver"], r["response_index"]))]
    validate_design(rows, args)
    review_rows = [row for row in rows if row["needs_manual_review"]]
    groups = build_summary_rows(rows)
    additional = build_additional_rows(rows, tuple(ANNOTATION_FLAG_COLUMNS))
    directory = args.output_dir / safe_name(setting)
    summary = {
        "schema_version": SCHEMA_VERSION,
        "source": "human_bench",
        "setting": setting,
        "responses": len(rows),
        "rebuses": len({row["rebus_id"] for row in rows}),
        "solvers": len({row["solver"] for row in rows}),
        "manual_review": {
            "flagged": len(review_rows),
            "with_decision": sum(bool(row["first_manual_decision"] or row["second_manual_decision"]) for row in rows),
            **{f"{reading}_{decision}": sum(row[f"{reading}_manual_decision"] == decision for row in rows)
               for reading in ("first", "second") for decision in ("accepted", "denied")},
        },
        "timing": timing_summary(rows),
        "groups": groups,
        "additional_groups": additional,
        "output_path": directory.relative_to(args.output_dir).as_posix(),
    }
    write_csv(directory / "annotations.csv", rows)
    write_csv(directory / "manual_review.csv", review_rows)
    write_csv(directory / "rebuses.csv", aggregate_by(rows, "rebus_id"))
    write_csv(directory / "annotators.csv", aggregate_by(rows, "solver"))
    write_csv(directory / "summary.csv", groups)
    write_csv(directory / "additional_summary.csv", additional)
    write_json(directory / "summary.json", summary)
    pending = sum(not (row["first_manual_decision"] or row["second_manual_decision"]) for row in review_rows)
    print(f"Evaluated {setting}: {len(rows)} answers by {summary['solvers']} annotators on "
          f"{summary['rebuses']} rebuses; {len(review_rows)} flagged for review, {pending} without a decision")
    return summary


def run(args: argparse.Namespace) -> list[dict[str, Any]]:
    responses = load_responses(args.inputs)
    references = load_references(args.reference_csv)
    check_known_ids(responses, references)
    evaluator = make_evaluator(args)
    by_setting: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for response in responses:
        by_setting[response["setting"]].append(response)
    names = Counter(safe_name(setting) for setting in by_setting)
    clashes = [setting for setting in by_setting if names[safe_name(setting)] > 1]
    if clashes:
        raise ValueError(f"Settings {clashes} map to the same output directory; rename one")
    index = [evaluate_setting(setting, rows, references=references, evaluator=evaluator, args=args)
             for setting, rows in sorted(by_setting.items())]
    write_json(args.output_dir / "evaluation_index.json", index)
    return index


def main(argv: list[str] | None = None) -> None:
    run(parse_args(argv))


if __name__ == "__main__":
    main()
