import unittest

from evaluators.utils import answers, open_answers
from evaluators.utils.io import safe_name
from evaluators.utils.metrics import RebusEvaluator


class PublicInputsTest(unittest.TestCase):
    def test_dictionary_is_packaged(self):
        evaluator = RebusEvaluator()
        self.assertTrue({"ile", "otri", "sarchiare"} <= evaluator.additional_words)

    def test_runs_cannot_escape_output_folder(self):
        for label in (".", "..", "../.."):
            self.assertNotIn(safe_name(label), ("", ".", ".."))

    def test_last_complete_solution(self):
        text = ("<SOLUZIONE>Prima Lettura: X\nSeconda Lettura: Y</SOLUZIONE>"
                "<SOLUZIONE>**Prima Lettura:** {{R amo}}\nSeconda Lettura: Ramo</SOLUZIONE>"
                "<SPIEGAZIONE>Prima Lettura: A\nSeconda Lettura: B</SPIEGAZIONE>"
                "<SOLUZIONE>Prima Lettura: Z")
        for parser in (answers, open_answers):
            self.assertEqual(parser.extract_answers(text), ("R amo", "Ramo", True))

    def test_abstention_and_missing_pair(self):
        for parser in (answers, open_answers):
            self.assertEqual(parser.extract_answers("non determinata"), ("", "non determinata", True))
            self.assertEqual(parser.extract_answers("Prima Lettura: R amo"), ("", "", False))

    def test_local_reasoning_and_turn_boundary(self):
        text = "Prima Lettura: X\nSeconda Lettura: Y"
        self.assertEqual(open_answers.extract_answers(text, reasoning_model=True), ("", "", False))
        raw = text + "</think>Prima Lettura: R amo\nSeconda Lettura: Ramo\nExtra<eos>" + text
        self.assertEqual(open_answers.extract_answers(raw, reasoning_model=True), ("R amo", "Ramo", True))
