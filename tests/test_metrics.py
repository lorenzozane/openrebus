"""Metric definitions, normalization steps and aggregation."""

import unittest

from evaluators.utils.metrics import (
    diagram_shape,
    is_explicit_non_answer,
    response_outcome,
    multiset_precision_recall_f1,
    first_reading_letters,
    first_reading_match,
    second_reading_letters,
    second_reading_match,
    normalize_text,
    normalized_edit_distance,
    prepare_reading,
    trim_reading,
    reading_elements,
    reference_aware_reading_elements,
    solution_shape,
)
from evaluators.utils.reporting import build_summary_rows

from helpers import MANUAL_STRIP, TemporaryDirectoryTest


class EvaluationMetricsTest(TemporaryDirectoryTest):
    def test_step2_trims_exact_entries_unless_nothing_remains(self):
        strip = sorted(MANUAL_STRIP, key=lambda entry: (-len(entry), entry))
        self.assertEqual(trim_reading("divi NO canto (parziale)", strip), "divi NO canto")
        self.assertEqual(trim_reading("divi NO... canto (lettura incerta)", strip), "divi NO canto")
        self.assertEqual(trim_reading("divi (Parziale)", strip), "divi (Parziale)")  # case-sensitive
        self.assertEqual(trim_reading("(parziale)", strip), "(parziale)")  # whole answer is kept
        self.assertEqual(trim_reading("...", strip), "...")

    def test_step3_keeps_letters_digits_apostrophes_case_and_accents(self):
        self.assertEqual(normalize_text("UN ara - gazza LOS - carapace? (EA) - V ara"),
                         "UN ara gazza LOS carapace EA V ara")
        self.assertEqual(normalize_text("L’oca è (5 5)!"), "L'oca è 5 5")
        self.assertEqual(normalize_text("?!..."), "")

    def test_abstention_is_detected_before_trimming_and_only_when_whole(self):
        self.assertTrue(prepare_reading("(soluzione non trovata)")["abstention"])
        self.assertTrue(prepare_reading("Soluzione non determinata (7 5)")["abstention"])
        attempt = prepare_reading("divino canto (soluzione non trovata)", ["(soluzione non trovata)"])
        self.assertFalse(attempt["abstention"])
        self.assertEqual(attempt["normalized"], "divino canto")

    def test_failure_is_empty_after_normalization(self):
        self.assertTrue(response_outcome("?", "model")["is_failure"])
        self.assertTrue(response_outcome("?", "human")["is_abstention"])
        self.assertEqual(response_outcome("divino canto (parziale)", "model")["response_status"], "answered")
        self.assertEqual(response_outcome("(soluzione non trovata)", "model")["response_status"], "abstention")

    def test_metrics_use_trimmed_and_normalized_readings(self):
        evaluator = self.make_evaluator()
        result = evaluator.evaluate(
            predicted_first="UN ara - gazza LOS - carapace? (EA) - V ara (parziale)",
            predicted_second="Una ragazza losca rapace e avara (lettura incerta)",
            reference_first="UN ara - gazza LOS - carapace EA - V ara",
            reference_second="Una ragazza losca rapace e avara",
            diagram="3 7 5 6 1 5",
        )
        self.assertEqual(result["first_normalized"], "UN ara gazza LOS carapace EA V ara")
        self.assertEqual(result["second_trimmed"], "Una ragazza losca rapace e avara")
        for metric in ("first_reading_accuracy", "second_reading_accuracy", "keys_f1", "graphemes_f1",
                       "resegmentation_accuracy", "diagram_adherence"):
            self.assertEqual(result[metric], 1, metric)

    def test_letters_only_normalization(self):
        self.assertEqual(first_reading_letters(" R amo — FR ondóso "), "ramofrondoso")
        self.assertEqual(second_reading_letters(" Ràmo frondoso! "), "ramofrondoso")

    def test_second_reading_match_requires_words(self):
        reference = normalize_text("Spia nell'imbarazzo")
        for answer in ("spia nell'imbarazzo", "SPIA NELL' IMBARAZZO", "spia nell imbarazzo"):
            self.assertTrue(second_reading_match(normalize_text(answer), reference), answer)
        for answer in ("spia nelli mbarazzo", "spianell'imbarazzo", "spia nellimbarazzo", ""):
            self.assertFalse(second_reading_match(normalize_text(answer), reference), answer)
        self.assertTrue(second_reading_match("vincer al casino", normalize_text("Vincer al casinò")))

    def test_first_reading_match_frees_only_grapheme_grouping(self):
        def match(answer, reference):
            return first_reading_match(normalize_text(answer), normalize_text(reference))

        self.assertTrue(match("UN api - ET ramo - L are", "U N api - ET ramo - L are"))
        self.assertTrue(match("ari A E S pirata", "ari AE - S pirata"))
        self.assertTrue(match("BIM BOB IRI CHINO", "BIM bob - IRI chino"))
        self.assertTrue(match("P re M ile T te R ari", "P re - M ile - T tè - R ari"))
        # A key split or joined, or a grapheme attached to a key, is wrong.
        self.assertFalse(match("pere NN e pa CE", "pere NN - epa CE"))
        self.assertFalse(match("pere NN e-pa CE", "pere NN - epa CE"))
        self.assertFalse(match("PER ENNE PA CE", "pere NN - epa CE"))
        self.assertFalse(match("O asina SCoste", "O asina - SC oste"))
        self.assertFalse(match("RAMO FRONDOSO", "R amo - FR ondoso"))
        self.assertFalse(match("R amo FR onda", "R amo - FR ondoso"))
        self.assertFalse(match("", "R amo - FR ondoso"))

    def test_edit_distance_retains_word_boundaries(self):
        self.assertEqual(normalized_edit_distance("ab c", "abc"), 0.25)

    def test_elements_and_multiset_scores_preserve_multiplicity(self):
        keys, graphemes = reading_elements("R amo - R amo")
        self.assertEqual(keys, ["amo", "amo"])
        self.assertEqual(graphemes, ["r", "r"])
        precision, recall, f1 = multiset_precision_recall_f1(["r"], graphemes)
        self.assertEqual(precision, 1.0)
        self.assertEqual(recall, 0.5)
        self.assertAlmostEqual(f1, 2 / 3)

    def test_reference_aware_parser_splits_attached_graphemes(self):
        reference_keys, reference_graphemes = reading_elements(
            "arti S - tane O - lati N O"
        )
        keys, graphemes = reference_aware_reading_elements(
            "arti S-tane O-latiNO",
            reference_keys,
            reference_graphemes,
        )
        self.assertEqual(keys, ["arti", "tane", "lati"])
        self.assertEqual(graphemes, ["s", "o", "n", "o"])

        result = self.make_evaluator().evaluate(
            predicted_first="arti S-tane O-latiNO",
            predicted_second="artista neolatino",
            reference_first="arti S - tane O - lati N O",
            reference_second="artista neolatino",
            diagram="7 9",
        )
        # Components use the gold segmentation, but accuracy needs keys written apart.
        self.assertEqual(result["first_reading_accuracy"], 0)
        self.assertEqual(result["keys_f1"], 1.0)
        self.assertEqual(result["graphemes_f1"], 1.0)

    def test_reference_aware_parser_preserves_multiletter_grapheme(self):
        reference_keys, reference_graphemes = reading_elements("lati NO")
        keys, graphemes = reference_aware_reading_elements(
            "latiNO",
            reference_keys,
            reference_graphemes,
        )
        self.assertEqual(keys, ["lati"])
        self.assertEqual(graphemes, ["no"])

    def test_reference_aware_parser_splits_concatenated_keys_only_on_full_match(self):
        reference_keys, reference_graphemes = reading_elements("arti S - tane O")
        keys, graphemes = reference_aware_reading_elements(
            "artitaneSO",
            reference_keys,
            reference_graphemes,
        )
        self.assertEqual(keys, ["arti", "tane"])
        self.assertEqual(graphemes, ["s", "o"])
        # A gold key inside a longer wrong word is not credited.
        keys, _ = reference_aware_reading_elements(
            "xxartiyy S O",
            reference_keys,
            reference_graphemes,
        )
        self.assertEqual(keys, ["xxartiyy"])

    def test_reference_aware_parser_handles_apostrophe_and_unmatched_material(self):
        reference_keys, reference_graphemes = reading_elements("l'i RA")
        keys, graphemes = reference_aware_reading_elements(
            "l’iRAX",
            reference_keys,
            reference_graphemes,
        )
        self.assertEqual(keys, ["l'i"])
        self.assertEqual(graphemes, ["rax"])

    def test_reference_aware_parser_handles_very_long_model_output(self):
        reference_keys, reference_graphemes = reading_elements("arti S")
        keys, graphemes = reference_aware_reading_elements(
            f"{'x' * 1500}artiS",
            reference_keys,
            reference_graphemes,
        )
        self.assertEqual(keys, ["x" * 1500 + "arti"])
        self.assertEqual(graphemes, ["s"])

    def assert_elements(self, reference, predicted, keys, graphemes):
        reference_keys, reference_graphemes = reading_elements(reference)
        self.assertEqual(
            reference_aware_reading_elements(predicted, reference_keys, reference_graphemes),
            (keys, graphemes),
        )

    def test_reference_aware_parser_assigns_roles_from_gold_when_case_is_ignored(self):
        self.assert_elements("F ortica - vite SI", "F ORTO VITE SI", ["orto", "vite"], ["f", "si"])
        self.assert_elements("VI spiga - I scola RI", "I RI SCOLA VI", ["scola"], ["i", "ri", "vi"])
        self.assert_elements("SOR gente - divi T A", "sor t a", [], ["sor", "t", "a"])
        self.assert_elements(
            "conte NUT - oscar SO", "NUT CONTE SO OSCAR", ["conte", "oscar"], ["nut", "so"]
        )

    def test_reference_aware_parser_splits_only_fully_covered_words(self):
        self.assert_elements("LI gnu - dadi V A", "LIGNU VADADI", ["gnu", "dadi"], ["li", "v", "a"])
        self.assert_elements("R amo - FR ondoso", "Ramo FRonda", ["amo", "onda"], ["r", "fr"])
        self.assert_elements("U N api - ET ramo - L are", "Unapi", ["api"], ["u", "n"])
        self.assert_elements("D are - CO raggio", "dare coruota", ["are", "coruota"], ["d"])

    def test_reference_aware_parser_joins_adjacent_pieces_only_on_full_cover(self):
        self.assert_elements("O divi - O lenti", "O di vi O lenti", ["divi", "lenti"], ["o", "o"])
        self.assert_elements("P attori - oca TO", "P atto ri oca TO", ["attori", "oca"], ["p", "to"])
        self.assert_elements("VIN cera - LC asino", "VIN cero L C asino", ["cero", "asino"], ["vin", "lc"])
        # Joining never reaches across a credited piece.
        self.assert_elements("B re - ARI mento", "B re ment ARI o", ["re", "ment", "o"], ["b", "ari"])

    def test_reference_aware_parser_rejects_letters_inside_wrong_words(self):
        self.assert_elements("arti S - tane O - lati N O", "SOTTO", ["sotto"], [])
        self.assert_elements("DO mina - teli R A", "PALLA DO R A", ["palla"], ["do", "r", "a"])
        self.assert_elements("lazo N - ami L - IT are", "Nodo", ["nodo"], [])
        self.assert_elements("dive R - bisca T - E nati", "Ragazze", ["ragazze"], [])
        self.assert_elements("E cono - sci UT I", "E cono scia UT I", ["cono", "scia"], ["e", "ut", "i"])
        self.assert_elements("P are - re D - IS corde", "P ara re D IS", ["ara", "re"], ["p", "d", "is"])

    def test_reference_aware_parser_counts_each_wrong_word_as_an_extra(self):
        self.assert_elements(
            "G re - GA riva", "G re GA presso il fiume",
            ["re", "presso", "il", "fiume"], ["g", "ga"],
        )
        # Capitalized words are case-ambiguous, not grapheme + key.
        self.assert_elements(
            "bar U - F faro - vino SA", "Caffè U F Faro Vino SA",
            ["caffe", "faro", "vino"], ["u", "f", "sa"],
        )
        # With informative case, an unmatched uppercase piece stays a grapheme.
        self.assert_elements("O divi - O lenti", "NO N vi O lente", ["vi", "lente"], ["no", "n", "o"])
        # Without it, extras count as keys.
        self.assert_elements("O divi - O lenti", "DUE PAPILLON", ["due", "papillon"], [])

    def test_apostrophe_resegmentation_and_diagram_adherence(self):
        self.assertEqual(solution_shape("dominate l'ira"), ("8", "1'3"))
        self.assertEqual(diagram_shape("8 1'3"), ("8", "1'3"))
        result = self.make_evaluator().evaluate(
            predicted_first="DO mina te - l'i RA",
            predicted_second="dominate l'ira",
            reference_first="DO mina te - l'i RA",
            reference_second="dominate l'ira",
            diagram="8 1'3",
        )
        self.assertEqual(result["resegmentation_accuracy"], 1)
        self.assertEqual(result["diagram_adherence"], 1)

    def test_diagram_adherence_ignores_punctuation_only_tokens(self):
        for text in ("Contadine riminesi (?)", "(?) Contadine ... riminesi !!!", "Contadine riminesi(?)"):
            with self.subTest(text=text):
                self.assertEqual(solution_shape(text), ("9", "8"))
        self.assertEqual(solution_shape("(?) ... !!! ' ’"), ())
        self.assertEqual(solution_shape("dominate (l’ira?) (?)"), ("8", "1'3"))
        self.assertEqual(solution_shape("conta DI N (eri?) mine SI"), ("5", "2", "1", "3", "4", "2"))
        result = self.make_evaluator().evaluate(
            predicted_first="conta DI N (eri?) mine SI",
            predicted_second="Contadine riminesi (?)",
            reference_first="conta D I - N iri - mine S I",
            reference_second="Contadini riminesi",
            diagram="9 8",
        )
        self.assertEqual(result["diagram_adherence"], 1)
        self.assertEqual(result["second_reading_accuracy"], 0)
        self.assertEqual(result["resegmentation_accuracy"], 1)
        self.assertAlmostEqual(result["keys_f1"], 2 / 3)
        self.assertEqual(result["graphemes_f1"], 1)

    def test_resegmentation_excludes_double_empty_but_diagram_does_not(self):
        evaluator = self.make_evaluator()
        empty = evaluator.evaluate(
            predicted_first="",
            predicted_second="",
            reference_first="R amo",
            reference_second="ramo",
            diagram="4",
        )
        one_missing = evaluator.evaluate(
            predicted_first="R amo",
            predicted_second="",
            reference_first="R amo",
            reference_second="ramo",
            diagram="4",
        )
        coherent_wrong_diagram = evaluator.evaluate(
            predicted_first="R amo",
            predicted_second="ramo",
            reference_first="R amo",
            reference_second="ramo",
            diagram="2 2",
        )
        coherent_correct_diagram = evaluator.evaluate(
            predicted_first="R amo",
            predicted_second="ramo",
            reference_first="R amo",
            reference_second="ramo",
            diagram="4",
        )
        reordered_characters = evaluator.evaluate(
            predicted_first="R amo",
            predicted_second="omar",
            reference_first="R amo",
            reference_second="ramo",
            diagram="4",
        )
        self.assertIsNone(empty["resegmentation_accuracy"])
        self.assertEqual(empty["diagram_adherence"], 0)
        self.assertEqual(one_missing["resegmentation_accuracy"], 0)
        self.assertEqual(one_missing["diagram_adherence"], 0)
        self.assertEqual(coherent_wrong_diagram["resegmentation_accuracy"], 1)
        self.assertEqual(coherent_wrong_diagram["diagram_adherence"], 0)
        self.assertEqual(reordered_characters["resegmentation_accuracy"], 0)
        self.assertEqual(reordered_characters["diagram_adherence"], 1)

        summary = build_summary_rows([empty, coherent_correct_diagram])[0]
        self.assertEqual(summary["resegmentation_accuracy"], 1)
        self.assertEqual(summary["diagram_adherence"], 0.5)

    def test_explicit_non_answer_detector_matches_only_whole_readings(self):
        for text in (
            "non determinata", "Non determinata con certezza",
            "**NON DETERMINABILE CON SICUREZZA.**", "(non determinato)",
            "  non\n determinata  ", "non risolta",
            "non identificata", "non individuata con certezza", "Non individuata.",
            "non determinabile in modo coerente", "(non trovata)",
            "soluzione non trovata", "(soluzione non trovata)",
            "Non determinata con certezza (4 6 5)",
            "**non determinabile (10 2 7).**", "non trovata (8 1’3)",
            "non trovata (12)", "non individuata (3, 9)",
            "irrisolta", "nessuna seconda lettura valida trovata",
        ):
            with self.subTest(text=text):
                self.assertTrue(is_explicit_non_answer(text))
        for text in (
            "", None, "ramo (non determinata con certezza)",
            "non determinata: ramo", "ramo, ma non risolta con sicurezza",
            "non determinata con certezza; forse ramo", "determinata",
            "amare sir enerete (soluzione non trovata)",
            "Visti gli scolari (soluzione non certa)",
            "F [pianta non identificata] - SI [vite]",
            "non determinata (forse ramo)", "non determinata (4 x 6)",
            "non determinata (4 6 5) forse ramo", "ramo (4 6 5)",
            "nessuna vettura", "non assaporare", "soluzione irrisolta: ramo",
        ):
            with self.subTest(text=text):
                self.assertFalse(is_explicit_non_answer(text))

    def test_resegmentation_excludes_abstentions_as_missing_readings(self):
        evaluator = self.make_evaluator()
        def evaluate(first, second):
            return evaluator.evaluate(
                predicted_first=first, predicted_second=second,
                reference_first="R amo", reference_second="ramo", diagram="3 11",
            )
        excluded = []
        for first, second in (
            ("non determinata", "non determinata"),
            ("Non determinata con certezza", "non determinabile con sicurezza"),
            ("", "non determinata"), ("non determinata", ""),
            ("non identificata", "non identificata"),
            ("non determinabile in modo coerente", "non determinabile in modo coerente"),
            ("non individuata con certezza", "non individuata con certezza"),
            ("", "soluzione non trovata"),
            ("non determinata", "Non determinata con certezza (4 6 5)"),
        ):
            with self.subTest(first=first, second=second):
                result = evaluate(first, second)
                self.assertIsNone(result["resegmentation_accuracy"])
                self.assertEqual(result["resegmentation_exclusion_reason"], "explicit_non_answer")
                self.assertEqual(result["first_reading_accuracy"], 0)
                self.assertEqual(result["second_reading_accuracy"], 0)
                excluded.append(result)
        # Undetermined readings are absent predictions in the updated paper.
        self.assertEqual(excluded[0]["diagram_adherence"], 0)
        self.assertEqual(excluded[0]["second_reading_word_count"], 0)
        self.assertIsNone(excluded[0]["invalid_word_rate"])
        for first, second in (("R amo", "non determinata"), ("non determinata", "ramo")):
            self.assertEqual(evaluate(first, second)["resegmentation_accuracy"], 0)
        attempted = evaluate("ramo (non determinata con certezza)", "ramo (non determinata con certezza)")
        self.assertEqual(attempted["resegmentation_accuracy"], 1)
        self.assertEqual(attempted["resegmentation_exclusion_reason"], "")
        self.assertEqual(evaluate("", "")["resegmentation_exclusion_reason"], "both_empty")
        summary = build_summary_rows(excluded + [evaluate("R amo", "ramo")])[0]
        self.assertEqual(summary["resegmentation_accuracy"], 1)
        self.assertEqual(summary["first_reading_accuracy"], 1 / (len(excluded) + 1))
        self.assertIsNone(build_summary_rows(excluded)[0]["resegmentation_accuracy"])

    def test_additional_words_extend_spellchecker_and_iwr_denominator(self):
        result = self.make_evaluator().evaluate(
            predicted_first="",
            predicted_second="paroladirebus inventata",
            reference_first="",
            reference_second="",
            diagram="",
        )
        self.assertEqual(result["second_reading_word_count"], 2)
        self.assertEqual(result["invalid_word_count"], 1)
        self.assertEqual(result["invalid_word_rate"], 50.0)

    def test_failures_and_abstentions_are_exclusive_and_source_specific(self):
        self.assertEqual(response_outcome(None)["response_status"], "failure")
        self.assertEqual(response_outcome("", "human")["response_status"], "abstention")
        self.assertEqual(response_outcome("non trovata")["response_status"], "abstention")
        self.assertEqual(response_outcome("ramo (non trovata)")["response_status"], "answered")
        evaluator = self.make_evaluator()
        rows = []
        for first, second in (("", ""), ("non identificata", "non identificata"), ("R amo", "ramo")):
            result = evaluator.evaluate(predicted_first=first, predicted_second=second,
                reference_first="R amo", reference_second="ramo", diagram="4")
            rows.append({"predicted_second": second, "difficulty": 1, "has_uncommon_words": False, **result})
        abstention = rows[1]
        self.assertTrue(abstention["is_abstention"])
        self.assertFalse(abstention["is_failure"])
        self.assertEqual(abstention["keys_f1"], 0)
        self.assertEqual(abstention["graphemes_f1"], 0)
        self.assertEqual(abstention["diagram_adherence"], 0)
        self.assertEqual(abstention["second_reading_word_count"], 0)
        summary = build_summary_rows(rows)[0]
        self.assertEqual(summary["failures"], 1)
        self.assertEqual(summary["abstentions"], 1)
        self.assertEqual(summary["failure_rate"], 1 / 3)
        self.assertEqual(summary["abstention_rate"], 1 / 3)
        self.assertEqual(summary["first_reading_accuracy"], 1 / 3)
        self.assertEqual(summary["resegmentation_accuracy_n"], 1)
        self.assertEqual(summary["second_reading_word_count"], 1)
        for group in build_summary_rows(rows):
            if group["n"]:
                self.assertEqual(group["abstention_rate"], 1 / 3)
        human_rows = [evaluator.evaluate(predicted_first=first, predicted_second=second, solver_kind="human",
                                         reference_first="R amo", reference_second="ramo", diagram="4")
                      for first, second in (("", ""), ("non identificata", "non identificata"), ("R amo", "ramo"))]
        human = build_summary_rows(human_rows)[0]
        self.assertEqual(human["failure_rate"], 0)
        self.assertEqual(human["abstention_rate"], 2 / 3)
        self.assertIsNone(build_summary_rows([])[0]["abstention_rate"])

    def test_all_required_splits_are_emitted(self):
        rows = [
            {"difficulty": 1, "has_uncommon_words": False, "first_reading_accuracy": 1},
            {"difficulty": 2, "has_uncommon_words": True, "first_reading_accuracy": 0},
        ]
        summaries = build_summary_rows(rows)
        group_types = {row["group_type"] for row in summaries}
        self.assertEqual(
            group_types,
            {"overall", "difficulty", "uncommon_words", "difficulty_x_uncommon_words"},
        )
        overall = summaries[0]
        self.assertAlmostEqual(overall["first_reading_accuracy_std"], 2 ** 0.5 / 2)

    def test_time_quartiles_are_computed_for_each_difficulty(self):
        rows = [
            {"difficulty": 1, "time_seconds": value}
            for value in (1, 2, 3, 4)
        ] + [{"difficulty": 2, "time_seconds": None}]
        summaries = build_summary_rows(rows)
        level_one = next(row for row in summaries if row["group_type"] == "difficulty" and row["group_value"] == "1")
        self.assertEqual(level_one["time_seconds_median"], 2.5)
        self.assertEqual(level_one["time_seconds_q1"], 1.75)
        self.assertEqual(level_one["time_seconds_q3"], 3.25)
        self.assertEqual(level_one["time_seconds_iqr"], 1.5)
        level_two = next(row for row in summaries if row["group_type"] == "difficulty" and row["group_value"] == "2")
        self.assertNotIn("time_seconds_iqr", level_two)


if __name__ == "__main__":
    unittest.main()
