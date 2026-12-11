"""Response loading and the three evaluators, end to end on a tiny dataset."""

import argparse
import json
import unittest
from unittest.mock import patch

from evaluators.finetuned_models import evaluate as finetuned
from evaluators.human_bench import evaluate as human
from evaluators.off_the_shelf_models import evaluate as off_the_shelf
from evaluators.utils.responses import load_responses

from helpers import TemporaryDirectoryTest


def response(rebus_id, first="R amo", second="ramo", solver="model-a", setting="zero-shot", **extra):
    return {"rebus_id": rebus_id, "solver": solver, "setting": setting,
            "first_reading": first, "second_reading": second, **extra}


class EvaluatorTest(TemporaryDirectoryTest):
    def setUp(self):
        super().setUp()
        self.references = self.write_references()
        self.evaluator = self.make_evaluator()
        for patcher in (patch("evaluators.utils.cli.RebusEvaluator", return_value=self.evaluator),
                        patch("builtins.print")):
            patcher.start()
            self.addCleanup(patcher.stop)

    def args(self, inputs, name, **options):
        return argparse.Namespace(inputs=inputs, output_dir=self.root / "out" / name, reference_csv=self.references,
                                  additional_dictionary=None, manual_strip=None, **options)

    def run_models(self, module, rows, name="models", **options):
        path = self.write_csv(f"{name}.csv", rows)
        index = module.run(self.args([path], name, ids_csv=None, **options))
        run_dir = self.root / "out" / name / index[0]["output_path"]
        return index, {row["rebus_id"]: row for row in self.read_csv(run_dir / "predictions.csv")}


class ResponseLoadingTest(EvaluatorTest):
    def test_csv_and_json_inputs_are_equivalent(self):
        rows = [response("one", prompt_tokens="10", cost="0.5", note="kept"), response("two", note="")]
        csv_path = self.write_csv("responses.csv", rows)
        json_path = self.root / "responses.json"
        json_path.write_text(json.dumps({"responses": [dict(rows[0], prompt_tokens=10, cost=0.5), rows[1]]}),
                             encoding="utf-8")
        from_csv, from_json = load_responses([csv_path]), load_responses([json_path])
        for left, right in zip(from_csv, from_json):
            left.pop("source_file"), right.pop("source_file")
            self.assertEqual(left, right)
        self.assertEqual(from_csv[0]["prompt_tokens"], 10.0)
        self.assertEqual(from_csv[0]["extra"], {"note": "kept"})
        self.assertEqual(from_csv[1]["response_index"], 0)

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Missing columns"):
            load_responses([self.write_csv("missing.csv", [{"rebus_id": "one", "solver": "a", "setting": "s"}])])
        with self.assertRaisesRegex(ValueError, "duplicate response"):
            load_responses([self.write_csv("duplicate.csv", [response("one"), response("one")])])
        with self.assertRaisesRegex(ValueError, "must be a number"):
            load_responses([self.write_csv("number.csv", [response("one", cost="free")])])
        with self.assertRaisesRegex(ValueError, "empty solver"):
            load_responses([self.write_csv("blank.csv", [response("one", solver=" ")])])
        repeats = load_responses([self.write_csv("repeats.csv", [response("one", response_index=0),
                                                                 response("one", response_index=1)])])
        self.assertEqual([row["response_index"] for row in repeats], [0, 1])

    def test_unknown_rebus_is_rejected(self):
        path = self.write_csv("unknown.csv", [response("nope")])
        with self.assertRaisesRegex(ValueError, "absent from the reference CSV"):
            off_the_shelf.run(self.args([path], "unknown", ids_csv=None))


