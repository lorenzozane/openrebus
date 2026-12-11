"""Aggregation of per-response metrics into summary groups."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from statistics import mean, median, quantiles, stdev
from typing import Any

from .metrics import METRIC_COLUMNS

# Optional numeric response fields, reported as totals and means when present.
USAGE_FIELDS = ("prompt_tokens", "completion_tokens", "total_tokens", "cost", "time_seconds")


def _number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def time_quartiles(values: list[float]) -> dict[str, float | None]:
    """Median and inclusive (linearly interpolated) quartiles of observed times."""
    if not values:
        return {"median": None, "q1": None, "q3": None, "iqr": None}
    q1, q3 = (quantiles(values, n=4, method="inclusive")[0::2]
              if len(values) > 1 else (values[0], values[0]))
    return {"median": median(values), "q1": q1, "q3": q3, "iqr": q3 - q1}


def aggregate(records: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate scored responses into one summary row.

    Failure and abstention rates use every response as denominator. Each metric
    also reports ``<metric>_n``, its denominator after undefined values (e.g.
    resegmentation of a pair with no attempted reading) are excluded, and
    ``<metric>_std``, the sample standard deviation.
    """
    failures = sum(bool(record.get("is_failure")) for record in records)
    abstentions = sum(bool(record.get("is_abstention")) for record in records)
    result: dict[str, Any] = {
        "n": len(records),
        "failures": failures,
        "failure_rate": failures / len(records) if records else None,
        "abstentions": abstentions,
        "abstention_rate": abstentions / len(records) if records else None,
        "failure_rate_n": len(records),
        "abstention_rate_n": len(records),
    }
    for metric in METRIC_COLUMNS:
        values = [_number(record.get(metric)) for record in records]
        valid_values = [value for value in values if value is not None]
        result[f"{metric}_n"] = len(valid_values)
        result[metric] = mean(valid_values) if valid_values else None
        result[f"{metric}_std"] = stdev(valid_values) if len(valid_values) > 1 else None

    # Micro invalid word rate: over all predicted words rather than per answer.
    invalid_count = sum(_number(record.get("invalid_word_count")) or 0 for record in records)
    word_count = sum(_number(record.get("second_reading_word_count")) or 0 for record in records)
    result["invalid_word_count"] = int(invalid_count)
    result["second_reading_word_count"] = int(word_count)
    result["invalid_word_rate_micro"] = 100.0 * invalid_count / word_count if word_count else None

    for field in USAGE_FIELDS:
        values = [_number(record.get(field)) for record in records]
        valid_values = [value for value in values if value is not None]
        if valid_values:
            result[f"{field}_total"] = sum(valid_values)
            result[f"{field}_mean"] = mean(valid_values)
            if field == "time_seconds":
                result.update({f"{field}_{key}": value for key, value in time_quartiles(valid_values).items()})
    return result


def build_summary_rows(records: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate overall, by difficulty, by uncommon words, and their cross-product."""
    rows = list(records)
    groups: list[tuple[str, str, list[Mapping[str, Any]]]] = [("overall", "all", rows)]

    difficulties = sorted({str(row.get("difficulty")) for row in rows if row.get("difficulty") not in (None, "")})
    for difficulty in difficulties:
        groups.append(
            ("difficulty", difficulty, [row for row in rows if str(row.get("difficulty")) == difficulty])
        )

    for uncommon in (False, True):
        subset = [row for row in rows if bool(row.get("has_uncommon_words")) is uncommon]
        groups.append(("uncommon_words", str(uncommon).lower(), subset))

    for difficulty in difficulties:
        for uncommon in (False, True):
            subset = [
                row
                for row in rows
                if str(row.get("difficulty")) == difficulty
                and bool(row.get("has_uncommon_words")) is uncommon
            ]
            groups.append(
                ("difficulty_x_uncommon_words", f"{difficulty}|{str(uncommon).lower()}", subset)
            )

    return [
        {"group_type": group_type, "group_value": group_value, **aggregate(subset)}
        for group_type, group_value, subset in groups
    ]


def build_additional_rows(records: Iterable[Mapping[str, Any]], flags: Iterable[str]) -> list[dict[str, Any]]:
    """Overall aggregates split by boolean row fields (e.g. text recognition).

    A flag absent from every row is skipped.
    """
    rows = list(records)
    groups = []
    for flag in flags:
        if not any(flag in row for row in rows):
            continue
        for value in (False, True):
            subset = [row for row in rows if row.get(flag) is value]
            groups.append({"group_type": flag, "group_value": str(value).lower(), **aggregate(subset)})
    return groups
