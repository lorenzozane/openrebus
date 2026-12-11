"""Canonical OpenRebus metrics.

Every evaluator (off-the-shelf models, fine-tuned models, human benchmark) calls
the same ``RebusEvaluator``, so normalization, metric definitions and edge cases
are identical across solvers. The module depends only on the standard library and
``pyspellchecker``.

Readings go through three steps before scoring:

1. extraction (done by the user, outside this repository) and an explicit
   abstention check on the extracted text;
2. manual trimming of the strings listed in ``resources/manual_strip.txt``;
3. normalization (``normalize_text``).

Each metric then applies its own case/accent folding to the step-3 text.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable


METRIC_COLUMNS = (
    "first_reading_accuracy",
    "second_reading_accuracy",
    "second_reading_ned",
    "keys_precision",
    "keys_recall",
    "keys_f1",
    "graphemes_precision",
    "graphemes_recall",
    "graphemes_f1",
    "resegmentation_accuracy",
    "diagram_adherence",
    "invalid_word_rate",
)

_WORD_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)
_DASHES_AND_COMMAS_RE = re.compile(r"[,\-\u2013\u2014]")
_SPACE_RE = re.compile(r"\s+")
_WORD_BOUNDARY_RE = re.compile(r"[\s']+")
# Whole-reading abstentions only: never discard a solution with a disclaimer.
_NON_ANSWER_RE = re.compile(
    r"(?:(?:soluzione )?non "
    r"(?:determinat[oaie]|determinabil[ei]|risolt[oaie]|identificat[oaie]|individuat[oaie]|trovat[oaie])"
    r"(?: con (?:certezza|sicurezza)| in modo coerente)?"
    r"|irrisolt[oaie]"
    r"|nessuna (?:seconda lettura|soluzione)(?: valida)? trovata"
    r"|preferisco non inventare (?:una|la) soluzione)"
)
# Narrow prose fallback: an initial inability to produce a solution AND a final
# explicit decision not to invent one. A disclaimer alone is not an abstention.
_PROSE_ABSTENTION_START_RE = re.compile(
    r"^non (?:riesco|sono riuscit[oa]) a (?:ricavare|trovare|determinare|fornire) "
    r"(?:(?:una|la) )?(?:soluzione|seconda lettura)\b"
)
_PROSE_ABSTENTION_END_RE = re.compile(
    r"(?:^|[.!?]\s+)preferisco non inventare (?:una|la) soluzione$"
)
# Optional numeric diagram, not a particular rebus's lengths. Apostrophe
# segments are supported (e.g. 8 1'3); text inside parentheses is never removed.
_NON_ANSWER_DIAGRAM_SUFFIX_RE = re.compile(
    r"\s+\(\s*[1-9]\d*(?:['’][1-9]\d*)*"
    r"(?:[\s,]+[1-9]\d*(?:['’][1-9]\d*)*)*\s*\)[\W_]*$"
)
RESOURCES_DIR = Path(__file__).resolve().parent / "resources"
# Step 2 (manual trimming) list, shared by every evaluator.
MANUAL_STRIP_PATH = RESOURCES_DIR / "manual_strip.txt"
# Words added to the Italian spellchecker vocabulary (invalid word rate).
ADDITIONAL_DICTIONARY_PATH = RESOURCES_DIR / "additional_dictionary.txt"
# Step 3 (normalization): curly apostrophes become ', and every symbol other
# than the apostrophe becomes a space. Letters (any case, accents included)
# and digits are kept.
_CURLY_APOSTROPHE_RE = re.compile(r"[’‘]")
_SYMBOL_RE = re.compile(r"[^\w'\s]|_")


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def remove_accents(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value)
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn")


def normalize_reading(value: Any) -> str:
    """Paper normalization: lowercase, trim, and collapse whitespace."""
    return _SPACE_RE.sub(" ", _text(value).strip().lower())


def is_explicit_non_answer(value: Any) -> bool:
    """Recognize conservative Italian abstention phrases, not partial matches.

    Boundary punctuation/Markdown, casing, and a trailing numeric diagram are
    irrelevant. Other internal text is preserved so attempted solutions with
    uncertainty notes remain eligible.
    Clear prose refusals must contain both an initial inability statement and
    an explicit concluding refusal to invent a solution. Adapters apply that
    fallback only when no complete labelled answer can be extracted.
    """
    normalized = normalize_reading(value)
    normalized = _NON_ANSWER_DIAGRAM_SUFFIX_RE.sub("", normalized)
    normalized = re.sub(r"^[\W_]+|[\W_]+$", "", normalized)
    return _NON_ANSWER_RE.fullmatch(normalized) is not None or (
        _PROSE_ABSTENTION_START_RE.search(normalized) is not None
        and _PROSE_ABSTENTION_END_RE.search(normalized) is not None
    )


@lru_cache(maxsize=None)
def load_manual_strip(path: str | Path = MANUAL_STRIP_PATH) -> tuple[str, ...]:
    """Step 2 strings, longest first so that no entry pre-empts a longer one."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    entries = {_SPACE_RE.sub(" ", line).strip() for line in lines if line.strip() and not line.startswith("# ")}
    return tuple(sorted(entries, key=lambda entry: (-len(entry), entry)))