class ModelEvaluatorTest(EvaluatorTest):
    def test_runs_are_split_by_setting_and_solver(self):
        rows = [response("one"), response("one", solver="model-b"), response("one", setting="icl")]
        path = self.write_csv("runs.csv", rows)
        index = off_the_shelf.run(self.args([path], "runs", ids_csv=None))
        self.assertEqual([(entry["setting"], entry["solver"]) for entry in index],
                         [("icl", "model-a"), ("zero-shot", "model-a"), ("zero-shot", "model-b")])
        overview = self.read_csv(self.root / "out" / "runs" / "overview.csv")
        self.assertEqual(len(overview), 3)

    def test_gold_comes_from_the_reference_csv(self):
        _, predictions = self.run_models(off_the_shelf, [response("one", difficulty="9", reference_second="x")])
        self.assertEqual(predictions["one"]["difficulty"], "1")
        self.assertEqual(predictions["one"]["reference_second"], "ramo")
        self.assertEqual(predictions["one"]["second_reading_accuracy"], "1")

    def test_failures_abstentions_usage_and_flags(self):
        rows = [response("one", prompt_tokens=10, cost=0.2),
                response("two", first="", second="", prompt_tokens=30, cost=0.4),
                response("three", first="", second="non determinata")]
        index, predictions = self.run_models(off_the_shelf, rows)
        self.assertEqual(predictions["two"]["response_status"], "failure")
        self.assertEqual(predictions["three"]["response_status"], "abstention")
        overall = index[0]["groups"][0]
        self.assertEqual((overall["n"], overall["failures"], overall["abstentions"]), (3, 1, 1))
        self.assertAlmostEqual(overall["second_reading_accuracy"], 1 / 3)
        self.assertEqual(overall["prompt_tokens_total"], 40)
        self.assertAlmostEqual(overall["cost_mean"], 0.3)
        text = {(g["group_type"], g["group_value"]): g["n"] for g in index[0]["additional_groups"]}
        self.assertEqual(text, {("requires_text_recognition", "false"): 2, ("requires_text_recognition", "true"): 1})

    def test_ids_csv_completes_missing_and_excludes_others(self):
        split = self.write_csv("split.csv", [{"id": "one"}, {"id": "two"}])
        path = self.write_csv("partial.csv", [response("one"), response("three")])
        index = off_the_shelf.run(self.args([path], "split", ids_csv=[split]))
        coverage = index[0]["coverage"]
        self.assertEqual((coverage["missing_ids"], coverage["excluded_ids"]), (["two"], ["three"]))
        overall = index[0]["groups"][0]
        self.assertEqual((overall["n"], overall["failures"], overall["second_reading_accuracy"]), (2, 1, 0.5))

    def test_finetuned_training_overlap_and_key_recall(self):
        train = self.write_csv("train.csv", [{"prima_lettura": "S amo"}])
        index, predictions = self.run_models(
            finetuned, [response("one"), response("two", first="R ago")], name="finetuned", train_csv=train)
        self.assertEqual(predictions["one"]["seen_in_training"], "True")
        recall = index[0]["key_recall"]["overall|all"]
        self.assertEqual(recall, {"seen_found": 1, "seen_total": 2, "new_found": 0, "new_total": 0, "n": 2})
        self.assertIn(("seen_in_training", "true"),
                      {(g["group_type"], g["group_value"]) for g in index[0]["additional_groups"]})


class HumanEvaluatorTest(EvaluatorTest):
    def run_human(self, rows, **design):
        path = self.write_csv("human.csv", rows)
        options = {"responses_per_rebus": None, "rebuses_per_solver": None,
                   "rebuses_per_solver_and_difficulty": None, **design}
        summary = human.run(self.args([path], "human", **options))[0]
        annotations = self.read_csv(self.root / "out" / "human" / summary["output_path"] / "annotations.csv")
        return summary, {(row["rebus_id"], row["solver"]): row for row in annotations}

    def test_unanswered_assignments_are_abstentions(self):
        summary, rows = self.run_human([response("one", solver="5", setting="human", time_seconds=30),
                                        response("two", first="", second="", solver="5", setting="human")])
        self.assertEqual(rows[("two", "5")]["response_status"], "abstention")
        overall = summary["groups"][0]
        self.assertEqual((overall["failures"], overall["abstentions"], overall["n"]), (0, 1, 2))
        self.assertEqual(summary["timing"]["mean"], 30)

    def test_manual_decisions(self):
        summary, rows = self.run_human([
            response("one", first="R amo | Ramo", second="ramo (?)", solver="5", setting="human",
                     first_manual_decision="accepted", second_manual_decision="accepted"),
            response("two", second="ramo!", solver="5", setting="human", second_manual_decision="denied"),
        ])
        accepted, denied = rows[("one", "5")], rows[("two", "5")]
        self.assertEqual(accepted["needs_manual_review"], "True")
        self.assertEqual(accepted["predicted_first"], "R amo | Ramo")  # submitted text is kept
        self.assertEqual((accepted["first_reading_accuracy"], accepted["automatic_first_reading_accuracy"]), ("1", "0"))
        self.assertEqual((denied["second_reading_accuracy"], denied["automatic_second_reading_accuracy"]), ("0", "1"))
        self.assertEqual(summary["manual_review"]["second_denied"], 1)
        with self.assertRaisesRegex(ValueError, "invalid manual decision"):
            self.run_human([response("one", solver="5", setting="human", first_manual_decision="maybe")])

    def test_design_checks(self):
        rows = [response("one", solver="5", setting="human"), response("two", solver="6", setting="human")]
        self.run_human(rows, rebuses_per_solver=1)
        with self.assertRaisesRegex(ValueError, "rebus one: 1 rows, expected 2"):
            self.run_human(rows, responses_per_rebus=2)


if __name__ == "__main__":
    unittest.main()
