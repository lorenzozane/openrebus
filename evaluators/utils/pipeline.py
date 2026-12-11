"""Shared steps of the evaluators: grouping, scoring and writing outputs."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from .dataset import ANNOTATION_FLAG_COLUMNS
from .io import safe_name, write_csv, write_json
from .metrics import RebusEvaluator
from .reporting import USAGE_FIELDS, build_additional_rows, build_summary_rows

SCHEMA_VERSION = 1
Run = tuple[str, str]  # (setting, solver)


def group_runs(responses: Iterable[dict[str, Any]]) -> dict[Run, list[dict[str, Any]]]:
    """Group responses by (setting, solver), sorted by rebus and response index."""
    runs: dict[Run, list[dict[str, Any]]] = defaultdict(list)
    for response in responses:
        runs[(response["setting"], response["solver"])].append(response)
    return {run: sorted(rows, key=lambda row: (row["rebus_id"], row["response_index"]))
            for run, rows in sorted(runs.items())}


def run_directories(output_dir: Path, runs: Iterable[Run]) -> dict[Run, Path]:
    """One output directory per run, ``<setting>/<solver>``, rejecting name clashes."""
    directories: dict[Run, Path] = {}
    owners: dict[Path, Run] = {}
    for run in runs:
        directory = output_dir / safe_name(run[0]) / safe_name(run[1])
        if directory in owners:
            raise ValueError(f"Runs {owners[directory]} and {run} map to the same directory {directory}; "
                             "rename one setting or solver")
        owners[directory] = run
        directories[run] = directory
    return directories


def check_known_ids(responses: Iterable[dict[str, Any]], references: dict[str, Any]) -> None:
    unknown = sorted({response["rebus_id"] for response in responses} - set(references))
    if unknown:
        raise ValueError(f"Rebus IDs absent from the reference CSV: {', '.join(unknown[:10])}"
                         + (f" and {len(unknown) - 10} more" if len(unknown) > 10 else "")
                         + ". Remove them, or select the evaluated rebuses with --ids-csv.")


def restrict_to_ids(responses: list[dict[str, Any]], expected: set[str] | None
                    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Keep responses in ``expected`` and add an empty response for each missing ID.

    Without ``expected`` the responses are evaluated as given. With it, the
    run's denominator is exactly the expected IDs: a missing response counts as
    an empty answer (a failure for models) and is flagged ``is_missing_response``.
    """
    present = {response["rebus_id"] for response in responses}
    coverage: dict[str, Any] = {"responses": len(responses), "rebuses": len(present)}
    if expected is None:
        return [{**response, "is_missing_response": False} for response in responses], coverage
    kept = [{**response, "is_missing_response": False} for response in responses if response["rebus_id"] in expected]
    missing = sorted(expected - present)
    excluded = sorted(present - expected)
    if responses:
        template = responses[0]
        kept += [{
            "setting": template["setting"], "solver": template["solver"], "rebus_id": rebus_id,
            "response_index": 0, "first_reading": "", "second_reading": "",
            **{field: None for field in USAGE_FIELDS}, "response": "", "reasoning": "", "extra": {},
            "source_file": "", "is_missing_response": True,
        } for rebus_id in missing]
    coverage.update({
        "expected_rebuses": len(expected),
        "missing_rebuses": len(missing), "missing_ids": missing,
        "excluded_rebuses": len(excluded), "excluded_ids": excluded,
    })
    return sorted(kept, key=lambda row: (row["rebus_id"], row["response_index"])), coverage


def base_row(response: dict[str, Any], reference: dict[str, Any]) -> dict[str, Any]:
    """Identity, gold and submitted readings of one response."""
    return {
        "setting": response["setting"],
        "solver": response["solver"],
        "rebus_id": response["rebus_id"],
        "response_index": response["response_index"],
        **reference,
        "predicted_first": response["first_reading"],
        "predicted_second": response["second_reading"],
    }


