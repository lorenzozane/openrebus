"""Extract labelled Italian readings from model answers."""

from __future__ import annotations

import re
from typing import Any

from .metrics import is_explicit_non_answer

_END_OF_TURN_RE = re.compile(r"<\|(?:im_end|endoftext|eot_id)\|>|</s>|\[endoftext\]|<end_of_turn>")
_TRANSPORT_TOKEN_RE = re.compile(r"<\|[^<>\r\n]+\|>|<start_of_turn>(?:model|user)?|<bos>|<eos>|<pad>")
_CHANNEL_TOKEN_RE = re.compile(r"<\|channel>(?:thought|analysis|final)?\s*|<channel\|>")
_CONCLUDING_ABSTENTION_RE = re.compile(
    r"(?:^|[.!?]\s+)(preferisco non inventare (?:una|la) soluzione[.!?]?)\s*$",
    re.IGNORECASE,
)


def clean_generation(model_output: Any) -> str:
    """Remove open-model transport artifacts, preserving lexical punctuation.

    A completed thinking section is never an answer source. An unfinished
    explicitly tagged thinking section has no final answer.
    """
    response = str(model_output or "")
    if "</think>" in response:
        response = response.rsplit("</think>", 1)[1]
    elif "<think>" in response:
        return ""
    response = _END_OF_TURN_RE.split(response, maxsplit=1)[0]
    response = _CHANNEL_TOKEN_RE.sub("", response)
    return _TRANSPORT_TOKEN_RE.sub("", response).strip()

SECTION_TAG_PATTERN = re.compile(
    r"<\s*(/?)\s*(SOLUZIONE|SPIEGAZIONE)\s*>", re.IGNORECASE
)
READING_LABEL_PATTERN = re.compile(
    r"^[ \t]*(?:#{1,6}[ \t]+)?(?:[-+*][ \t]+|\d+[.)][ \t]+)?"
    r"(?:\*\*|__)?(Prima|Seconda)[ \t]+Lettura[ \t]*"
    r"(?:\*\*|__)?[ \t]*:[ \t]*(?:\*\*|__)?[ \t]*",
    re.IGNORECASE | re.MULTILINE,
)


def clean_answer(value: str) -> str:
    # Step 1 cleanup. Single quotes are kept: they may be apostrophes.
    for symbol in ("{", "}", "*", '"', "“", "”"):
        value = value.replace(symbol, "")
    return re.sub(r"\s+", " ", value).strip()


def _reading_pair(block: str) -> tuple[str, str] | None:
    """Read the last complete labelled pair, without joining different attempts."""
    labels = list(READING_LABEL_PATTERN.finditer(block))
    pair = None
    first = None
    for index, label in enumerate(labels):
        if label.group(1).lower() == "prima":
            first = label
        elif first is not None:
            end = labels[index + 1].start() if index + 1 < len(labels) else len(block)
            pair = (
                clean_answer(block[first.end():label.start()]),
                clean_answer(block[label.end():end]),
            )
            # A later second-reading label cannot reuse this first reading.
            first = None
    return pair


def extract_answers(model_output: Any) -> tuple[str, str, bool]:
    """Prefer the last complete SOLUZIONE block; tags and closing tags are optional.

    Untagged labelled answers remain supported. Explanation text is never an
    answer source. Completeness means both labels exist, even with empty values;
    an incomplete later block does not replace a preceding complete answer.
    When no pair exists, a whole-reading abstention or a clear prose refusal
    in an answer-eligible section is retained as SR (FR remains empty). The
    parsed flag then means recognized output, not necessarily a labelled pair.
    """
    response = str(model_output or "")
    tagged_pairs = []
    untagged_pairs = []
    eligible_blocks = []
    section = "untagged"
    start = 0
    tags = list(SECTION_TAG_PATTERN.finditer(response))
    for tag in [*tags, None]:
        end = tag.start() if tag is not None else len(response)
        if section in {"solution", "untagged"}:
            block = response[start:end]
            if block.strip():
                eligible_blocks.append(block)
            pair = _reading_pair(block)
            if pair is not None:
                (tagged_pairs if section == "solution" else untagged_pairs).append(pair)
        if tag is not None:
            closing, name = tag.groups()
            if closing:
                section = "untagged"
            else:
                section = "solution" if name.upper() == "SOLUZIONE" else "explanation"
            start = tag.end()
    pairs = tagged_pairs or untagged_pairs
    if not pairs:
        # Do not replace an attempted labelled solution with a disclaimer from
        # its preamble/explanation. Only the last eligible block is considered.
        if eligible_blocks:
            abstention = clean_answer(eligible_blocks[-1])
            if is_explicit_non_answer(abstention):
                # Retain only the explicit decision as SR, not its surrounding
                # discussion.
                concluding = _CONCLUDING_ABSTENTION_RE.search(abstention)
                if concluding:
                    abstention = concluding.group(1)
                return "", abstention, True
        return "", "", False
    return (*pairs[-1], True)