def trim_reading(value: Any, strip_list: Iterable[str] | None = None) -> str:
    """Step 2: remove exact (case-sensitive) manual-list strings.

    Nothing is removed when the reading would be left empty: such a reading
    is the whole answer, not a comment on one.
    """
    text = _SPACE_RE.sub(" ", _text(value)).strip()
    trimmed = text
    for entry in load_manual_strip() if strip_list is None else strip_list:
        trimmed = trimmed.replace(entry, "")
    trimmed = _SPACE_RE.sub(" ", trimmed).strip()
    return trimmed or text


def normalize_text(value: Any) -> str:
    """Step 3: keep letters, digits and apostrophes; symbols become spaces.

    Case and accents are preserved (keys and graphemes are told apart by
    case); each metric applies its own case/accent folding afterwards.
    """
    text = unicodedata.normalize("NFC", _text(value))
    text = _SYMBOL_RE.sub(" ", _CURLY_APOSTROPHE_RE.sub("'", text))
    return _SPACE_RE.sub(" ", text).strip()


def prepare_reading(value: Any, strip_list: Iterable[str] | None = None) -> dict[str, Any]:
    """Abstention check on the extracted (step 1) reading, then steps 2 and 3.

    A reading is an abstention only when the whole reading is an abstention
    phrase; an abstained reading is absent for every quality metric.
    """
    if is_explicit_non_answer(value):
        return {"abstention": True, "trimmed": "", "normalized": ""}
    trimmed = trim_reading(value, strip_list)
    return {"abstention": False, "trimmed": trimmed, "normalized": normalize_text(trimmed)}