def finish_row(row: dict[str, Any], response: dict[str, Any]) -> dict[str, Any]:
    """Append usage, user columns and raw text (last, as they can be long).

    Gold fields always come from the reference CSV: user columns with the same
    name as an output column are ignored.
    """
    row.update({field: response[field] for field in USAGE_FIELDS})
    row.update({key: value for key, value in response["extra"].items() if key not in row})
    row.update(source_file=response["source_file"], response=response["response"],
               reasoning=response["reasoning"])
    return row


def score_model_response(response: dict[str, Any], reference: dict[str, Any],
                         evaluator: RebusEvaluator) -> dict[str, Any]:
    row = base_row(response, reference)
    row["is_missing_response"] = response["is_missing_response"]
    row.update(evaluator.evaluate(
        predicted_first=response["first_reading"],
        predicted_second=response["second_reading"],
        reference_first=reference["reference_first"],
        reference_second=reference["reference_second"],
        diagram=reference["diagram"],
        solver_kind="model",
    ))
    return finish_row(row, response)


def write_overview(output_dir: Path, index: list[dict[str, Any]]) -> None:
    """``evaluation_index.json`` (every summary) and ``overview.csv`` (overall rows)."""
    write_json(output_dir / "evaluation_index.json", index)
    write_csv(output_dir / "overview.csv", [
        {"setting": entry["setting"], "solver": entry["solver"],
         **{key: value for key, value in entry["groups"][0].items() if key not in ("group_type", "group_value")}}
        for entry in index
    ])


def evaluate_model_responses(
    responses: list[dict[str, Any]],
    *,
    references: dict[str, dict[str, Any]],
    evaluator: RebusEvaluator,
    output_dir: Path,
    source: str,
    expected_ids: set[str] | None = None,
    extra_row_fields: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    extra_flags: tuple[str, ...] = (),
    extra_summary: Callable[[list[dict[str, Any]], list[dict[str, Any]]], dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Score every (setting, solver) run and write its outputs.

    Per run, ``<output_dir>/<setting>/<solver>/`` receives ``predictions.csv``
    (one row per response), ``summary.csv`` (canonical groups),
    ``additional_summary.csv`` (annotation-flag groups) and ``summary.json``.
    """
    if expected_ids is None:
        check_known_ids(responses, references)
    else:
        check_known_ids([{"rebus_id": rebus_id} for rebus_id in expected_ids], references)
    runs = group_runs(responses)
    directories = run_directories(output_dir, runs)
    flags = (*extra_flags, *ANNOTATION_FLAG_COLUMNS)
    index = []
    for (setting, solver), run_responses in runs.items():
        selected, coverage = restrict_to_ids(run_responses, expected_ids)
        rows = []
        for response in selected:
            row = score_model_response(response, references[response["rebus_id"]], evaluator)
            if extra_row_fields is not None:
                row.update(extra_row_fields(row))
            rows.append(row)
        groups = build_summary_rows(rows)
        additional = build_additional_rows(rows, flags)
        directory = directories[(setting, solver)]
        payload = {
            "schema_version": SCHEMA_VERSION,
            "source": source,
            "setting": setting,
            "solver": solver,
            "coverage": coverage,
            "groups": groups,
            "additional_groups": additional,
            **(extra_summary(rows, groups + additional) if extra_summary is not None else {}),
            "output_path": directory.relative_to(output_dir).as_posix(),
        }
        write_csv(directory / "predictions.csv", rows)
        write_csv(directory / "summary.csv", groups)
        write_csv(directory / "additional_summary.csv", additional)
        write_json(directory / "summary.json", payload)
        index.append(payload)
        print(f"Evaluated {setting} / {solver}: {len(rows)} responses"
              + (f", {coverage['missing_rebuses']} missing, {coverage['excluded_rebuses']} excluded"
                 if expected_ids is not None else ""))
    write_overview(output_dir, index)
    return index
