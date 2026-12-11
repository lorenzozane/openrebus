"""Test fixtures: a deterministic evaluator and a tiny reference dataset."""

import csv
import sys
import tempfile
import types
import unittest
from pathlib import Path

from evaluators.utils.metrics import RebusEvaluator

MANUAL_STRIP = ("(parziale)", "(lettura incerta)", "...")
REFERENCE_COLUMNS = ["id", "prima_lettura", "seconda_lettura", "seconda_lettura_n", "difficulty",
                     "Parole Specifiche", "Leggere"]


class FakeSpellChecker:
    """Stands in for pyspellchecker so tests do not depend on its vocabulary."""

    def __init__(self, language):
        self.words = {"dominate", "ira", "ramo", "frondoso", "canto", "divino"}
        self.word_frequency = types.SimpleNamespace(load_words=self.words.update)

    def __contains__(self, word):
        return word in self.words


class TemporaryDirectoryTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def make_evaluator(self) -> RebusEvaluator:
        dictionary = self.root / "additional_dictionary.txt"
        dictionary.write_text("# comment\nparoladirebus\n", encoding="utf-8")
        strip = self.root / "manual_strip.txt"
        strip.write_text("# comment\n" + "\n".join(MANUAL_STRIP) + "\n", encoding="utf-8")
        previous = sys.modules.get("spellchecker")
        sys.modules["spellchecker"] = types.SimpleNamespace(SpellChecker=FakeSpellChecker)
        try:
            return RebusEvaluator(dictionary, strip)
        finally:
            if previous is None:
                sys.modules.pop("spellchecker", None)
            else:
                sys.modules["spellchecker"] = previous

    def write_csv(self, name: str, rows: list[dict], columns: list[str] | None = None) -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        columns = columns or list(dict.fromkeys(key for row in rows for key in row))
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def write_references(self) -> Path:
        """Three rebuses with the gold ``R amo`` / ``ramo``."""
        rows = [{"id": rebus_id, "prima_lettura": "R amo", "seconda_lettura": "ramo", "seconda_lettura_n": "4",
                 "difficulty": difficulty, "Parole Specifiche": uncommon, "Leggere": text}
                for rebus_id, difficulty, uncommon, text in (("one", 1, "False", "True"), ("two", 2, "True", "False"),
                                                             ("three", 3, "False", "False"))]
        return self.write_csv("rebuses.csv", rows, REFERENCE_COLUMNS)

    @staticmethod
    def read_csv(path: Path) -> list[dict]:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))