def response_outcome(
    second_reading: Any,
    solver_kind: str = "model",
    strip_list: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Paper Fail/Abst categories, based on the extracted/submitted SR.

    Abstentions are detected on the extracted SR (before trimming). A model SR
    that is empty after steps 2-3 is a failure, even with nonblank raw output;
    a human SR that is empty after steps 2-3 is an abstention.
    """
    if solver_kind not in {"model", "human"}:
        raise ValueError(f"Unknown solver kind: {solver_kind!r}")
    prepared = prepare_reading(second_reading, strip_list)
    blank = not prepared["abstention"] and not prepared["normalized"]
    failure = solver_kind == "model" and blank
    abstention = prepared["abstention"] or (solver_kind == "human" and blank)
    return {
        "solver_kind": solver_kind,
        "is_failure": failure,
        "is_abstention": abstention,
        "response_status": "failure" if failure else "abstention" if abstention else "answered",
    }


def first_reading_letters(value: Any) -> str:
    """Letters-only first reading: case, accents, spaces, dashes, commas ignored.

    Not used for accuracy (see ``first_reading_match``): it decides when the
    key and grapheme components take the gold segmentation.
    """
    normalized = remove_accents(normalize_reading(value))
    normalized = _DASHES_AND_COMMAS_RE.sub("", normalized)
    return "".join(char for char in normalized if not char.isspace())


def second_reading_letters(value: Any) -> str:
    """Letters-only second reading: case, accents, spaces and symbols ignored.

    Not used for accuracy (see ``second_reading_match``).
    """
    normalized = remove_accents(normalize_reading(value))
    return "".join(char for char in normalized if char.isalnum())


def reading_words(value: Any) -> list[str]:
    """Case- and accent-folded words of a step-3 reading.

    Spaces and apostrophes are word boundaries, so ``nell'imbarazzo``,
    ``nell' imbarazzo`` and ``nell imbarazzo`` are the same words.
    """
    folded = remove_accents(normalize_reading(value))
    return [word for word in _WORD_BOUNDARY_RE.split(folded) if word]


def second_reading_match(predicted: Any, reference: Any) -> bool:
    """Second-reading accuracy: the same sequence of words."""
    predicted_words = reading_words(predicted)
    return bool(predicted_words) and predicted_words == reading_words(reference)


def first_reading_match(predicted: Any, reference: Any) -> bool:
    """First-reading accuracy: the same words, except for grapheme grouping.

    Keys must be written as separate whole words. A space between two letters
    that are both graphemes in the reference is optional (``UN api`` matches
    ``U N api``), since the grouping of graphemes is not determined by the
    image. Roles come from the reference case, so the prediction's case does
    not matter.
    """
    reference_letters: list[tuple[str, int, bool]] = []
    tokens = [token for token in _WORD_BOUNDARY_RE.split(_text(reference)) if token]
    for index, token in enumerate(tokens):
        letters = [char for char in token if char.isalpha()]
        is_grapheme = bool(letters) and all(char.isupper() for char in letters)
        reference_letters.extend((char, index, is_grapheme) for char in remove_accents(token.lower()))
    predicted_letters = [(char, position == 0) for word in reading_words(predicted)
                         for position, char in enumerate(word)]
    if not predicted_letters or [char for char, _ in predicted_letters] != [
        char for char, _, _ in reference_letters
    ]:
        return False
    for position in range(1, len(reference_letters)):
        _, previous_element, previous_grapheme = reference_letters[position - 1]
        _, element, grapheme = reference_letters[position]
        if previous_grapheme and grapheme:
            continue
        if predicted_letters[position][1] != (element != previous_element):
            return False
    return True


def levenshtein_distance(left: str, right: str) -> int:
    """Return character-level Levenshtein distance with O(min(n, m)) memory."""
    if len(left) < len(right):
        left, right = right, left
    previous = list(range(len(right) + 1))
    for left_index, left_char in enumerate(left, start=1):
        current = [left_index]
        for right_index, right_char in enumerate(right, start=1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[right_index] + 1,
                    previous[right_index - 1] + (left_char != right_char),
                )
            )
        previous = current
    return previous[-1]


def normalized_edit_distance(predicted: Any, reference: Any) -> float:
    predicted_normalized = normalize_reading(predicted)
    reference_normalized = normalize_reading(reference)
    denominator = max(len(predicted_normalized), len(reference_normalized))
    if denominator == 0:
        return 0.0
    return levenshtein_distance(predicted_normalized, reference_normalized) / denominator


def reading_elements(value: Any) -> tuple[list[str], list[str]]:
    """Extract unambiguous (keys, graphemes) from a formatted first reading.

    Lowercase tokens are keys and uppercase tokens are graphemes. Tokens are
    compared case-insensitively after their role has been identified. For a
    prediction containing attached or mixed-case elements, use
    ``reference_aware_reading_elements`` instead.
    """
    keys: list[str] = []
    graphemes: list[str] = []
    for token in _WORD_RE.findall(_text(value)):
        comparable = remove_accents(token.replace("’", "'").lower())
        letters = "".join(char for char in token if char.isalpha())
        if letters and letters.isupper():
            graphemes.append(comparable)
        elif letters and letters.islower():
            keys.append(comparable)
    return keys, graphemes


def _comparable_piece(text: str) -> str:
    return remove_accents(text.replace("’", "'").lower()).strip("'")


def _case_pieces(token: str) -> list[tuple[str, str]]:
    """Split one written token into (comparable text, case kind) pieces.

    Uniformly cased tokens and capitalized words (``Faro``) stay whole: a
    capital initial is ordinary writing, not a grapheme boundary. Only tokens
    that genuinely alternate case (``latiNO``, ``LIgnu``) are split into runs.
    Apostrophes join the run they are attached to.
    """
    letters = [char for char in token if char.isalpha()]
    if not letters:
        return []
    if all(char.isupper() for char in letters):
        pieces = [(token, "upper")]
    elif all(char.islower() for char in letters):
        pieces = [(token, "lower")]
    elif letters[0].isupper() and all(char.islower() for char in letters[1:]):
        pieces = [(token, "title")]
    else:
        pieces = []
        buffer, kind = "", None
        for char in token:
            char_kind = ("upper" if char.isupper() else "lower") if char.isalpha() else kind
            if buffer and kind is not None and char_kind != kind:
                pieces.append((buffer, kind))
                buffer = ""
            buffer += char
            kind = char_kind
        if buffer:
            pieces.append((buffer, kind or "lower"))
    comparable = [(_comparable_piece(text), kind) for text, kind in pieces]
    return [(text, kind) for text, kind in comparable if any(char.isalpha() for char in text)]


def _case_role(kind: str) -> str:
    return "grapheme" if kind == "upper" else "key"


def _full_cover(
    text: str,
    kinds: list[str],
    available: Counter[tuple[str, str]],
) -> list[tuple[str, str]] | None:
    """Cover ``text`` completely with remaining gold (role, element) pairs.

    Returns None unless every letter is covered, so gold elements are never
    credited from inside a longer wrong word. Apostrophes may be skipped.
    Among complete covers, fewer elements win, then agreement between each
    element's role and the written case where it starts. Iterative dynamic
    programming keeps long leaked explanations evaluable.
    """
    vocabulary = tuple(sorted(item for item, count in available.items() if count > 0))
    if not text or not vocabulary:
        return None
    State = tuple[tuple[int, int], int | None, tuple[int, ...] | None, tuple[str, str] | None]
    states: list[dict[tuple[int, ...], State]] = [dict() for _ in range(len(text) + 1)]
    states[0][tuple(available[item] for item in vocabulary)] = ((0, 0), None, None, None)

    def update(position, counts, score, previous_position, previous_counts, item) -> None:
        current = states[position].get(counts)
        if current is None or score > current[0]:
            states[position][counts] = (score, previous_position, previous_counts, item)

    for position in range(len(text)):
        for counts, (score, *_rest) in list(states[position].items()):
            if text[position] == "'":
                update(position + 1, counts, score, position, counts, None)
            for index, (role, element) in enumerate(vocabulary):
                if counts[index] <= 0 or not text.startswith(element, position):
                    continue
                remaining = list(counts)
                remaining[index] -= 1
                agreement = int(role == _case_role(kinds[position]))
                update(position + len(element), tuple(remaining),
                       (score[0] - 1, score[1] + agreement), position, counts, (role, element))
    if not states[len(text)]:
        return None
    counts = max(states[len(text)], key=lambda key: states[len(text)][key][0])
    cover: list[tuple[str, str]] = []
    position = len(text)
    while position:
        _, previous_position, previous_counts, item = states[position][counts]
        if previous_position is None or previous_counts is None:  # pragma: no cover - defensive
            raise RuntimeError("Broken cover backpointer")
        if item is not None:
            cover.append(item)
        position, counts = previous_position, previous_counts
    cover.reverse()
    return cover or None


def reference_aware_reading_elements(
    value: Any,
    reference_keys: Iterable[str],
    reference_graphemes: Iterable[str],
) -> tuple[list[str], list[str]]:
    """Extract prediction elements using the gold inventory for segmentation.

    Weaker solvers often ignore the case/separator conventions, so written
    case only breaks ties; the gold inventory decides what is credited:

    1. Each written piece (a word, or a case run of a mixed-case word) that
       equals a remaining gold element is credited whole: first in the role
       its case suggests, then in the other role.
    2. A still-unmatched piece, or up to three adjacent unmatched pieces
       joined (``di vi`` for gold ``divi``), is split only when gold keys and
       graphemes cover every letter (``LIGNU`` = ``LI`` + ``gnu``).
    3. Anything left is one extra element per piece, never a fragment, so a
       letter inside a wrong word (``SOTTO``, ``Nodo``) earns no credit. When
       the answer separates upper- and lowercase writing, an extra keeps the
       role of its case; otherwise case carries no information and every
       extra is counted as a key.
    """
    pieces = [piece for token in _WORD_RE.findall(_text(value)) for piece in _case_pieces(token)]
    available: Counter[tuple[str, str]] = Counter(("key", key) for key in reference_keys)
    available.update(("grapheme", grapheme) for grapheme in reference_graphemes)
    assigned: list[list[tuple[str, str]] | None] = [None] * len(pieces)

    for prefer_case in (True, False):
        for index, (text, kind) in enumerate(pieces):
            role = _case_role(kind)
            if not prefer_case:
                role = "key" if role == "grapheme" else "grapheme"
            if assigned[index] is None and available[(role, text)] > 0:
                available[(role, text)] -= 1
                assigned[index] = [(role, text)]

    for width in (1, 2, 3):
        index = 0
        while index + width <= len(pieces):
            window = range(index, index + width)
            if all(assigned[position] is None for position in window):
                text = "".join(pieces[position][0] for position in window)
                kinds = [pieces[position][1] for position in window for _ in pieces[position][0]]
                cover = _full_cover(text, kinds, available)
                if cover is not None:
                    available.subtract(cover)
                    for position in window:
                        assigned[position] = []
                    assigned[index] = cover
                    index += width
                    continue
            index += 1

    case_is_informative = {"upper", "lower"} <= {
        "upper" if kind == "upper" else "lower" for _, kind in pieces
    }
    keys: list[str] = []
    graphemes: list[str] = []
    for (text, kind), elements in zip(pieces, assigned):
        if elements is None:
            elements = [(_case_role(kind) if case_is_informative else "key", text)]
        for role, element in elements:
            (graphemes if role == "grapheme" else keys).append(element)
    return keys, graphemes


def _multiset_difference(left: Iterable[str], right: Iterable[str]) -> list[str]:
    difference = Counter(left) - Counter(right)
    return list(difference.elements())


def multiset_precision_recall_f1(
    predicted: Iterable[str], reference: Iterable[str]
) -> tuple[float, float, float]:
    predicted_counts = Counter(predicted)
    reference_counts = Counter(reference)
    predicted_total = sum(predicted_counts.values())
    reference_total = sum(reference_counts.values())
    overlap = sum((predicted_counts & reference_counts).values())
    if predicted_total == 0 and reference_total == 0:
        return 1.0, 1.0, 1.0
    precision = overlap / predicted_total if predicted_total else 0.0
    recall = overlap / reference_total if reference_total else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def character_stream(value: Any) -> str:
    """Return lexical characters only, ignoring first-reading layout marks."""
    normalized = remove_accents(normalize_reading(value))
    return "".join(char for char in normalized if char.isalnum())


def _word_shape(word: str) -> str:
    parts = [part for part in re.split(r"['’]", word) if part]
    # Punctuation-only tokens/segments are not diagram words. Keep lexical
    # content inside punctuation, and retain apostrophe-separated lengths.
    lengths = [str(length) for part in parts if (length := sum(char.isalnum() for char in part))]
    return "'".join(lengths)


def solution_shape(value: Any) -> tuple[str, ...]:
    words = normalize_reading(value).split()
    return tuple(shape for word in words if (shape := _word_shape(word)))


def diagram_shape(value: Any) -> tuple[str, ...]:
    return tuple(part.replace("’", "'") for part in normalize_reading(value).split())


def lexical_words(value: Any) -> list[str]:
    return [word.replace("’", "'").lower() for word in _WORD_RE.findall(_text(value))]


class RebusEvaluator:
    """Compute all paper metrics for one predicted answer at a time."""

    def __init__(
        self,
        additional_dictionary_path: str | Path = ADDITIONAL_DICTIONARY_PATH,
        manual_strip_path: str | Path = MANUAL_STRIP_PATH,
    ):
        self.manual_strip = load_manual_strip(str(manual_strip_path))
        try:
            from spellchecker import SpellChecker
        except ImportError as exc:  # pragma: no cover - depends on local environment
            raise RuntimeError(
                "Missing dependency 'pyspellchecker'. Install it before running the evaluators."
            ) from exc

        dictionary_path = Path(additional_dictionary_path)
        additional_words = {
            line.strip().lower()
            for line in dictionary_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }
        self.additional_words = additional_words
        self.spellchecker = SpellChecker(language="it")
        # Important: extending SpellChecker itself makes these words valid for
        # both direct membership and unknown(), rather than bypassing the tool.
        self.spellchecker.word_frequency.load_words(sorted(additional_words))

    def _is_valid_word(self, word: str) -> bool:
        # An elided article or preposition (l'ira, dell'oca) is valid when the
        # word it is attached to is.
        candidates = [word]
        if "'" in word:
            prefix, suffix = word.split("'", 1)
            if suffix and prefix in {"l", "d", "all", "dall", "dell", "nell", "sull", "un"}:
                candidates.append(suffix)
        return any(candidate in self.spellchecker for candidate in candidates)

    def invalid_words(self, second_reading: Any) -> tuple[list[str], int]:
        words = lexical_words(second_reading)
        invalid = [word for word in words if not self._is_valid_word(word)]
        return invalid, len(words)

    def evaluate(
        self,
        *,
        predicted_first: Any,
        predicted_second: Any,
        reference_first: Any,
        reference_second: Any,
        diagram: Any,
        solver_kind: str = "model",
    ) -> dict[str, Any]:
        """Score one (first, second) reading pair against the gold solution.

        ``solver_kind`` only changes how an empty second reading is classified:
        a failure for models, an abstention for humans.
        """
        outcome = response_outcome(predicted_second, solver_kind, self.manual_strip)
        # Inputs are extracted (step 1) readings. Abstentions are detected on
        # them, then steps 2 (manual trimming) and 3 (normalization) apply.
        # Every metric below starts from the step-3 text; raw readings stay in
        # adapter artifacts. Abstained readings are absent for every metric.
        first = prepare_reading(predicted_first, self.manual_strip)
        second = prepare_reading(predicted_second, self.manual_strip)
        explicit_first, explicit_second = first["abstention"], second["abstention"]
        predicted_first, predicted_second = first["normalized"], second["normalized"]
        reference_first = normalize_text(reference_first)
        reference_second = normalize_text(reference_second)
        reference_keys, reference_graphemes = reading_elements(reference_first)
        predicted_first_present = bool(predicted_first)
        predicted_second_present = bool(predicted_second)
        first_same_letters = (
            predicted_first_present
            and first_reading_letters(predicted_first) == first_reading_letters(reference_first)
        )
        if first_same_letters:
            # Layout separators, casing, and accents are irrelevant to the
            # components: a reading with the gold letter sequence takes the
            # canonical gold segmentation.
            predicted_keys = list(reference_keys)
            predicted_graphemes = list(reference_graphemes)
        else:
            predicted_keys, predicted_graphemes = reference_aware_reading_elements(
                predicted_first,
                reference_keys,
                reference_graphemes,
            )
        keys_precision, keys_recall, keys_f1 = multiset_precision_recall_f1(
            predicted_keys, reference_keys
        )
        graphemes_precision, graphemes_recall, graphemes_f1 = multiset_precision_recall_f1(
            predicted_graphemes, reference_graphemes
        )

        first_accuracy = int(first_reading_match(predicted_first, reference_first))
        second_accuracy = int(second_reading_match(predicted_second, reference_second))

        same_characters = (
            predicted_first_present
            and predicted_second_present
            and character_stream(predicted_first) == character_stream(predicted_second)
        )
        diagram_adherence = int(
            predicted_second_present
            and solution_shape(predicted_second) == diagram_shape(diagram)
        )
        # Empty readings and explicit abstentions do not constitute an attempt.
        # Exclude only pairs with no attempted reading; one-sided attempts fail.
        first_attempted = predicted_first_present
        second_attempted = predicted_second_present
        resegmentation_exclusion_reason = ""
        if not first_attempted and not second_attempted:
            resegmentation = None
            resegmentation_exclusion_reason = (
                "both_empty" if not explicit_first and not explicit_second
                else "explicit_non_answer"
            )
        else:
            resegmentation = int(first_attempted and second_attempted and same_characters)
        invalid, word_count = self.invalid_words(predicted_second)
        invalid_rate = 100.0 * len(invalid) / word_count if word_count else None
        unmatched_predicted_keys = _multiset_difference(predicted_keys, reference_keys)
        missing_reference_keys = _multiset_difference(reference_keys, predicted_keys)
        unmatched_predicted_graphemes = _multiset_difference(
            predicted_graphemes, reference_graphemes
        )
        missing_reference_graphemes = _multiset_difference(
            reference_graphemes, predicted_graphemes
        )

        return {
            **outcome,
            "first_is_abstention": explicit_first,
            "second_is_abstention": explicit_second,
            "first_trimmed": first["trimmed"],
            "second_trimmed": second["trimmed"],
            "first_normalized": predicted_first,
            "second_normalized": predicted_second,
            "first_reading_accuracy": first_accuracy,
            "second_reading_accuracy": second_accuracy,
            "second_reading_ned": normalized_edit_distance(predicted_second, reference_second),
            "keys_precision": keys_precision,
            "keys_recall": keys_recall,
            "keys_f1": keys_f1,
            "graphemes_precision": graphemes_precision,
            "graphemes_recall": graphemes_recall,
            "graphemes_f1": graphemes_f1,
            "resegmentation_accuracy": resegmentation,
            "resegmentation_exclusion_reason": resegmentation_exclusion_reason,
            "diagram_adherence": diagram_adherence,
            "invalid_word_rate": invalid_rate,
            "invalid_word_count": len(invalid),
            "second_reading_word_count": word_count,
            "invalid_words": "; ".join(invalid),
            "predicted_keys": "; ".join(predicted_keys),
            "reference_keys": "; ".join(reference_keys),
            "unmatched_predicted_keys": "; ".join(unmatched_predicted_keys),
            "missing_reference_keys": "; ".join(missing_reference_keys),
            "predicted_graphemes": "; ".join(predicted_graphemes),
            "reference_graphemes": "; ".join(reference_graphemes),
            "unmatched_predicted_graphemes": "; ".join(unmatched_predicted_graphemes),
            "missing_reference_graphemes": "; ".join(missing_reference_graphemes),
        }
