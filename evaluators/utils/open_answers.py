"""Open-model answer region and extraction.

Small open models often ignore formatting instructions, so answer *form* is
read flexibly (labels with or without Markdown, braces optional, any casing).
Answer *provenance* is strict: a reading is accepted only from the model's
final answer, i.e. after its reasoning and after any forced-conclusion prompt
inserted at the token limit, and before the end-of-turn marker. Labelled readings
inside the reasoning, before the forced conclusion, or after the terminator
are never answer sources, and an isolated first reading is not recovered.

Use this parser for raw local generations, including fine-tuned checkpoints.
"""

from __future__ import annotations

import re
from typing import Any

from .answers import (
    _CHANNEL_TOKEN_RE,
    _CONCLUDING_ABSTENTION_RE,
    _END_OF_TURN_RE,
    _TRANSPORT_TOKEN_RE,
    READING_LABEL_PATTERN,
    SECTION_TAG_PATTERN,
    clean_answer,
)
from .metrics import is_explicit_non_answer

_BRACED_VALUE_RE = re.compile(r"\{\{(.*?)\}\}")
_NONBLANK_RE = re.compile(r"\S")


def read_reading_value(text: str, offset: int = 0) -> tuple[str, tuple[int, int] | None]:
    """Read one labelled value without the text that follows it.

    A value written on the label line is that line, or the {{...}} on it.
    When the label line is empty, the value is the following block of
    consecutive nonblank lines (multi-line readings). Explanations, retractions
    and repetition loops after the value are never part of a reading. Returns
    the cleaned value and its span in the caller's coordinates.
    """
    nonblank = _NONBLANK_RE.search(text)
    if nonblank is None:
        return "", None
    line_start = nonblank.start()
    line_end = text.find("\n", line_start)
    line_end = len(text) if line_end < 0 else line_end
    if "\n" in text[:line_start]:
        blank = re.search(r"\n[ \t\r]*\n", text[line_start:])
        line_end = line_start + blank.start() if blank else len(text)
    line = text[line_start:line_end]
    braced = _BRACED_VALUE_RE.search(line)
    if braced is not None:
        start, end = line_start + braced.start(1), line_start + braced.end(1)
    else:
        start, end = line_start, line_start + len(line.rstrip())
    return clean_answer(text[start:end]), (offset + start, offset + end)


def _reading_pair(block: str, offset: int) -> dict[str, Any] | None:
    """The last complete labelled pair of a block, without joining attempts."""
    labels = list(READING_LABEL_PATTERN.finditer(block))
    pair = None
    first = None
    for index, label in enumerate(labels):
        if label.group(1).lower() == "prima":
            first = label
        elif first is not None:
            end = labels[index + 1].start() if index + 1 < len(labels) else len(block)
            first_value, first_span = read_reading_value(block[first.end():label.start()], offset + first.end())
            second_value, second_span = read_reading_value(block[label.end():end], offset + label.end())
            pair = {"first": first_value, "second": second_value,
                    "first_span": first_span, "second_span": second_span}
            first = None
    return pair


def extract_answer_details(text: Any) -> dict[str, Any]:
    """Shared selection policy (SOLUZIONE preferred, SPIEGAZIONE excluded, last
    complete pair, whole-block abstention fallback) with line-bounded values and
    character spans into ``text``."""
    response = str(text or "")
    tagged, untagged, eligible = [], [], []
    section, start = "untagged", 0
    for tag in [*SECTION_TAG_PATTERN.finditer(response), None]:
        end = tag.start() if tag is not None else len(response)
        if section in {"solution", "untagged"}:
            block = response[start:end]
            if block.strip():
                eligible.append(block)
            pair = _reading_pair(block, start)
            if pair is not None:
                (tagged if section == "solution" else untagged).append(pair)
        if tag is not None:
            closing, name = tag.groups()
            section = "untagged" if closing else "solution" if name.upper() == "SOLUZIONE" else "explanation"
            start = tag.end()
    pairs = tagged or untagged
    empty = {"first": "", "second": "", "parsed": False, "first_span": None, "second_span": None}
    if not pairs:
        if eligible:
            abstention = clean_answer(eligible[-1])
            if is_explicit_non_answer(abstention):
                concluding = _CONCLUDING_ABSTENTION_RE.search(abstention)
                return {**empty, "second": concluding.group(1) if concluding else abstention, "parsed": True}
        return empty
    return {**pairs[-1], "parsed": True}


# Qwen closes reasoning with </think>; Gemma 4 with <channel|> (opened by
# <|channel>thought). Qwen thinking prompts already contain the opening tag.
_REASONING_END_RE = re.compile(r"</think>|<channel\|>")
_REASONING_OPEN_RE = re.compile(r"<think>|<\|channel>thought")
_OPEN_END_OF_TURN_RE = re.compile(
    _END_OF_TURN_RE.pattern + r"|<turn\|>|<eos>|<\|end_of_turn\|>"
)
# The early-stopping texts inserted when the thinking budget ends.
_FORCED_CONCLUSION_RE = re.compile(
    r"Considering the limited time by the user, I have to give the solution[^\n<]*"
    r"(?:\s*(?:</think>|<channel\|>))?"
    r"(?:\s*Provide only the final answer in the specified format\.)?"
)


def _strip_transport(value: str) -> str:
    return re.sub(r"\s+", " ", _TRANSPORT_TOKEN_RE.sub("", _CHANNEL_TOKEN_RE.sub("", value))).strip()


def answer_region(model_output: Any, reasoning_model: bool = False) -> dict[str, Any]:
    """Locate the final answer in a raw generation (character offsets).

    ``reasoning_end``/``forced_conclusion_end`` mark the boundaries that were
    applied; ``status`` is ``unfinished_reasoning`` when reasoning was opened
    (or the model is a reasoning model) but never closed: there is no answer.
    """
    raw = str(model_output or "")
    reasoning = _REASONING_END_RE.search(raw)
    if reasoning is None and (reasoning_model or _REASONING_OPEN_RE.search(raw)):
        return {"start": len(raw), "end": len(raw), "reasoning_end": None,
                "forced_conclusion_end": None, "terminator": None, "status": "unfinished_reasoning"}
    start = reasoning.end() if reasoning else 0
    terminator = _OPEN_END_OF_TURN_RE.search(raw, start)
    end = terminator.start() if terminator else len(raw)
    forced = None
    for match in _FORCED_CONCLUSION_RE.finditer(raw, 0, end):
        forced = match
    if forced is not None:
        start = max(start, forced.end())
    return {"start": start, "end": end, "reasoning_end": reasoning.end() if reasoning else None,
            "forced_conclusion_end": forced.end() if forced else None,
            "terminator": terminator.start() if terminator else None, "status": "ok"}


def extract_answers(model_output: Any, reasoning_model: bool = False) -> tuple[str, str, bool]:
    """Return (first reading, second reading, parsed) from a raw generation."""
    raw = str(model_output or "")
    region = answer_region(raw, reasoning_model)
    details = extract_answer_details(raw[region["start"]:region["end"]])
    return _strip_transport(details["first"]), _strip_transport(details["second"]), details["parsed"]
